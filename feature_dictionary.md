# Feature dictionary

These are candidate features for the [Pomo fraud model](methodology.md). We’ll evaluate them during exploratory data analysis (EDA) before deciding which to use for training.

## Customer characteristics

Join **Customer Dim** to **Transaction Fact** on `CustomerID`. Keep all nine original customer columns in the joined dataset, including the city, email address, phone number, and date of birth. Add the four features below without overwriting any source values.

The table lists only the new features. We’ll select model inputs separately. For example, we can keep `CustomerPhone` to calculate the area code match and give the model just the match indicator.

Calculate age, tenure, and email age using the calendar date of each transaction’s `TransactionTimestamp`.

| Feature | Source in Customer Dim | Calculation | Why consider it? |
|---|---|---|---|
| `CustomerAgeYears` | `CustomerDOB` | Count completed years on the transaction date. Subtract one from the difference in calendar years if the customer’s birthday is still ahead that year. | Explore whether the share of transactions labeled `1` varies by customer age. |
| `CustomerTenureDays` | `OnboardingDate` | Count calendar days from onboarding to the transaction date. The day after onboarding is day 1. | Short tenure may be associated with fraud or scams. Measuring days distinguishes a customer who joined yesterday from one who joined four weeks ago. |
| `EmailAgeDays` | `EmailCreatedOn` | Count calendar days from email creation to the transaction date. An email created that day is 0 days old. | Explore whether email age adds information beyond customer tenure. |
| `IsPhoneProvinceMatch` | `CustomerPhone`, `CustomerProvince` | Use `1` if the area code serves the customer’s province, `0` if it serves a different region only, and leave it missing if the code can’t be mapped. | Explore whether the positive rate differs between matches and mismatches. |

**Shared area codes.** Use the [Canadian Numbering Administrator’s area code history](https://cnac.ca/npa_codes/NPA_History.pdf) to look up **all** provinces served by the code. Set `IsPhoneProvinceMatch` to `1` if `CustomerProvince` matches **any** province in that list. A customer only needs to match one.

The [CRTC confirms that 782 and 902 serve both Nova Scotia and Prince Edward Island](https://crtc.gc.ca/eng/archive/2026/2026-190.htm). Apply the same rule to both codes.

| Area code | Nova Scotia | Prince Edward Island | Ontario |
|---|---|---|---|
| 902 | 1 | 1 | 0 |
| 782 | 1 | 1 | 0 |

If the area code is missing or unmapped, leave the feature missing. An area code alone cannot verify a customer’s residence.

### Example

A customer born on August 15, 2000 joined Pomo on July 30, 2026. Their age changes on their birthday, while their tenure increases each calendar day.

| Transaction date | `CustomerAgeYears` | `CustomerTenureDays` |
|---|---:|---:|
| August 14, 2026 | 25 | 15 |
| August 15, 2026 | 26 | 16 |
| September 15, 2026 | 26 | 47 |

### What to check during EDA

**Before feature engineering**

- [ ] Check for missing or invalid birth dates and onboarding dates.
- [ ] For each active customer, find their earliest transaction across all accounts. Verify that `OnboardingDate` is earlier than that date.

**After calculating the features and assigning labels**

For each group, calculate the **positive rate** by dividing the number of transactions labeled `1` by the total number of labeled transactions in that group. Count each transaction separately, even if the same customer appears several times.

- [ ] **Age.** Compare positive rates across age groups, for example 18–24, 25–34, 35–44, and 45+.
- [ ] **Email age.** Compare positive rates across email ages for customers with similar tenure. Check for email creation dates after the transaction date.
- [ ] **Phone and province.** Verify shared area codes, report unmapped codes separately, and compare positive rates for matches and mismatches.
- [ ] **Tenure.** Compare customers with **30 days or less** at Pomo against those with **more than 30 days**. First use all months together.
- [ ] **Repeat the tenure comparison within each month.** Use the month of `TransactionTimestamp`. Show the counts alongside the rates. If a group has no transactions, mark it N/A and skip that month’s comparison.

#### Why compare tenure within the same month?

This is the question we want to answer.

> When we compare customers who transacted during the same month, do transactions from customers with shorter tenure still have a higher positive rate?

**What might we conclude if we combined all months?**

Imagine a dataset with transactions from July and November. Across both months, we see these positive rates.

- Customers with 30 days or less at Pomo — **6%** (12 of 200 transactions)
- Customers with more than 30 days at Pomo — **2%** (2 of 100 transactions)

We might conclude that transactions from newer customers are three times as likely to receive a positive label.

**What happens when we look at November alone?**

- Customers with 30 days or less at Pomo — **2%** (2 of 100 transactions)
- Customers with more than 30 days at Pomo — **2%** (2 of 100 transactions)

In November, the two groups have exactly the same positive rate.

**So where did the difference between 6% and 2% come from?**

In this example, July had 10 positive labels out of 100 transactions. Nobody joined Pomo before July 1, so every July transaction went into the shorter-tenure group. Adding July raised that group’s rate from 2% to 6%. The longer-tenure group had no July transactions, so its rate stayed at 2%.

That’s how we could mistakenly attribute July’s higher positive rate to customer tenure.

**How should we interpret our results?**

- **If the difference persists within months**, we have stronger evidence that tenure may help predict the target.
- **If the difference disappears**, check whether months with higher positive rates also had more transactions from newer customers.

**What did we find in Pomo’s synthetic data?** The shorter-tenure group had a higher positive rate in each full month from August through November 2026. In November, for example, the rates were **11.56%** (51 of 441) for customers with 30 days or less and **3.53%** (325 of 9,199) for customers with more than 30 days.

## Transaction features

### Transaction timing

| Feature name | Source | Definition | Business rationale |
|---|---|---|---|
| `MinutesSinceLastIncomingETransfer` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `TransactionType`, `ActionType` | Minutes between the current transaction and the most recent completed incoming e-Transfer (`RTP`, `credit`) strictly before it, across all accounts for the same customer. Use all available prior history. Leave the value null if there is no earlier completed incoming e-Transfer. | Customers who receive proceeds of fraud or scams may move the funds out quickly. A short interval before an outgoing payment can help identify this pattern. |
| `MinutesSinceLastOutgoingTransaction` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `ActionType` | Minutes between the current transaction and the most recent completed outgoing payment (`debit`) strictly before it, across all accounts for the same customer. Include e-Transfers, EFTs, and bill payments. Use all available prior history. Leave the value null if there is no earlier completed outgoing payment. | Customers may split fraud or scam proceeds across several outgoing payments in quick succession. This feature helps capture how closely those payments follow one another. |
| `MinutesBetweenLastTwoIncomingETransfers` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `TransactionType`, `ActionType` | Minutes between the two most recent completed incoming e-Transfers (`RTP`, `credit`) across all of the customer’s accounts as of scoring time. Include the current transaction if it is a completed incoming e-Transfer. Leave the value null if fewer than two are available. | Customers may receive proceeds from several scams in quick succession. A short interval helps identify incoming e-Transfers that arrive close together. |
| `MinutesToFirstOutgoingAfterIncomingETransfer` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `TransactionType`, `ActionType` | Minutes from the latest completed incoming e-Transfer (`RTP`, `credit`) to the first subsequent outgoing payment (`debit`) across the customer’s accounts. Count the current payment if it is the first. Leave the value null until both events have occurred. Keep the interval for later transactions until the next completed incoming e-Transfer resets it to null. | When a customer splits funds across several payments, the model can still see how quickly the first payment followed the incoming e-Transfer, even hours later. |

### Transaction frequency and volume

| Feature name | Source | Definition | Business rationale |
|---|---|---|---|
| `IncomingETransferCount1H` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `TransactionType`, `ActionType` | Count completed incoming e-Transfers (`RTP`, `credit`) across all of the customer’s accounts in the **past 60 minutes (provisional)**. Include the current transaction if it is a completed incoming e-Transfer. Use `0` if none qualify. | A customer may receive proceeds from several scams in quick succession. The count captures bursts of activity that the time between the last two transfers alone can miss. |
| `OutgoingTransactionCount1H` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `ActionType` | Count all outgoing transactions (`debit`) across the customer’s accounts in a **rolling 60-minute window (provisional)**. Include e-Transfers, EFTs, and bill payments. Count the current transaction if it is outgoing. Use `0` if none qualify. | Customers may split fraud or scam proceeds across several payments in a short period. This count captures how many payments they make, even when the time since the last payment is the same. |
| `IncomingETransferAmountSum1H` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `TransactionType`, `ActionType`, `TransactionAmount` | Sum the dollar amounts of completed incoming e-Transfers (`RTP`, `credit`) across all of the customer’s accounts in a **rolling 60-minute window (provisional)**. Include the current transaction if it is a completed incoming e-Transfer. Use `0` if none qualify. | Customers may receive substantial fraud or scam proceeds through several incoming e-Transfers in quick succession. The total shows how much money came in even when two customers received the same number of transfers. |
| `OutgoingTransactionAmountSum1H` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `ActionType`, `TransactionAmount` | Sum outgoing payments (`debit`) across all of the customer’s accounts in a **rolling 60-minute window (provisional)**. Include e-Transfers, EFTs, and bill payments. Include the current transaction if it is outgoing. Use `0` if none qualify. | Customers may move substantial fraud or scam proceeds out of Pomo through one large payment or several smaller ones. Comparing this total with incoming e-Transfers over the same period helps identify rapid fund movement. |

### Fund movement and balance depletion

| Feature name | Source | Definition | Business rationale |
|---|---|---|---|
| `OutgoingToIncomingETransferAmountRatio1H` | **Transaction Fact** — `OutgoingTransactionAmountSum1H` and `IncomingETransferAmountSum1H` | Divide the total amount sent through all payment types by the total received through incoming e-Transfers across the customer’s accounts. Use the same **rolling 60-minute window (provisional)** for both totals. | Customers may quickly move most or all of the proceeds of a fraud or scam out of Pomo. A ratio near 1 means the outgoing amount closely matches the incoming e-Transfer amount. |
| `OutgoingAmountToBalanceRatio` | **Transaction Fact** — `ActionType`, `TransactionAmount`, `PomoAccountBalance` | For an outgoing payment (`debit`), divide `TransactionAmount` by the sending account’s `PomoAccountBalance` immediately before the payment. Use only that account. No lookback is needed. Leave the ratio null for incoming transactions or a zero balance. | Customers may empty an account soon after receiving fraud or scam proceeds. A ratio of `1` means the current payment would use the entire balance. |
| `OutgoingAmountToCustomerBalanceRatio` | **Transaction Fact** — `CustomerID`, `PomoAccountNumber`, `TransactionTimestamp`, `ActionType`, `TransactionAmount`, `PomoAccountBalance` | For an outgoing payment (`debit`), divide `TransactionAmount` by the sum of the customer’s balances across all Pomo accounts immediately before the payment. Leave the ratio null for incoming transactions or a zero total balance. | A customer may empty one account while keeping funds in another. A ratio of `1` means the payment would leave the customer with no funds across all Pomo accounts. |
| `CustomerBalanceDepletionCount7D` | **Transaction Fact** — `CustomerID`, `PomoAccountNumber`, `TransactionTimestamp`, `ActionType`, `TransactionAmount`, `PomoAccountBalance` | For every incoming or outgoing transaction, count completed outgoing payments in the **preceding seven days (provisional)** that reduced the customer’s combined balance across all Pomo accounts from a positive amount to exactly zero. Exclude the current transaction. Use `0` if no payments qualify. | Repeatedly emptying all accounts may indicate that a customer is using Pomo to move fraud or scam proceeds onward. The count captures how often this happened before the current transaction. |
| `CustomerBalanceDepletionRate7D` | **Transaction Fact** — `CustomerBalanceDepletionCount7D` and the count of completed outgoing payments (`debit`) for the same `CustomerID` | For each incoming or outgoing transaction, divide `CustomerBalanceDepletionCount7D` by the total number of completed outgoing payments across all the customer’s accounts in the **preceding seven days (provisional)**. Exclude the current transaction from both counts. Leave the rate null if there were no outgoing payments. Use `0` if there were payments but none reduced the combined balance to zero. | Customers who make more payments have more opportunities to empty their accounts. The rate shows how often they do so relative to how often they pay. |
| `MinutesFromIncomingETransferToZeroBalance` | **Transaction Fact** — `CustomerID`, `PomoAccountNumber`, `TransactionTimestamp`, `TransactionType`, `ActionType`, `TransactionAmount`, `PomoAccountBalance` | For the most recent qualifying cycle completed before scoring, count the minutes from the first completed incoming e-Transfer after the previous zero balance to the outgoing payment that returned the customer’s combined balance to zero. Leave the value null if no such cycle has completed. | Two customers may start sending money out equally quickly but take very different amounts of time to empty their accounts. This feature captures how quickly they finish moving the funds. |

**Notes on `OutgoingToIncomingETransferAmountRatio1H`**

- If the incoming total is zero, leave the ratio null. If the incoming total is positive and the outgoing total is zero, use `0`.
- Keep values above `1`. Customers may also spend money from an existing balance or other sources.
- The ratio alone cannot tell us which transactions happened first or which incoming funds paid for a particular outgoing transaction. Use the timing features to examine the sequence.

**Calculating the total balance for `OutgoingAmountToCustomerBalanceRatio`**

Use the sending account’s current `PomoAccountBalance`. For each other account under the same `CustomerID`, use the balance **after** its last completed transaction before scoring. Add that transaction’s amount to its recorded balance for a credit, or subtract it for a debit. Accounts with no prior activity start at zero in this simulation. No fixed lookback window applies. For a customer with one account, both balance ratios are identical.

**How to calculate `MinutesFromIncomingETransferToZeroBalance`**

- Start from the customer’s initial zero balance or the last time the combined balance across all their Pomo accounts returned to zero.
- Start the timer at the **first** completed incoming e-Transfer (`RTP`, `credit`). Later incoming transfers do not restart it.
- Stop the timer when a completed outgoing payment brings the combined balance back to zero. Skip cycles with no completed incoming e-Transfer.
- Use the last completed interval until another qualifying cycle finishes. A payment being scored cannot close a cycle for its own prediction. Once it completes, the new interval is available for subsequent transactions.

### Counterparty behavior

| Feature name | Source | Definition | Business rationale |
|---|---|---|---|
| `DistinctIncomingETransferSenderCount24H` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `TransactionType`, `ActionType`, `CounterpartyID` | Count distinct `CounterpartyID` values for completed incoming e-Transfers (`RTP`, `credit`) across all of the customer’s accounts in a **rolling 24-hour window (provisional)**. Include the current transaction if it qualifies. Use `0` if none qualify. | Customers may receive scam proceeds from several victims in a short period. The distinct sender count helps distinguish that pattern from repeated transfers from one sender. |
| `DistinctOutgoingETransferRecipientCount24H` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `TransactionType`, `ActionType`, `CounterpartyID` | Count distinct `CounterpartyID` values for outgoing e-Transfers (`RTP`, `debit`) across all of the customer’s accounts in a **rolling 24-hour window (provisional)**. Include the current transaction if it qualifies. Use `0` if none qualify. | Customers may receive scam proceeds from many senders and direct the funds to just a few recipients. This count helps identify repeated payments to the same recipients. |
| `ETransferSenderToRecipientRatio24H` | **Transaction Fact** — `DistinctIncomingETransferSenderCount24H` and `DistinctOutgoingETransferRecipientCount24H` | Divide the distinct sender count by the distinct recipient count across all customer accounts in the same **rolling 24-hour window (provisional)**. Leave the ratio null if there are no recipients. Use `0` if there are recipients but no senders. | A high ratio can help identify customers who receive e-Transfers from many senders and direct funds to relatively few recipients. |
| `NewIncomingETransferSenderCount24H` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `TransactionType`, `ActionType`, `CounterpartyID` | Count distinct senders whose first observed completed incoming e-Transfer (`RTP`, `credit`) to the customer falls within the **past 24 hours (rolling, provisional)**. Include the current transfer if it qualifies. Count each sender once and use `0` if none qualify. | Several first-time senders in a short period may signal that the customer is receiving proceeds from multiple victims. |
| `TopOutgoingETransferRecipientAmountShare24H` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `TransactionType`, `ActionType`, `CounterpartyID`, `TransactionAmount` | Sum all outgoing e-Transfers (`RTP`, `debit`) by recipient across the customer’s accounts in a **rolling 24-hour window (provisional)**. Divide the largest recipient total by the total sent to all recipients. Include the current outgoing e-Transfer. Use `1` for a single recipient and null if there are no outgoing e-Transfers. | A customer may send most of the funds to one recipient while making smaller payments to several others. Counting recipients alone can miss this concentration. |
| `NewIncomingETransferAmountShare24H` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `TransactionType`, `ActionType`, `CounterpartyID`, `TransactionAmount` | Divide the amount received from new senders by the total received through completed incoming e-Transfers (`RTP`, `credit`) across the customer’s accounts in a **rolling 24-hour window (provisional)**. Include the current incoming e-Transfer. Use `0` if all senders are established and null if there are no incoming e-Transfers. | Customers receiving scam proceeds may receive most of their money from previously unseen senders, even when those senders make up a small share of their contacts. |
| `OtherCustomersSendingToRecipientCount` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `TransactionType`, `ActionType`, `CounterpartyID` | For an outgoing e-Transfer (`RTP`, `debit`), count distinct **other** Pomo customers who sent an outgoing e-Transfer to the same `CounterpartyID` strictly before scoring time. Use all available prior history. Count each customer once across all accounts. Use `0` if no other customer qualifies and null for other transaction types or directions. | Several customers may send scam proceeds to the same recipient weeks or months apart. A short window can miss these connections. |
| `OutgoingETransferToSelectedServicesCount24H` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `TransactionType`, `ActionType`, `CounterpartyName` | Count outgoing e-Transfers (`RTP`, `debit`) to Shakepay, Gigadat, or DC Bank across all of the customer’s accounts in a **rolling 24-hour window (provisional)**. Count each transfer, including repeat payments and the current transaction if it qualifies. Use `0` if none qualify. | Customers may use these services to move scam or fraud proceeds out of Pomo. The recipient’s name alone does not establish the purpose of a payment. |

For incoming e-Transfers, `CounterpartyID` is the sender’s email address. Count each address once across all accounts in the window. One person may use multiple email addresses, so the count can overstate the number of people involved.

For `NewIncomingETransferSenderCount24H`, check all available history across the customer’s Pomo accounts up to scoring time. If a sender first sent money before the 24-hour window, a new transfer from that sender counts toward `DistinctIncomingETransferSenderCount24H` only. Customers with shorter tenure have less history, so more of their senders may appear new.

For outgoing e-Transfers, `CounterpartyID` is the email address or phone number used to send the payment. Count each identifier once across all accounts in the window. One recipient may appear under several identifiers.

For both amount shares, include every qualifying transfer in the window, including repeated transfers with the same `CounterpartyID`. For `NewIncomingETransferAmountShare24H`, use the same definition of a new sender as `NewIncomingETransferSenderCount24H`. If a sender’s first observed transfer to this customer falls within the window, include all their incoming e-Transfers in that window in the numerator.

Keep both counts alongside `ETransferSenderToRecipientRatio24H` because the same ratio can describe very different levels of activity. The ratio alone cannot tell us whether the incoming e-Transfers occurred before the outgoing ones.

### EDA considerations

#### `MinutesSinceLastIncomingETransfer`

- [ ] Compare the median elapsed time for transactions labeled `1` and `0`. Is it shorter for positive transactions?
- [ ] Group transactions by elapsed time. Show the transaction count and positive rate for each group. Does the positive rate decrease as the interval grows? Keep transactions with no prior incoming e-Transfer in a separate group.
- [ ] Repeat the comparison separately for incoming and outgoing transactions. Is the relationship stronger for outgoing payments?

#### `MinutesSinceLastOutgoingTransaction`

- [ ] For outgoing payments, compare the median time since the previous outgoing payment for transactions labeled `1` and `0`. Keep transactions with no prior outgoing payment in a separate group.
- [ ] Is the positive rate higher when both the last incoming e-Transfer and the last outgoing payment occurred recently?
- [ ] Among transactions with similar values of `MinutesSinceLastIncomingETransfer`, does the positive rate vary with the time since the last outgoing payment?

#### `MinutesBetweenLastTwoIncomingETransfers`

- [ ] Compare the median interval for transactions labeled `1` and `0`. Report separately how often fewer than two completed incoming e-Transfers were available.
- [ ] Is the relationship between short intervals and positive labels stronger when the two e-Transfers came from different senders?
- [ ] For transactions with similar values of `MinutesSinceLastIncomingETransfer`, does the positive rate vary with the interval between the last two incoming e-Transfers?

#### `MinutesToFirstOutgoingAfterIncomingETransfer`

- [ ] Check that the feature stays null before the first outgoing payment. Never use a later payment to fill in earlier rows.
- [ ] Compare the time to the first outgoing payment for transactions labeled `1` and `0`. Does the pattern differ when customers make several outgoing payments?
- [ ] For later transactions with similar values of `MinutesSinceLastIncomingETransfer`, does the positive rate differ depending on how quickly the first outgoing payment occurred?

#### `IncomingETransferCount1H`

- [ ] Compare incoming e-Transfer counts for transactions labeled `1` and `0`. Does the positive rate increase as the count rises?
- [ ] **Revisit the lookback window.** Compare the provisional rolling 60-minute window with 6, 24, and 48 hours. Check how often each window captures multiple transfers and whether it helps distinguish positive from negative transactions. Update the feature name if the chosen window changes.

#### `OutgoingTransactionCount1H`

- [ ] Does the positive rate increase as the number of outgoing transactions rises?
- [ ] Is the relationship stronger when several outgoing payments follow a recent incoming e-Transfer?
- [ ] Compare the combined count with separate counts for e-Transfers, EFTs, and bill payments. Does splitting the count by payment type help distinguish positive from negative transactions?
- [ ] **Revisit the lookback window.** Compare the provisional 60-minute window with 6, 24, and 48 hours. Update the feature name if the chosen window changes.

#### `IncomingETransferAmountSum1H`

- [ ] Compare total incoming e-Transfer amounts for transactions labeled `1` and `0`. Are the totals higher for positive transactions?
- [ ] Group transactions by total incoming amount. Does the positive rate increase as the total rises?
- [ ] For transactions with similar values of `IncomingETransferCount1H` and `TransactionAmount`, does the total incoming amount help distinguish positive from negative transactions?
- [ ] **Revisit the lookback window.** Compare the provisional 60-minute window with 6, 24, and 48 hours. Update the feature name if the chosen window changes.

#### `OutgoingTransactionAmountSum1H`

- [ ] Compare total outgoing amounts for transactions labeled `1` and `0`. Are the totals higher for positive transactions?
- [ ] Group transactions by total outgoing amount. Does the positive rate increase as the total rises?
- [ ] For transactions with similar values of `OutgoingTransactionCount1H` and `TransactionAmount`, does the total outgoing amount help distinguish positive from negative transactions?
- [ ] **Revisit the lookback window.** Compare the provisional 60-minute window with 6, 24, and 48 hours. Use the same window as `IncomingETransferAmountSum1H` when comparing the two totals. Update the feature name if the window changes.

#### `OutgoingToIncomingETransferAmountRatio1H`

- [ ] Are ratios near `1` more common for transactions labeled `1` than for those labeled `0`?
- [ ] When the ratio is near `1`, is the positive rate higher for outgoing payments made shortly after an incoming e-Transfer?
- [ ] Compare positive rates for ratios above `1` with those near or below `1`. Examine null ratios separately.
- [ ] **Revisit the lookback window.** Compare 60 minutes with 6, 24, and 48 hours. For each comparison, calculate both totals over the same window.

#### `OutgoingAmountToBalanceRatio`

- [ ] Are ratios close to `1` more common for outgoing transactions labeled `1` than for those labeled `0`?
- [ ] For each label, what percentage of outgoing payments would leave the sending account with a zero balance?
- [ ] When a payment would use nearly the entire balance, is the positive rate higher if it follows an incoming e-Transfer closely?
- [ ] Among outgoing payments with similar values of `OutgoingToIncomingETransferAmountRatio1H`, does the positive rate vary with the share of the sending account’s balance used?

#### `OutgoingAmountToCustomerBalanceRatio`

- [ ] For each label, what percentage of outgoing payments would leave the customer with zero across all accounts?
- [ ] Among customers with multiple accounts, how often does this ratio differ from `OutgoingAmountToBalanceRatio`?
- [ ] Which ratio is more predictive of a positive label? Does using both improve performance over using either one alone?

#### `CustomerBalanceDepletionCount7D`

- [ ] Compare depletion counts for transactions labeled `1` and `0`. Does the positive rate increase as the count rises?
- [ ] Does the pattern persist among customers who made similar numbers of outgoing payments during the same period?
- [ ] Would counting payments that leave a small residual balance add useful information beyond counting exact zeros?
- [ ] **Revisit the lookback window.** Compare 7, 14, and 30 days. Update the feature name if the chosen window changes.

#### `CustomerBalanceDepletionRate7D`

- [ ] Does the positive rate increase as the share of outgoing payments that empty the customer’s accounts approaches 100%?
- [ ] Does the depletion rate add predictive value beyond `CustomerBalanceDepletionCount7D`?
- [ ] Compare the relationship with the target for customers with few prior outgoing payments and those with many. Would a minimum payment count make the rate more reliable?
- [ ] When testing other lookback windows, keep the numerator and denominator aligned with the depletion count window.

#### `MinutesFromIncomingETransferToZeroBalance`

- [ ] Are prior depletion times shorter for transactions labeled `1` than for those labeled `0`? Report how often each group has no completed cycle.
- [ ] Does depletion time add predictive value beyond the depletion count and rate?
- [ ] Compare the most recent interval with the average and minimum across prior qualifying cycles.

#### `DistinctIncomingETransferSenderCount24H`

- [ ] Compare distinct sender counts for transactions labeled `1` and `0`. Do positive transactions tend to have more distinct senders?
- [ ] Does the positive rate increase as the number of distinct senders rises?
- [ ] For the same number of incoming e-Transfers over the same window, does the positive rate vary with the number of distinct senders?
- [ ] **Revisit the lookback window.** Compare 1 hour, 24 hours, 48 hours, and 7 days. Update the feature name if the chosen window changes.

#### `DistinctOutgoingETransferRecipientCount24H`

- [ ] Compare distinct recipient counts for transactions labeled `1` and `0`. Examine transactions with no outgoing e-Transfers separately.
- [ ] Is the positive rate higher when customers receive e-Transfers from many distinct senders but send e-Transfers to few distinct recipients?
- [ ] For the same number of outgoing e-Transfers over the same window, does the positive rate vary with the number of distinct recipients?
- [ ] **Revisit the lookback window.** Compare 1 hour, 24 hours, 48 hours, and 7 days. Use the same window for sender and recipient counts when comparing them. Update the feature name if the chosen window changes.

#### `ETransferSenderToRecipientRatio24H`

- [ ] Compare sender-to-recipient ratios for transactions labeled `1` and `0`. Are ratios higher for positive transactions?
- [ ] Group transactions by ratio. Does the positive rate rise as the ratio increases? Examine null ratios separately.
- [ ] Is a high ratio more informative when the total incoming e-Transfer amount is also high over the same window?
- [ ] Does adding the ratio improve predictive performance compared with using the two underlying counts alone?

#### `NewIncomingETransferSenderCount24H`

- [ ] Compare new sender counts for transactions labeled `1` and `0`. Do positive transactions tend to have more new senders?
- [ ] Does the positive rate increase as the number of new senders rises?
- [ ] For the same number of distinct incoming senders, does knowing how many are new add predictive value?
- [ ] Repeat the comparison among customers with similar tenure. Does the relationship persist?

#### `TopOutgoingETransferRecipientAmountShare24H`

- [ ] Do transactions labeled `1` tend to have a higher share of outgoing e-Transfer funds going to one recipient?
- [ ] Does the relationship persist when comparing customers with the same number of distinct recipients?
- [ ] Is a high share more informative when the customer also receives e-Transfers from many distinct senders?
- [ ] Examine single-recipient windows separately. How often do they account for a share of `1`?

#### `NewIncomingETransferAmountShare24H`

- [ ] Is the share of incoming e-Transfer funds from new senders higher for transactions labeled `1`?
- [ ] Does the relationship persist among customers with similar tenure?
- [ ] Does this share add predictive value beyond `NewIncomingETransferSenderCount24H`?
- [ ] Is a high share more informative when the total incoming e-Transfer amount over the same window is large?

#### `OtherCustomersSendingToRecipientCount`

- [ ] Among outgoing e-Transfers, how does the positive rate vary with the number of other customers who have paid the same recipient?
- [ ] Repeat the comparison using only the previous 7 days. Does recent activity distinguish positive and negative cases better than all available prior history?
- [ ] Compare recipients first seen around the same time. Recipients with longer histories have had more time to accumulate senders.
- [ ] Where possible, examine businesses and payment processors separately. Many unrelated customers may legitimately pay the same business.

#### `OutgoingETransferToSelectedServicesCount24H`

- [ ] How does the positive rate compare for customers with similar outgoing e-Transfer activity who made zero, one, or multiple payments to these services?
- [ ] Examine Shakepay, Gigadat, and DC Bank separately. Does one service explain most of the relationship?
- [ ] Does the relationship hold with a shorter or longer lookback than 24 hours?
