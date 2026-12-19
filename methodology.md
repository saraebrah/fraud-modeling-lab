# Pomo’s fraud detection problem

Pomo has seen customers receive proceeds of fraud or scams through incoming e-Transfers from other financial institutions and send money out shortly afterward. The money usually leaves by e-Transfer, sometimes by EFT or bill payment. The sending institution may take days to confirm the fraud or scam.

**We chose Approach 3 with expanded eligibility.** Pomo scores incoming and outgoing e-Transfers, incoming and outgoing EFTs, and outgoing bill payments if **either or both** of these conditions hold across the customer’s Pomo accounts at scoring time.

- **Within the past 48 hours**, a completed incoming e-Transfer from another financial institution posted to the customer’s account. The current incoming e-Transfer counts when it posts.
- **Within the past 30 days**, Pomo received a fraud or scam confirmation for one of the customer’s incoming e-Transfers, whether completed or failed.

Both windows roll forward with each transaction. A confirmation can make subsequent transactions eligible. Receiving the confirmation alone does not run the model.

The score still estimates the probability that another financial institution will later confirm fraud or a scam for **at least one completed incoming e-Transfer from the past 48 hours**. The 30-day rule changes which transactions get scored. The target stays the same.

### When does Approach 3 run the model?

| Completed incoming e-Transfer in the past 48 hours? | Confirmation received in the past 30 days? | Score the current transaction? |
|---|---|---|
| Yes | Yes | Yes, once |
| Yes | No | Yes |
| No | Yes | Yes |
| No | No | No |

For example, an incoming e-Transfer fails on July 1. Pomo receives a scam confirmation on July 3. On July 5, the customer requests an outgoing EFT. No incoming e-Transfer has posted in the past 48 hours. Pomo scores the EFT because of the July 3 confirmation.

**What this means for the target.** In that example, the label is always `0` because there is no completed incoming e-Transfer in the 48-hour window to confirm. The score cannot tell Pomo whether the outgoing EFT itself is suspicious.

## Data gap for failed incoming e-Transfers

The **Transaction Fact** table records only completed transactions. A failed e-Transfer appears in **Fraud Confirmations** only if another institution later confirms fraud or a scam. Using that report to score an earlier transaction would give the model information Pomo didn’t have at the time.

| Option | How Pomo would use failed e-Transfers |
|---|---|
| 1. Exclude them from the model | Keep them for separate analysis. |
| 2. Obtain real-time data | Score attempts as they happen using a feed of all incoming e-Transfer attempts, including those that never receive a fraud report. |
| **3. Use past confirmations (selected)** | Once Pomo receives a confirmation, use it for both scoring eligibility and historical features for the next 30 days. |

**We chose Option 3 for failed transfers.** Pomo cannot score a failed incoming e-Transfer when it happens. Once Pomo receives a confirmation, it can score subsequent transactions under the 30-day rule. The failed e-Transfer stays outside the 48-hour target.

**Historical features.** During data processing, we’ll calculate two counts for each customer as of each transaction. Count each incoming e-Transfer once if Pomo received a fraud or scam confirmation for it in the preceding **30 days**. Use the confirmation receipt time, regardless of when the transfer occurred.

- `ConfirmedCompletedCount30D` counts completed incoming e-Transfers that meet this condition.
- `ConfirmedFailedCount30D` counts failed incoming e-Transfers that meet this condition.

If either count is greater than zero, the transaction meets the 30-day eligibility condition. Both counts also serve as model features. In the July 5 example, the July 3 report contributes to `ConfirmedFailedCount30D`.


## Scoring assumptions

- **Final historical labels.** We assume **Fraud Confirmations** contains all final fraud and scam confirmations for the historical data used in training, validation, and testing. We can assign labels directly from this table without an additional waiting period.

- **Incoming e-Transfers.** Only completed incoming e-Transfers from other financial institutions count toward the 48-hour target. Confirmations for both completed and failed incoming e-Transfers count toward 30-day eligibility.
- **Which accounts count?** Use all Pomo accounts belonging to the same `CustomerID`. An incoming e-Transfer that posts to account A can make a payment from account B eligible for scoring.
- **What can the model know?** Use only information available when Pomo scores the event. For an incoming e-Transfer or EFT, use the time it posts. For an outgoing payment, use the request time.
- **Score interpretation.** Suppose a customer received three completed incoming e-Transfers from other financial institutions in the past 48 hours. A score of 85% means the model estimates an 85% chance that another financial institution will later confirm **at least one of the three** was linked to fraud or a scam. The score doesn’t tell us which one.

## Three scoring approaches we considered

We considered three ways to decide when to run the model. Each approach uses one training row per scoring event.

| Approach | When Pomo scores | Main trade-off |
|---|---|---|
| 1. Eligible outgoing requests only | Score an outgoing e-Transfer, EFT, or bill payment if the customer received a completed incoming e-Transfer from another financial institution in the past 48 hours. | Pomo can act at this point, but the first score waits for an outgoing payment request. |
| 2. Every transaction | Score every incoming and outgoing transaction. | If no incoming e-Transfer from another financial institution was completed during the lookback window, the target is automatically `0`. Including these easy cases can inflate accuracy. |
| **3. Every transaction that meets either eligibility condition (selected)** | Score all incoming and outgoing transactions when the customer has a completed incoming e-Transfer in the past 48 hours or a fraud or scam confirmation received in the past 30 days. | Pomo can reassess risk as the customer transacts. Transactions eligible only through the 30-day rule always have a target of `0`. |

We chose Approach 3 so Pomo can score a transaction as soon as an incoming e-Transfer posts and continue scoring after a recent fraud or scam confirmation. Approach 1 would make Pomo wait for an outgoing request. Approach 2 would also score transactions that meet neither condition.

Each eligible transaction receives a fresh score based on the information available at that moment, including any new transaction activity since the previous assessment. The new score may increase, decrease, or remain unchanged. Each transaction retains its original score.

## Time windows for eligibility, labels, and features

| Window | Question it answers | How many windows? | How to apply it |
|---|---|---|---|
| Eligibility | Should Pomo score this transaction? | **Two rolling windows. Either one can qualify the transaction.** | Check for a completed incoming e-Transfer from another financial institution in the past **48 hours** or a confirmation Pomo received in the past **30 days** for a completed or failed incoming e-Transfer. |
| Target lookback | Which incoming e-Transfers can determine the label? | **One rolling 48-hour window.** | Include only incoming e-Transfers from other financial institutions that posted during this window, including the current one if applicable. |
| Feature lookback | What can the customer’s history tell us about this transaction? | **As many windows as needed.** We’ll choose the lookback for each feature as we develop it. | Both fraud and scam confirmation counts use the **30 days** before scoring, based on when Pomo received each confirmation. We’ll choose the windows for counting distinct e-Transfer senders and recipients later. |

| Window | Training | Validation | Testing | Live prediction |
|---|---|---|---|---|
| Eligibility (48 hours or 30 days) | Yes | Yes | Yes | Yes |
| Assign the target label using the 48-hour lookback | Yes | Yes | Yes | No |
| Feature lookback | Yes | Yes | Yes | Yes |

Apply the same eligibility and feature rules when reconstructing historical predictions and scoring live transactions. Only confirmations Pomo had received by scoring time can affect eligibility or features. Later confirmations are used to assign historical labels.

### Example of feature lookbacks

The 30-day window for confirmation counts is agreed. The other lookback periods below are illustrative.

At 8:20 a.m., a customer requests a $1,900 e-Transfer. A $2,000 incoming e-Transfer posted 15 minutes earlier. Last week, Pomo received a scam confirmation for a separate failed e-Transfer.

| Feature calculated at 8:20 a.m. | Lookback | Example value |
|---|---|---:|
| Completed incoming e-Transfers | 1 hour | 1 |
| Fraud or scam confirmations received for failed incoming e-Transfers | 30 days | 1 |
| Money received through completed e-Transfers | 1 hour | $2,000 |
| Distinct e-Transfer senders | 7 days | 4 |
| Average amount of prior outgoing e-Transfers | 30 days | $150 |

The $2,000 incoming e-Transfer and last week’s confirmation each qualify the request under Approach 3. Pomo scores it once. The 30-day average shows that the new request is more than 12 times the customer’s usual amount.

## Which transactions enter the modeling dataset?

Keep all transactions in **Transaction Fact** for feature engineering. An ineligible transaction can still provide historical context for a later eligible transaction. Use only information available at scoring time and within each feature’s lookback window.

Apply the eligibility filter when building the final modeling dataset. Include one row per eligible transaction so the model trains on the same types of transactions it will score during inference.

### Training dataset creation

We start with **Transaction Fact**, which contains all completed transactions.

1. Apply the eligibility criteria to identify transactions that qualify for scoring. Keep the full transaction history available for feature engineering.
2. Engineer features for each eligible transaction using **Customer Dim**, **Transaction Fact**, **Device Fact**, and **Fraud Confirmations**. Use only information available at scoring time.
3. Create the target column using the 48-hour target lookback and finalized **Fraud Confirmations**.

## Target variable definition

For each eligible transaction, identify all incoming e-Transfers from other financial institutions that posted to the customer’s accounts in the preceding 48 hours. Include the current transaction if it is itself a completed incoming e-Transfer from another financial institution. Match the e-Transfer reference numbers against **Fraud Confirmations**.

| Target | Definition |
|---|---|
| `1` | After scoring, Pomo received a fraud or scam confirmation for at least one of those incoming e-Transfers. |
| `0` | No such confirmation arrived after scoring, or there were no completed incoming e-Transfers in the 48-hour window. |

One incoming e-Transfer confirmed as fraud or a scam can give multiple transactions a positive label.

When evaluating the model, report results separately for transactions with a completed incoming e-Transfer in the past 48 hours. Including transactions eligible only through past confirmations can inflate overall accuracy because their labels are always `0`.
