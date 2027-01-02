# Pomo’s fraud detection problem

Pomo has seen customers receive proceeds of fraud or scams through incoming e-Transfers from other financial institutions and send money out shortly afterward. The money usually leaves by e-Transfer, sometimes by EFT or bill payment. The sending institution may take days to confirm the fraud or scam.

**What are we trying to predict?** At each transaction, Pomo looks back 48 hours across the customer’s accounts. We ask two questions about completed and failed incoming e-Transfers from other financial institutions.

| Model | Question | Target | Category in `FraudTypePrimary` |
|---|---|---|---|
| Scam | How likely is it that another financial institution will later confirm that at least one of these incoming e-Transfers was linked to a scam? | `IsScam` | `SCAM` |
| Fraud | How likely is it that another financial institution will later confirm that at least one of these incoming e-Transfers was linked to fraud? | `IsFraud` | `CONFIRMED_FRAUD` |

We use 48 hours because customers who receive fraudulent funds often move them within minutes or hours, sometimes up to two days later.

The simulation assumes this timing, so it cannot independently validate the 48-hour window. With real data, we would compare several windows and choose the shortest one that lets Pomo detect enough distinct cases in time to intervene while keeping false alerts within acceptable limits.

**We chose multilabel classification with two independent binary classifiers.** A single yes/no label would lose the distinction between fraud and scams. A three-way choice of neither, scam or fraud would miss cases where different incoming e-Transfers in the same window involve both. Two classifiers let us estimate each probability separately and skip a model when Pomo already knows its outcome.

## Three scoring approaches we considered

| Approach | When Pomo scores | Main trade-off |
|---|---|---|
| 1. Outgoing requests only | When the customer requests an outgoing e-Transfer, EFT, or bill payment. | Pomo can act at this point, but the first score waits for an outgoing payment request. If the customer never requests an outgoing payment, there’s no score. |
| **2. Every transaction (selected)** | At `TransactionTimestamp` for each incoming or outgoing e-Transfer, incoming or outgoing EFT, and outgoing bill payment. Check each model’s eligibility separately. | This requires more predictions but covers transactions even when Pomo can’t see a recent failed incoming e-Transfer. |
| 3. Transactions that meet an eligibility condition | Only if the customer has a recent completed incoming e-Transfer or a recent fraud or scam confirmation. | This reduces the number of predictions but misses cases where the only recent incoming e-Transfer failed and the confirmation hasn’t arrived. |

**Why did we choose Approach 2?** Waiting for an outgoing payment delays the first score. Requiring a visible incoming e-Transfer or a prior confirmation could miss a failed incoming e-Transfer linked to fraud or a scam. That’s why every transaction in **Transaction Fact** gets an eligibility check for both models.

Each eligible model calculates a fresh score using the information available at that moment. The score may increase, decrease, or remain unchanged. Keep each transaction’s original scores.

## Data gap for failed incoming e-Transfers

The **Transaction Fact** table records only completed transactions. A failed e-Transfer appears in **Fraud Confirmations** only if another institution later confirms fraud or a scam. Using that report to score an earlier transaction would give the model information Pomo didn’t have at the time.

| Option | What it would mean for Pomo |
|---|---|
| 1. Exclude failed attempts | We could identify confirmed fraud involving money that reached Pomo, but we would miss attempts to bring in fraudulent funds. |
| 2. Score failed attempts as they happen | We would need a real-time feed of completed and failed incoming e-Transfers, including those that never receive a fraud report. Our current data doesn’t provide this. |
| **3. Include failed attempts when assigning labels (selected)** | A later confirmation can tell us that a failed attempt occurred before a transaction we scored. We can use that outcome to label the transaction during training. |

A failed incoming e-Transfer doesn’t get its own row in **Transaction Fact**. It can still affect the historical labels of another transaction.

## What should happen during inference?

At scoring time, check which categories other financial institutions have already confirmed to Pomo for incoming e-Transfers that occurred in the past 48 hours. Include the current transaction if it is an incoming e-Transfer. **Skip only the model whose outcome is already known.** Use the same rule for training, validation, testing and live prediction.

| What Pomo already knows about the 48-hour window | Run scam model? | Run fraud model? |
|---|---|---|
| Neither category confirmed | Yes | Yes |
| Scam only | No | Yes |
| Fraud only | Yes | No |
| Both confirmed | No | No |

### Example — When did the confirmation arrive?

In both scenarios, incoming e-Transfer A failed and Pomo is assessing outgoing EFT B. The customer had no other incoming e-Transfers or confirmations. Only the timing of the scam confirmation changes.

| Event or decision | Scenario 1 | Scenario 2 |
|---|---|---|
| A — Failed incoming e-Transfer | July 1, 8 a.m. | July 1, 8 a.m. |
| B — Outgoing EFT request | July 2, 10 a.m. | July 2, 10 a.m. |
| Pomo receives the scam confirmation for A | July 5 | July 1, noon |
| What does Pomo know when B occurs? | Neither category confirmed | Scam confirmed |
| Which models run for B? | Both | Fraud only |

In Scenario 1, Pomo sees the outgoing EFT on July 2 but doesn’t yet know about the failed incoming e-Transfer.

In Scenario 2, Pomo already knows about the scam. **We can handle that risk through a deterministic rule without requiring a machine learning model.** The fraud model still runs because Pomo has no fraud confirmation for an incoming e-Transfer in the window. Even if every visible transfer is accounted for, another failed incoming e-Transfer could still be unknown.

**Version one limitation.** Once Pomo knows about one scam in the window, the scam model skips that transaction even if another incoming e-Transfer could later be confirmed as a scam. The same applies to fraud. We do not predict additional cases of an already confirmed category in that window.

## Scoring assumptions

- **When do we score a transaction?** In this simulation, `TransactionTimestamp` in **Transaction Fact** represents the scoring time for every transaction type, including non-customer-initiated EFTs. We measure the 48-hour lookback and all feature lookbacks from that time.
- **Which accounts count?** Use all Pomo accounts belonging to the same `CustomerID`. An incoming e-Transfer directed to account A can affect the assessment of an outgoing payment from account B.
- **What can the model know?** Use only information available when Pomo scores the transaction. For example, the model can use the amount a customer requests to send. It cannot use the outcome of that request before Pomo knows it.
- **What do the scores mean?** Suppose the customer had three incoming e-Transfers, two completed and one failed. A scam score of 85% means the model estimates an 85% chance that at least one of the three will later be confirmed as a scam. A fraud score of 40% can also be valid because a different transfer could be linked to fraud. The scores need not sum to 100%. Neither score identifies a specific transfer or traces funds into an outgoing payment.
- **Final historical labels.** We assume **Fraud Confirmations** contains all final reports for this simulation. These labels let us audit what Pomo knew at earlier dates and evaluate saved predictions once outcomes are available. Each training run uses only reports received before its own cutoff.
- **When does customer history begin?** The simulation starts on July 30, 2026. We assume all accounts start with a zero balance and customers have no earlier transaction history. We keep transactions from the first day and use the history available so far, even when the 48-hour target window or a feature lookback extends before July 30.

## Which transactions enter the modeling dataset?

Start with one shared row per completed transaction in **Transaction Fact**. Keep all transactions for feature engineering, including those skipped by one or both models.

**Eligibility records what Pomo knew at scoring time. The targets record what Pomo learned later.** Read the eligibility columns first.

### Step 1 — Set the eligibility flags at scoring time

For the same `CustomerID`, find completed and failed incoming e-Transfers from other financial institutions that occurred in the past 48 hours. **Include both endpoints** so a transfer exactly 48 hours old and one occurring at scoring time both count. For eligibility, use only reports with `ConfirmationReceivedAt` at or before scoring time.

- Set `EligibleForScamModel` to `0` if Pomo already has a `SCAM` confirmation for any of those transfers. Otherwise, set it to `1`.
- Set `EligibleForFraudModel` to `0` if Pomo already has a `CONFIRMED_FRAUD` confirmation for any of those transfers. Otherwise, set it to `1`.

### Step 2 — Assign historical labels using finalized Fraud Confirmations

For each eligible model, check the same 48-hour window for confirmations of its category received **after** scoring time. **The 48-hour window determines when the incoming e-Transfer occurred.** The confirmation can arrive days later.

| Target value | Meaning for that model |
|---|---|
| `1` | At least one completed or failed incoming e-Transfer in the window was subsequently confirmed in this category. |
| `0` | No such confirmation appears in the finalized data. This includes windows with no incoming e-Transfers. |
| `Null` | The outcome was already known. Exclude this row from training and evaluation for this model. |

### How to read a historical row

Suppose a customer receives an incoming e-Transfer on July 1 at 8 a.m. and requests an outgoing EFT, **T001**, at 8:15 a.m. Pomo has no confirmations for the window at 8:15, so **both models would run**. On July 3, Pomo receives a scam confirmation for the incoming e-Transfer. No fraud confirmation arrives for that window.

| TransactionID | EligibleForScamModel | EligibleForFraudModel | IsScam | IsFraud |
|---|---:|---:|---:|---:|
| T001 | 1 | 1 | 1 | 0 |
| T002 | 1 | 1 | 0 | 1 |
| T003 | 1 | 1 | 1 | 1 |
| T004 | 1 | 1 | 0 | 0 |
| T005 | 0 | 1 | Null | 1 |
| T006 | 1 | 0 | 0 | Null |
| T007 | 0 | 0 | Null | Null |

T001 is a positive training example for the scam model and a negative example for the fraud model. `IsScam = 1` refers to the incoming e-Transfer in the window. It says nothing about whether the outgoing EFT itself was a scam.

For T005, Pomo already knew about a scam and later learned about fraud. Only the fraud model uses this row. For T007, both outcomes were known, so neither model uses the row for training.

**Back to the failed transfer example.** A occurred 26 hours before B. In Scenario 1, the July 5 confirmation gives B the same labels as T001. In Scenario 2, the scam was already known, so B has `IsScam = Null` and `IsFraud = 0`.

One confirmed incoming e-Transfer can give several transactions a positive label. Each must fall within 48 hours of that transfer and be eligible for the corresponding model.

### Which timestamps do we need?

| Timestamp | Where it comes from | What it tells us |
|---|---|---|
| `TransactionTimestamp` for a completed incoming e-Transfer | In **Fraud Confirmations**, this matches the timestamp in **Transaction Fact** exactly. Match `ReferenceNumber` to `TransactionID` to verify it. | Did the completed transfer fall within the 48-hour window? |
| `TransactionTimestamp` for a failed incoming e-Transfer | **Fraud Confirmations** stores the simulated time of the original attempt. Failed attempts have no row in **Transaction Fact**. | Did the failed attempt fall within the same window? |
| `ConfirmationReceivedAt` | **Fraud Confirmations** | Did Pomo already know about the scam or fraud at scoring time, or did it learn about it later? |

## Time windows for eligibility, labels, and features

| Task | Lookback | Training | Validation | Testing | Live prediction |
|---|---|---|---|---|---|
| Check each model’s eligibility | 48 hours | Yes | Yes | Yes | Yes |
| Assign each eligible model’s target | Same 48 hours | Yes | Yes | Yes | No |
| Calculate features | Chosen per feature | Yes | Yes | Yes | Yes |

During live prediction, each eligible model produces a probability. We assign labels only when working with historical outcomes. In Scenario 1, the July 5 report helps us assign the label, but it cannot be a feature for the July 2 prediction.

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

1. Start with all completed transactions in **Transaction Fact** and set both eligibility flags.
2. Calculate shared features using **Customer Dim**, **Transaction Fact**, **Device Fact** and **Fraud Confirmations**. Use only information available at each transaction’s scoring time.
3. Reconstruct `IsScam` and `IsFraud` for each training date using the same 48-hour target window. For eligible rows old enough to train on, a missing report at that date gives a provisional `0`. Update the label at a later fit if a report arrives.
4. Use the same chronological splits for both models. Within each split, select rows where the corresponding eligibility flag is `1`. Start with the same candidate features for both models. Keep targets, eligibility flags and label arrival times out of the model inputs.

## Walk-forward validation with delayed labels

Use an expanding training period and leave out the seven full days immediately before each fit. This gives reports time to arrive while retaining recent training data and a longer test period. The [walk-forward validation notebook](notebooks/03_walk_forward_validation.ipynb) compares seven and fourteen days, quantifies the remaining label errors and lists the agreed dates.
