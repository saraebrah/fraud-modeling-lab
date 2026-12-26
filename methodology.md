# Pomo’s fraud detection problem

Pomo has seen customers receive proceeds of fraud or scams through incoming e-Transfers from other financial institutions and send money out shortly afterward. The money usually leaves by e-Transfer, sometimes by EFT or bill payment. The sending institution may take days to confirm the fraud or scam.

**What are we trying to predict?** When a customer makes or receives a payment, how likely is it that another financial institution will later confirm that at least one completed or failed incoming e-Transfer in the past 48 hours was linked to fraud or a scam?

Both completed and failed incoming e-Transfers count. We use 48 hours because customers who receive fraudulent funds often move them within minutes or hours, sometimes up to two days later.

**We chose Approach 2.** Pomo assesses every incoming and outgoing transaction. We run the model unless Pomo already knows that at least one of those recent incoming e-Transfers was linked to fraud or a scam.

## Three scoring approaches we considered

| Approach | When Pomo scores | Main trade-off |
|---|---|---|
| 1. Outgoing requests only | When the customer requests an outgoing e-Transfer, EFT, or bill payment. | Pomo can act at this point, but the first score waits for an outgoing payment request. If the customer never requests an outgoing payment, there’s no score. |
| **2. Every transaction (selected)** | At `TransactionTimestamp` for each incoming or outgoing e-Transfer, incoming or outgoing EFT, and outgoing bill payment. Skip prediction if the answer is already known. | This runs the model more often, but it covers transactions even when Pomo can’t see a recent failed attempt. |
| 3. Transactions that meet an eligibility condition | Only if the customer has a recent completed incoming e-Transfer or a recent fraud or scam confirmation. | This reduces the number of predictions but misses cases where the only recent incoming e-Transfer failed and the confirmation hasn’t arrived. |

**Why did we choose Approach 2?** We initially considered requiring a completed incoming e-Transfer or a prior confirmation (had chosen count of failed/completed e-Transfers within the last 30 days). That seemed reasonable when we were only looking for money that entered Pomo. But we also want to detect failed attempts. Even if **Transaction Fact** shows no completed incoming e-Transfer, a failed incoming e-Transfer linked to fraud or a scam may have occurred without Pomo knowing. That’s why we assess the customer’s other transactions in both cases.

Each time the model runs, it calculates a fresh score using the information available at that moment, including any activity since the previous assessment. The new score may increase, decrease, or remain unchanged. Each transaction retains its original score.

## Data gap for failed incoming e-Transfers

The **Transaction Fact** table records only completed transactions. A failed e-Transfer appears in **Fraud Confirmations** only if another institution later confirms fraud or a scam. Using that report to score an earlier transaction would give the model information Pomo didn’t have at the time.

| Option | What it would mean for Pomo |
|---|---|
| 1. Exclude failed attempts | We could identify confirmed fraud involving money that reached Pomo, but we would miss attempts to bring in fraudulent funds. |
| 2. Score failed attempts as they happen | We would need a real-time feed of completed and failed incoming e-Transfers, including those that never receive a fraud report. Our current data doesn’t provide this. |
| **3. Include failed attempts when assigning labels (selected)** | A later confirmation can tell us that a failed attempt occurred before a transaction we scored. We can use that outcome to label the transaction during training. |

A failed attempt doesn’t get its own row in **Transaction Fact**. It can still affect the label of another transaction. The example below shows how.

## What should happen during inference?

Assume transaction A is an incoming e-Transfer within our target lookback window, and transaction B is the transaction being assessed. In both scenarios, A failed and B is an outgoing EFT. The customer had no other incoming e-Transfers or confirmations. The only difference is when Pomo received the scam confirmation for A.

| | Scenario 1 | Scenario 2 |
|---|---|---|
| A — Failed incoming e-Transfer | July 1, 8 a.m. | July 1, 8 a.m. |
| B — Outgoing EFT request | July 2, 10 a.m. | July 2, 10 a.m. |
| Fraud confirmation for A | July 5 | July 1, noon |
| Is fraud already known when B occurs? | No | Yes |
| Run the model for B? | **Yes** | **No** |

In Scenario 1, Pomo sees the outgoing EFT on July 2 but doesn’t yet know about the failed incoming e-Transfer. If we required a recent completed incoming e-Transfer or a prior confirmation, we would skip this EFT.

In Scenario 2, we already know the answer to our prediction question. **We can handle that risk through a deterministic rule without requiring a machine learning model.**

## Scoring assumptions

- **When do we score a transaction?** In this simulation, `TransactionTimestamp` in **Transaction Fact** represents the scoring time for every transaction type, including non-customer-initiated EFTs. We measure the 48-hour lookback and all feature lookbacks from that time.
- **Which accounts count?** Use all Pomo accounts belonging to the same `CustomerID`. An incoming e-Transfer directed to account A can affect the assessment of an outgoing payment from account B.
- **What can the model know?** Use only information available when Pomo scores the transaction. For example, the model can use the amount a customer requests to send. It cannot use the outcome of that request before Pomo knows it.
- **What does the score mean?** Suppose there were three incoming e-Transfers in the past 48 hours, two completed and one failed. A score of 85% means the model estimates an 85% chance that another financial institution will later confirm **at least one of the three** was linked to fraud or a scam. The score doesn’t identify which one or how much of an outgoing payment came from it.
- **Final historical labels.** We assume **Fraud Confirmations** contains all final fraud and scam confirmations for the historical data used in training, validation, and testing. We can assign labels directly from this table without an additional waiting period.
- **When does customer history begin?** The simulation starts on July 30, 2026. We assume all accounts start with a zero balance and customers have no earlier transaction history. We keep transactions from the first day and use the history available so far, even when the 48-hour target window or a feature lookback extends before July 30.

## Which transactions enter the modeling dataset?

We start with **Transaction Fact**, which contains all completed transactions. Each transaction is a candidate for one training row. Keep the full history for feature engineering. Even a transaction we exclude from training can provide useful context when we assess a later transaction.

We use the following two steps. The first applies to training and live prediction. The second applies only when we have the historical outcomes.

### Step 1 — Check for already-known fraud

At the time of transaction B, look back 48 hours across the customer’s accounts. **Had Pomo already received a fraud or scam confirmation for any completed or failed incoming e-Transfer in that window?**

Count both completed and failed incoming e-Transfers from other financial institutions. If B itself is one of these incoming e-Transfers, include it in the window.

- **Yes.** Exclude B from training and skip the model in production. This applies even if other incoming e-Transfers in the window are still unconfirmed.
- **No.** Include B in training and run the model in production.

**What if Pomo already knows about one scam but hasn’t discovered another?**

Suppose two incoming e-Transfers occurred in the 48 hours before an outgoing EFT. Pomo received a scam confirmation for the first before the EFT request. The confirmation for the second arrived the next day.

We exclude the EFT from training and skip the model for that request. The first confirmation already answers our question about whether **at least one** incoming e-Transfer was linked to fraud or a scam. The trade-off is that the model won’t assess the second transfer separately at that point.

### Step 2 — Assign the training label

For each remaining transaction, check the finalized **Fraud Confirmations** table. **Did Pomo subsequently receive a fraud or scam confirmation for any of those incoming e-Transfers?**

| Actual label for B | What happened? |
|---|---|
| `1` | Pomo received a confirmation after B for at least one completed or failed incoming e-Transfer in the window. |
| `0` | No such confirmation was recorded. This includes cases with no completed or failed incoming e-Transfers in the window. |

**Back to the July example.** In Scenario 1, the July 2 EFT receives a training label of `1`. The failed attempt happened 26 hours before the EFT. **The 48-hour window tells us when the incoming e-Transfer must have occurred.** The confirmation can arrive days later, as it did on July 5.

In Scenario 2, we excluded the EFT in Step 1, so it receives no training label. If Pomo had never received a report for A, the EFT would have stayed in the training dataset with label `0`.

One completed or failed incoming e-Transfer linked to fraud or a scam can give several transactions a positive label. Each must occur within 48 hours of that incoming e-Transfer and before Pomo receives the confirmation.

### Which timestamps do we need?

| Timestamp | Where it comes from | What it tells us |
|---|---|---|
| `TransactionTimestamp` for a completed incoming e-Transfer | In **Fraud Confirmations**, this matches the timestamp in **Transaction Fact** exactly. Match `ReferenceNumber` to `TransactionID` to verify it. | Did the completed transfer fall within the 48-hour window? |
| `TransactionTimestamp` for a failed incoming e-Transfer | **Fraud Confirmations** stores the simulated time of the original attempt. Failed attempts have no row in **Transaction Fact**. | Did the failed attempt fall within the same window? |
| `ConfirmationReceivedAt` | **Fraud Confirmations** | Did Pomo already know about the fraud when it assessed the transaction, or did it learn about it later? |

## Time windows for eligibility, labels, and features

| Task | Lookback | Training | Validation | Testing | Live prediction |
|---|---|---|---|---|---|
| Check for already-known fraud | 48 hours | Yes | Yes | Yes | Yes |
| Assign the actual label | Same 48 hours | Yes | Yes | Yes | No |
| Calculate features | Chosen per feature | Yes | Yes | Yes | Yes |

The model produces a probability during live prediction. We assign the actual label only when working with historical outcomes. In Scenario 1, the July 5 report helps us assign the label, but it cannot be a feature for the July 2 prediction.

### Example of feature lookbacks

**The features below are examples only.** We’ll decide during feature engineering which ones to use and how far back to look for each. We can choose as many different windows as we need.

At 8:20 a.m., a customer requests a $1,900 e-Transfer. A $2,000 incoming e-Transfer posted 15 minutes earlier.

| Feature calculated at 8:20 a.m. | Lookback | Example value |
|---|---|---:|
| Completed incoming e-Transfers | 1 hour | 1 |
| Money received through completed e-Transfers | 1 hour | $2,000 |
| Distinct e-Transfer senders | 7 days | 4 |
| Average amount of prior outgoing e-Transfers | 30 days | $150 |

The 1-hour window tells us how much money just came in. The 30-day average tells us the current $1,900 request is more than 12 times the customer’s usual outgoing e-Transfer amount.

## Training dataset creation

The final dataset has **one row per transaction the model would score**.

1. Start with **Transaction Fact** and exclude transactions for which Pomo already knew the answer at scoring time.
2. Engineer features for each remaining transaction using **Customer Dim**, **Transaction Fact**, **Device Fact**, and **Fraud Confirmations**. Use only information available at scoring time.
3. Add the actual label using the 48-hour target lookback and finalized **Fraud Confirmations**.
