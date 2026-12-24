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
| `MinutesSinceLastManuallyAcceptedIncomingETransfer` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `TransactionType`, `ActionType`, `IsAutoDepositEnabled` | Minutes between the current transaction and the most recent incoming e-Transfer the customer manually accepted (`RTP`, `credit`, `IsAutoDepositEnabled = false`) strictly before it. Use all available prior history across the customer’s accounts. Leave the value null if there was no earlier manual acceptance. | A customer may send money out soon after manually accepting an intercepted e-Transfer. This feature preserves the time since manual acceptance even if another e-Transfer was automatically deposited in between. |
| `MinutesSinceLastOutgoingTransaction` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `ActionType` | Minutes between the current transaction and the most recent completed outgoing payment (`debit`) strictly before it, across all accounts for the same customer. Include e-Transfers, EFTs, and bill payments. Use all available prior history. Leave the value null if there is no earlier completed outgoing payment. | Customers may split fraud or scam proceeds across several outgoing payments in quick succession. This feature helps capture how closely those payments follow one another. |
| `MinutesBetweenLastTwoIncomingETransfers` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `TransactionType`, `ActionType` | Minutes between the two most recent completed incoming e-Transfers (`RTP`, `credit`) across all of the customer’s accounts as of scoring time. Include the current transaction if it is a completed incoming e-Transfer. Leave the value null if fewer than two are available. | Customers may receive proceeds from several scams in quick succession. A short interval helps identify incoming e-Transfers that arrive close together. |
| `MinutesToFirstOutgoingAfterIncomingETransfer` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `TransactionType`, `ActionType` | Minutes from the latest completed incoming e-Transfer (`RTP`, `credit`) to the first subsequent outgoing payment (`debit`) across the customer’s accounts. Count the current payment if it is the first. Leave the value null until both events have occurred. Keep the interval for later transactions until the next completed incoming e-Transfer resets it to null. | When a customer splits funds across several payments, the model can still see how quickly the first payment followed the incoming e-Transfer, even hours later. |

### Transaction frequency and volume

| Feature name | Source | Definition | Business rationale |
|---|---|---|---|
| `IncomingETransferCount1H` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `TransactionType`, `ActionType` | Count completed incoming e-Transfers (`RTP`, `credit`) across all of the customer’s accounts in the **past 60 minutes (provisional)**. Include the current transaction if it is a completed incoming e-Transfer. Use `0` if none qualify. | A customer may receive proceeds from several scams in quick succession. The count captures bursts of activity that the time between the last two transfers alone can miss. |
| `IncomingETransferCount48H` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `TransactionType`, `ActionType` | Count all completed incoming e-Transfers (`RTP`, `credit`) across the customer’s accounts in the **past 48 hours**, whether accepted manually or deposited automatically. Include the current transaction if it qualifies. Use `0` if none qualify. | This count covers the full target lookback window and puts the number of manually accepted e-Transfers in context. Three manual acceptances out of three transfers may carry a different risk than three out of fifteen. |
| `ManuallyAcceptedIncomingETransferCount48H` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `TransactionType`, `ActionType`, `IsAutoDepositEnabled` | Count completed incoming e-Transfers (`RTP`, `credit`) with `IsAutoDepositEnabled = false` across all of the customer’s accounts in the **past 48 hours**. Include the current transaction if it qualifies. Use `0` if none qualify. | Intercepted e-Transfers may require manual acceptance. This count keeps that information available when scoring later transactions, even in a different session. |
| `OutgoingTransactionCount1H` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `ActionType` | Count all outgoing transactions (`debit`) across the customer’s accounts in a **rolling 60-minute window (provisional)**. Include e-Transfers, EFTs, and bill payments. Count the current transaction if it is outgoing. Use `0` if none qualify. | Customers may split fraud or scam proceeds across several payments in a short period. This count captures how many payments they make, even when the time since the last payment is the same. |
| `IncomingETransferAmountSum1H` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `TransactionType`, `ActionType`, `TransactionAmount` | Sum the dollar amounts of completed incoming e-Transfers (`RTP`, `credit`) across all of the customer’s accounts in a **rolling 60-minute window (provisional)**. Include the current transaction if it is a completed incoming e-Transfer. Use `0` if none qualify. | Customers may receive substantial fraud or scam proceeds through several incoming e-Transfers in quick succession. The total shows how much money came in even when two customers received the same number of transfers. |
| `OutgoingTransactionAmountSum1H` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `ActionType`, `TransactionAmount` | Sum outgoing payments (`debit`) across all of the customer’s accounts in a **rolling 60-minute window (provisional)**. Include e-Transfers, EFTs, and bill payments. Include the current transaction if it is outgoing. Use `0` if none qualify. | Customers may move substantial fraud or scam proceeds out of Pomo through one large payment or several smaller ones. Comparing this total with incoming e-Transfers over the same period helps identify rapid fund movement. |

### Fund movement and balance depletion

| Feature name | Source | Definition | Business rationale |
|---|---|---|---|
| `OutgoingToIncomingETransferAmountRatio1H` | **Transaction Fact** — `OutgoingTransactionAmountSum1H` and `IncomingETransferAmountSum1H` | Divide the total amount sent through all payment types by the total received through incoming e-Transfers across the customer’s accounts. Use the same **rolling 60-minute window (provisional)** for both totals. | Customers may quickly move most or all of the proceeds of a fraud or scam out of Pomo. A ratio near 1 means the outgoing amount closely matches the incoming e-Transfer amount. |
| `OutgoingAmountSinceLastIncomingETransferRatio` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `TransactionType`, `ActionType`, `TransactionAmount` | Sum all outgoing payments (`debit`) across the customer’s accounts after the latest completed incoming e-Transfer (`RTP`, `credit`), including the current payment if outgoing. Divide by the amount of that incoming e-Transfer. Each new incoming e-Transfer resets the ratio to `0`. Keep values above `1`. Leave the ratio null if there is no completed incoming e-Transfer or its amount is zero. | Customers may split scam proceeds across several payments. This ratio shows how much they sent out after receiving the latest e-Transfer, without assuming which funds paid for those payments. |
| `OutgoingAmountToBalanceRatio` | **Transaction Fact** — `ActionType`, `TransactionAmount`, `PomoAccountBalance` | For an outgoing payment (`debit`), divide `TransactionAmount` by the sending account’s `PomoAccountBalance` immediately before the payment. Use only that account. No lookback is needed. Leave the ratio null for incoming transactions or a zero balance. | Customers may empty an account soon after receiving fraud or scam proceeds. A ratio of `1` means the current payment would use the entire balance. |
| `OutgoingAmountToCustomerBalanceRatio` | **Transaction Fact** — `CustomerID`, `PomoAccountNumber`, `TransactionTimestamp`, `ActionType`, `TransactionAmount`, `PomoAccountBalance` | For an outgoing payment (`debit`), divide `TransactionAmount` by the sum of the customer’s balances across all Pomo accounts immediately before the payment. Leave the ratio null for incoming transactions or a zero total balance. | A customer may empty one account while keeping funds in another. A ratio of `1` means the payment would leave the customer with no funds across all Pomo accounts. |
| `IncomingETransferShareOfCustomerBalance` | **Transaction Fact** — `CustomerID`, `PomoAccountNumber`, `TransactionTimestamp`, `TransactionType`, `ActionType`, `TransactionAmount`, `PomoAccountBalance` | For a completed incoming e-Transfer (`RTP`, `credit`), divide its amount by the customer’s total balance immediately after it posts. Calculate that balance by adding the transfer amount once to the combined balance across all Pomo accounts immediately before the transfer. Leave the ratio null for other transactions or a zero denominator. | **Optional candidate.** Customers who use Pomo to move fraud proceeds onward may keep little money at Pomo between transfers. Each new incoming e-Transfer may then account for nearly their entire balance. |
| `CustomerBalanceDepletionCount7D` | **Transaction Fact** — `CustomerID`, `PomoAccountNumber`, `TransactionTimestamp`, `ActionType`, `TransactionAmount`, `PomoAccountBalance` | For every incoming or outgoing transaction, count completed outgoing payments in the **preceding seven days (provisional)** that reduced the customer’s combined balance across all Pomo accounts from a positive amount to exactly zero. Exclude the current transaction. Use `0` if no payments qualify. | Repeatedly emptying all accounts may indicate that a customer is using Pomo to move fraud or scam proceeds onward. The count captures how often this happened before the current transaction. |
| `CustomerBalanceDepletionRate7D` | **Transaction Fact** — `CustomerBalanceDepletionCount7D` and the count of completed outgoing payments (`debit`) for the same `CustomerID` | For each incoming or outgoing transaction, divide `CustomerBalanceDepletionCount7D` by the total number of completed outgoing payments across all the customer’s accounts in the **preceding seven days (provisional)**. Exclude the current transaction from both counts. Leave the rate null if there were no outgoing payments. Use `0` if there were payments but none reduced the combined balance to zero. | Customers who make more payments have more opportunities to empty their accounts. The rate shows how often they do so relative to how often they pay. |
| `MinutesFromIncomingETransferToZeroBalance` | **Transaction Fact** — `CustomerID`, `PomoAccountNumber`, `TransactionTimestamp`, `TransactionType`, `ActionType`, `TransactionAmount`, `PomoAccountBalance` | For the most recent qualifying cycle completed before scoring, count the minutes from the first completed incoming e-Transfer after the previous zero balance to the outgoing payment that returned the customer’s combined balance to zero. Leave the value null if no such cycle has completed. | Two customers may start sending money out equally quickly but take very different amounts of time to empty their accounts. This feature captures how quickly they finish moving the funds. |
| `RapidBalanceDepletionCount30D` | **Transaction Fact** — `CustomerID`, `PomoAccountNumber`, `TransactionTimestamp`, `TransactionType`, `ActionType`, `TransactionAmount`, `PomoAccountBalance` | Count how often the customer’s combined balance across all Pomo accounts returned to zero in the **preceding 30 days** within **60 minutes** of the first completed incoming e-Transfer in that cycle. Exclude the current transaction. Use `0` if no cycles qualify. Both windows are provisional. | Customers who repeatedly move fraud or scam proceeds through Pomo may empty their accounts shortly after receiving the funds, even when they split the money across several payments. |
| `RapidOutflowCount7D` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `TransactionType`, `ActionType` | Count how often the first outgoing payment after the latest completed incoming e-Transfer occurred within **60 minutes**. Count qualifying payments in the **rolling seven days** up to and including the current transaction, across all of the customer’s accounts. Use `0` if none qualify. Both time windows are provisional. | A customer may repeatedly move fraud or scam proceeds out soon after receiving them, even when some money remains in the account. |
| `RapidOutflowRate7D` | **Transaction Fact** — `RapidOutflowCount7D` and `CompletedOutflowSequenceCount7D` | Divide `RapidOutflowCount7D` by the number of completed sequences in the same rolling seven days. Include the current payment if it completes a sequence. Leave the rate null if no sequences have been completed. Use `0` if none of the completed sequences were rapid. | Two customers may have the same number of rapid outflows. The rate shows how consistently each customer sends money out within 60 minutes of receiving an e-Transfer. |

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

**How to calculate `RapidBalanceDepletionCount30D`**

Use the same cycles as `MinutesFromIncomingETransferToZeroBalance`. Count each cycle once, when the payment that returns the balance to zero completes. Include it if the elapsed time was 60 minutes or less and that payment occurred in the 30 days before scoring. The first incoming e-Transfer can fall just outside the 30-day window.

**How to calculate `RapidOutflowCount7D`**

1. Process each customer’s transactions in time order across all accounts. Start a timer at each completed incoming e-Transfer (`RTP`, `credit`). A newer one restarts the timer. Incoming EFTs leave it unchanged.
2. Stop the timer at the first outgoing e-Transfer, EFT, or bill payment (`debit`). Mark that payment once if the elapsed time is 60 minutes or less. Ignore further payments until another incoming e-Transfer starts a new timer.
3. At each transaction, count marked payments from the past 168 hours. Include the current payment if it qualifies. A mark expires exactly 168 hours after the outgoing payment, even if the incoming e-Transfer occurred before the window began.

For example, incoming e-Transfers at 9:00 and 9:20 followed by payments at 9:45 and 9:50 add **one** to the count. The 9:45 payment is 25 minutes after the latest incoming e-Transfer. Its mark expires at 9:45 seven days later.

**How to calculate the denominator for `RapidOutflowRate7D`**

Use the same timer as above. Count every first outgoing payment that stops the timer in the past 168 hours, even if it took more than 60 minutes. Each payment counts once, at the time it occurs. An incoming e-Transfer with no outgoing payment yet contributes to neither count.

Keep `CompletedOutflowSequenceCount7D` as an intermediate calculation for now. For example, if 3 of 5 completed sequences were rapid, the rate is `3 / 5 = 0.6` (60%).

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
| `OutgoingAmountShareToSelectedServices24H` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `TransactionType`, `ActionType`, `CounterpartyName`, `TransactionAmount` | Divide the amount sent by outgoing e-Transfer (`RTP`, `debit`) to Shakepay, Gigadat, or DC Bank by the total amount sent through all outgoing e-Transfers, EFTs, and bill payments. Use the same **rolling 24-hour window (provisional)** across all customer accounts for both totals. Include the current payment where applicable. Use `0` if none of the outgoing amount went to these services and null if the total outgoing amount is zero. | Two customers may pay these services equally often while directing very different shares of their outgoing funds to them. A high share may help identify customers who use these services to move fraud or scam proceeds out of Pomo. |
| `IsIntendedRecipientContactMismatch` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `TransactionType`, `ActionType`, `IntendedRecipientEmail`, `IntendedRecipientPhone`. **Customer Dim** — `CustomerID`, `CustomerEmail`, `CustomerPhone` | For a completed incoming e-Transfer (`RTP`, `credit`), compare the intended recipient’s email or phone with the customer’s corresponding registered contact at scoring time. Use `1` for a mismatch, `0` for a match, and null if the comparison is unavailable or the transaction is of another type or direction. | A mismatch may indicate that someone other than the intended recipient accepted the transfer. Customers may also legitimately use another email address or phone number. |
| `IncomingETransferContactMismatchCount48H` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`. **Transaction Fact** and **Customer Dim** — `IsIntendedRecipientContactMismatch` | At each transaction, count incoming e-Transfers flagged `1` across the customer’s accounts in the **past 48 hours**. Include the current transfer if it qualifies. Ignore null flags and use `0` if no mismatches were observed. | A later payment can follow a possible interception. The count preserves that information even when the current transaction has no intended recipient contact to compare. |

For incoming e-Transfers, `CounterpartyID` is the sender’s email address. Count each address once across all accounts in the window. One person may use multiple email addresses, so the count can overstate the number of people involved.

For `NewIncomingETransferSenderCount24H`, check all available history across the customer’s Pomo accounts up to scoring time. If a sender first sent money before the 24-hour window, a new transfer from that sender counts toward `DistinctIncomingETransferSenderCount24H` only. Customers with shorter tenure have less history, so more of their senders may appear new.

For outgoing e-Transfers, `CounterpartyID` is the email address or phone number used to send the payment. Count each identifier once across all accounts in the window. One recipient may appear under several identifiers.

For all three amount shares, include every qualifying transfer in the window, including repeated transfers with the same `CounterpartyID`. For `NewIncomingETransferAmountShare24H`, use the same definition of a new sender as `NewIncomingETransferSenderCount24H`. If a sender’s first observed transfer to this customer falls within the window, include all their incoming e-Transfers in that window in the numerator.

Keep both counts alongside `ETransferSenderToRecipientRatio24H` because the same ratio can describe very different levels of activity. The ratio alone cannot tell us whether the incoming e-Transfers occurred before the outgoing ones.

For both contact features, standardize email addresses and phone numbers before comparing the contact method used for the transfer. If either side of that comparison is missing, leave the flag null. Keep each transfer’s original flag when calculating the 48-hour count so later contact changes cannot alter past comparisons.

### Test transaction behavior

| Feature name | Source | Definition | Business rationale |
|---|---|---|---|
| `TestTransactionSequenceCount24H` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `ActionType`, `TransactionAmount` | Count pairs of transactions completed in the **past 24 hours** across all of the customer’s accounts. Each pair must have one incoming transaction (`credit`) and one outgoing transaction (`debit`), in either order, **at most 60 minutes apart**. Each amount must be **less than $10**. Include all transaction types. Use `0` if no pairs qualify. | Customers may test whether they can move money into and out of Pomo before moving larger proceeds of fraud or scams. Small transactions in only one direction do not qualify. |
| `MinutesSinceLastTestTransactionSequence` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `ActionType`, `TransactionAmount` | Minutes since the second transaction of the most recent pair defined above. Use all available history across the customer’s accounts up to scoring time, including pairs completed more than 24 hours ago. Use `0` if the current transaction completes a pair and null if no pair has been completed. | Customers may move fraud or scam proceeds shortly after testing whether they can move money through Pomo. Even when two customers have each completed one pair, it may have been minutes ago for one and hours ago for the other. |

Process transactions in time order. Match each qualifying transaction to the earliest unmatched transaction in the opposite direction that meets the amount and time limits. Use each transaction only once. The amounts can differ.

Count a pair when its second transaction occurs, including the current transaction if it completes a pair. The first transaction can fall just outside the 24-hour window. The amount threshold and both time windows are provisional.

### Session behavior

| Feature name | Source | Definition | Business rationale |
|---|---|---|---|
| `HasPriorIncomingETransferInSameSession` | **Transaction Fact** — `CustomerID`, `SessionID`, `TransactionTimestamp`, `TransactionType`, `ActionType`, `CustomerInitiated`, `IsAutoDepositEnabled` | For a customer-initiated outgoing payment (`debit`) with a session ID, use `1` if the same customer manually accepted an incoming e-Transfer (`RTP`, `credit`, `IsAutoDepositEnabled = false`) strictly earlier in that session, across any of their accounts. Otherwise, use `0`. Leave the value null for incoming transactions, non-customer-initiated payments, or missing session IDs. | A customer may log in, manually accept an intercepted e-Transfer, and immediately send money out during the same app session. This pattern can suggest interception, but it cannot establish it on its own. |

### EDA considerations

#### `MinutesSinceLastIncomingETransfer`

- [ ] Compare the median elapsed time for transactions labeled `1` and `0`. Is it shorter for positive transactions?
- [ ] Group transactions by elapsed time. Show the transaction count and positive rate for each group. Does the positive rate decrease as the interval grows? Keep transactions with no prior incoming e-Transfer in a separate group.
- [ ] Repeat the comparison separately for incoming and outgoing transactions. Is the relationship stronger for outgoing payments?

#### `MinutesSinceLastManuallyAcceptedIncomingETransfer`

**Synthetic data limitation.** Each simulated customer has a fixed auto-deposit setting. Whenever this feature has a value, it equals `MinutesSinceLastIncomingETransfer`. The simulation cannot show whether knowing both times helps when a customer uses both deposit methods.

- [ ] In real data, how often does an automatic deposit occur between a manual acceptance and an outgoing payment?
- [ ] For customers who use both methods, are shorter intervals between manual acceptance and an outgoing payment associated with higher rates of confirmed interception?
- [ ] On real data, does this feature improve predictions beyond `MinutesSinceLastIncomingETransfer` and `ManuallyAcceptedIncomingETransferCount48H`?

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

#### `IncomingETransferCount48H`

- [ ] How does the positive rate change as the 48-hour count increases? Include transactions with a count of `0`, since failed attempts can still lead to a positive label.
- [ ] Does using both the 1-hour and 48-hour counts improve predictions compared with using either count alone?
- [ ] When the 48-hour count is greater than zero, does adding the share of manually accepted e-Transfers improve predictions beyond using the total and manually accepted counts together?

#### `ManuallyAcceptedIncomingETransferCount48H`

- [ ] Among completed incoming e-Transfers, compare the percentage later confirmed as intercepted for manually accepted and automatically deposited transfers.
- [ ] For transactions with the same total number of completed incoming e-Transfers in the past 48 hours, does the positive rate rise as the manually accepted count increases?
- [ ] When at least one incoming e-Transfer was completed in the past 48 hours, does the share accepted manually help distinguish positive from negative cases better than the count?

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

#### `OutgoingAmountSinceLastIncomingETransferRatio`

- [ ] Among transactions with similar values of `OutgoingToIncomingETransferAmountRatio1H`, does the positive rate differ when most payments followed the latest incoming e-Transfer?
- [ ] When this ratio approaches `1`, is the positive rate higher if the customer sent the money out within minutes rather than hours?
- [ ] When several incoming e-Transfers arrive in quick succession, how often does resetting the ratio hide earlier outgoing payments?

#### `OutgoingAmountToBalanceRatio`

- [ ] Are ratios close to `1` more common for outgoing transactions labeled `1` than for those labeled `0`?
- [ ] For each label, what percentage of outgoing payments would leave the sending account with a zero balance?
- [ ] When a payment would use nearly the entire balance, is the positive rate higher if it follows an incoming e-Transfer closely?
- [ ] Among outgoing payments with similar values of `OutgoingToIncomingETransferAmountRatio1H`, does the positive rate vary with the share of the sending account’s balance used?

#### `OutgoingAmountToCustomerBalanceRatio`

- [ ] For each label, what percentage of outgoing payments would leave the customer with zero across all accounts?
- [ ] Among customers with multiple accounts, how often does this ratio differ from `OutgoingAmountToBalanceRatio`?
- [ ] Which ratio is more predictive of a positive label? Does using both improve performance over using either one alone?

#### `IncomingETransferShareOfCustomerBalance`

- [ ] Among completed incoming e-Transfers, are ratios near `1` associated with a higher positive rate?
- [ ] Examine incoming e-Transfers that are the customer’s first transaction separately. They always produce a ratio of `1` in the simulation because all accounts start at zero.
- [ ] For later transfers, does the relationship persist among customers with similar tenure?
- [ ] When several incoming e-Transfers arrive before any money leaves, the earlier transfers increase the balance. Does the ratio still help identify positive cases later in the sequence?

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

#### `RapidBalanceDepletionCount30D`

- [ ] Compare positive rates for transactions with zero, one, and two or more qualifying cycles. How many distinct customers contribute to each group?
- [ ] Compare the 60-minute threshold with longer intervals, such as 3 or 6 hours. Does the 30-day lookback capture enough repeated activity?
- [ ] Does this count improve predictions beyond `CustomerBalanceDepletionCount7D` and `MinutesFromIncomingETransferToZeroBalance`?

#### `RapidOutflowCount7D`

- [ ] Does the positive rate increase with repeated rapid outflows among customers with similar transaction counts?
- [ ] Compare 15-, 30-, and 60-minute thresholds. Does the seven-day lookback capture enough repeated activity?
- [ ] Does the count add predictive value beyond `MinutesToFirstOutgoingAfterIncomingETransfer` and `CustomerBalanceDepletionCount7D`?

#### `RapidOutflowRate7D`

- [ ] Does the positive rate rise as the share of rapid outflows increases?
- [ ] Compare rates based on one or two completed sequences with rates based on many. Would a minimum number of sequences make the rate more reliable?
- [ ] Does the rate improve predictions beyond `RapidOutflowCount7D` alone? Does adding `CompletedOutflowSequenceCount7D` as a separate feature improve them further?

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

#### `OutgoingAmountShareToSelectedServices24H`

- [ ] Does the positive rate increase as the share of outgoing funds sent to these services rises?
- [ ] Does this share add predictive value beyond `OutgoingETransferToSelectedServicesCount24H`?
- [ ] Does the relationship persist when comparing customers with similar total outgoing amounts over the same 24 hours?

#### `IsIntendedRecipientContactMismatch`

**Synthetic data limitation for both contact features.** All 15,750 simulated incoming e-Transfers have matching contact details. We need real data to assess whether either feature helps detect interception.

- [ ] How often do contacts match, differ, or lack enough information for comparison? Check email and phone separately.
- [ ] Compare confirmed interception rates for matches and mismatches. How often do alternate contact details explain legitimate mismatches?

#### `IncomingETransferContactMismatchCount48H`

- [ ] On subsequent outgoing payments, how does the positive rate vary with zero, one, or multiple observed mismatches?
- [ ] For a count of zero, distinguish cases where all contacts matched from cases with missing comparisons or no incoming e-Transfers.
- [ ] Does the count improve predictions beyond the current transfer’s mismatch flag and the total number of incoming e-Transfers in the past 48 hours?

#### `TestTransactionSequenceCount24H`

- [ ] How does the positive rate vary across transactions with zero, one, or multiple completed pairs in the past 24 hours?
- [ ] Does the order of the incoming and outgoing transactions matter?
- [ ] Compare pairs of e-Transfers with pairs that include an EFT or bill payment. Does including all transaction types help?
- [ ] Check whether the results change when including $10 transactions, varying the 60-minute gap, or changing the 24-hour lookback.

#### `MinutesSinceLastTestTransactionSequence`

- [ ] Among customers who completed at least one pair, how many completed more than one over their full observed history? How many completed multiple pairs within a rolling 24-hour window?
- [ ] For transactions with exactly one pair in the past 24 hours, is the positive rate higher when that pair was completed more recently?
- [ ] Does elapsed time add predictive value beyond `TestTransactionSequenceCount24H`? Examine transactions with no prior pair separately from those whose last pair was more than 24 hours ago.

#### `HasPriorIncomingETransferInSameSession`

- [ ] Compare the positive rate for outgoing payments with feature values of `1` and `0`. Exclude nulls from this comparison.
- [ ] Among payments made a similar number of minutes after a manually accepted incoming e-Transfer, does the positive rate differ between same-session and separate-session payments?
- [ ] How often was the manually accepted incoming e-Transfer later confirmed as intercepted in each group?
