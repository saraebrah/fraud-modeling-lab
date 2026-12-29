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

## Historical fraud and scam confirmations

Keep one row per transaction in **Transaction Fact**, even when one or both models skip it. Calculate features using only confirmations Pomo had received by that transaction’s scoring time.

| Feature name | Source | Definition | Business rationale |
|---|---|---|---|
| `ConfirmedFraudOrScamCount30D` | **Fraud Confirmations** — `CustomerID`, `ReferenceNumber`, `ConfirmationReceivedAt`, `TransactionTimestamp` | Count completed and failed incoming e-Transfers for which Pomo received a fraud or scam confirmation in the **past 30 days**. Count each `ReferenceNumber` once. Use `0` if none qualify. | The total includes incoming e-Transfers linked to fraud or scams even when the funds never reached Pomo. |
| `ConfirmedFailedIncomingETransferCount30D` | **Fraud Confirmations** — `CustomerID`, `ReferenceNumber`, `IsCompleted`, `ConfirmationReceivedAt`, `TransactionTimestamp` | Count distinct `ReferenceNumber` values for failed incoming e-Transfers (`IsCompleted = false`) that Pomo received a fraud or scam confirmation for in the **past 30 days**. Use `0` if none qualify. | Failed attempts never appear in Transaction Fact. Earlier confirmations can reveal repeated attempts to send fraud or scam proceeds to the same customer. |
| `ConfirmedCompletedIncomingETransferCount30D` | **Fraud Confirmations** — `CustomerID`, `ReferenceNumber`, `IsCompleted`, `ConfirmationReceivedAt`, `TransactionTimestamp` | Count distinct `ReferenceNumber` values for completed incoming e-Transfers (`IsCompleted = true`) for which Pomo received a fraud or scam confirmation in the **past 30 days**. Use `0` if none qualify. | Customers who previously received confirmed fraud or scam proceeds may receive them again. This count captures cases where the funds reached Pomo. |
| `DaysSinceLastFraudOrScamConfirmationReceived` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`. **Fraud Confirmations** — `CustomerID`, `ConfirmationReceivedAt` | Count full 24-hour periods from the latest fraud or scam confirmation Pomo received for the customer to scoring time. Use all available history for both completed and failed incoming e-Transfers. Use `0` if less than 24 hours have passed and null if Pomo has received no confirmation. | Pomo may receive confirmations weeks apart for two customers with identical 30-day counts. This feature also distinguishes older confirmations from no known history. |
| `DistinctConfirmedSenderFICount30D` | **Fraud Confirmations** — `CustomerID`, `SenderFI`, `ConfirmationReceivedAt`, `TransactionTimestamp` | Count distinct sending financial institutions (`SenderFI`) across completed and failed incoming e-Transfers for which Pomo received a fraud or scam confirmation in the **past 30 days**. Count each institution once per customer. Use `0` if no confirmations qualify. | **Optional candidate.** Incoming e-Transfers linked to fraud or scams at several sending institutions may indicate a broader pattern of activity. |
| `ConfirmedCompletedIncomingETransferAmountSum30D` | **Fraud Confirmations** — `CustomerID`, `ReferenceNumber`, `IsCompleted`, `Amount`, `ConfirmationReceivedAt`, `TransactionTimestamp` | Sum `Amount` for completed incoming e-Transfers (`IsCompleted = true`) for which Pomo received a fraud or scam confirmation in the **past 30 days**. Include each `ReferenceNumber` once. Use `0` if none qualify. | **Optional candidate.** A larger total indicates greater past financial exposure. It may have little bearing on whether a recent incoming e-Transfer, completed or failed, will later be linked to fraud or a scam. |
| `DistinctConfirmedIncomingETransferDays30D` | **Fraud Confirmations** — `CustomerID`, `ConfirmationReceivedAt`, `TransactionTimestamp` | Use `ConfirmationReceivedAt` to select fraud or scam confirmations Pomo received for the customer in the **past 30 days**. Count distinct calendar dates from `TransactionTimestamp` for the underlying completed and failed incoming e-Transfers. Count each day once. Use `0` if none qualify. | The same number of confirmed incoming e-Transfers may occur on a single day or across several days. |
| `MaxConfirmedIncomingETransferCountWithin24H` | **Fraud Confirmations** — `CustomerID`, `ReferenceNumber`, `TransactionTimestamp`, `ConfirmationReceivedAt` | Across all of the customer’s accounts, consider every completed or failed incoming e-Transfer for which Pomo received a fraud or scam confirmation by scoring time. Use `TransactionTimestamp` to find the largest number of distinct `ReferenceNumber` values in any **rolling 24-hour window** across all available history. Use `0` if none qualify. | **Optional candidate.** Several confirmed transfers may occur close together across midnight. The rolling maximum captures these clusters even when the transfers fall on different calendar days. |
| `OutgoingAmountToSelectedServicesAfterConfirmedIncomingETransfer30D` | **Transaction Fact** — `CustomerID`, `TransactionID`, `TransactionTimestamp`, `TransactionType`, `ActionType`, `CounterpartyName`, `TransactionAmount`. **Fraud Confirmations** — `CustomerID`, `TransactionTimestamp`, `IsCompleted`, `ConfirmationReceivedAt` | Sum the customer’s outgoing e-Transfers to Shakepay, Gigadat, or DC Bank in the **past 30 days** that followed a completed incoming e-Transfer by **at most 48 hours**. Pomo must have received a fraud or scam confirmation for that incoming transfer by scoring time. Use `0` if no payments qualify. | This measures how much the customer sent to these providers soon after receiving confirmed fraud or scam proceeds. Timing alone cannot establish which funds paid for each transfer. |
| `DaysSinceLastConfirmedFraudOrScamIncomingETransferOccurred` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`. **Fraud Confirmations** — `CustomerID`, `TransactionTimestamp`, `ConfirmationReceivedAt` | Consider all completed and failed incoming e-Transfers for which Pomo had received a fraud or scam confirmation by scoring time. Use the latest `TransactionTimestamp` among those transfers in **Fraud Confirmations**. Count full 24-hour periods from that timestamp to scoring time. Use null if no confirmation was available. | Confirmations can arrive late or out of order. The latest report may concern an older incoming e-Transfer. |
| `MinutesBetweenLastTwoConfirmedFraudOrScamIncomingETransfers` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`. **Fraud Confirmations** — `CustomerID`, `ReferenceNumber`, `TransactionTimestamp`, `ConfirmationReceivedAt` | Across all the customer’s accounts, consider all completed and failed incoming e-Transfers for which Pomo received a fraud or scam confirmation by scoring time. Count each `ReferenceNumber` once. Calculate the elapsed minutes between the two latest `TransactionTimestamp` values in **Fraud Confirmations**. Leave the value null if fewer than two transfers qualify. | Two customers may have the same number of confirmations and the same most recent transfer date. The gap shows whether their transfers occurred close together or days apart. |
| `MedianMinutesBetweenConfirmedFraudOrScamIncomingETransfers` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`. **Fraud Confirmations** — `CustomerID`, `ReferenceNumber`, `TransactionTimestamp`, `ConfirmationReceivedAt` | Across all the customer’s accounts, use all completed and failed incoming e-Transfers for which Pomo received a fraud or scam confirmation by scoring time. Count each `ReferenceNumber` once. Sort by `TransactionTimestamp` in **Fraud Confirmations** and take the median of the gaps in minutes between consecutive transfers. Leave the value null if fewer than **three transfers (provisional)** qualify. | **Optional candidate.** The median captures the customer’s typical interval when the latest gap is unusually long or short. |
| `DaysFromOnboardingToFirstConfirmedFraudOrScamIncomingETransfer` | **Customer Dim** — `CustomerID`, `OnboardingDate`. **Transaction Fact** — `CustomerID`, `TransactionTimestamp`. **Fraud Confirmations** — `CustomerID`, `TransactionTimestamp`, `ConfirmationReceivedAt` | Across all the customer’s accounts, consider completed and failed incoming e-Transfers for which Pomo received a fraud or scam confirmation by scoring time. Count calendar days from `OnboardingDate` to the date of the earliest qualifying `TransactionTimestamp` in **Fraud Confirmations**. Use `0` for the onboarding date and null if no transfer qualifies. | Customers with the same tenure today may have first received an incoming e-Transfer linked to fraud or a scam at very different points in their relationship with Pomo. |
| `TransactionCountBeforeFirstConfirmedFraudOrScamIncomingETransfer` | **Transaction Fact** — `CustomerID`, `TransactionID`, `TransactionTimestamp`. **Fraud Confirmations** — `CustomerID`, `TransactionTimestamp`, `ConfirmationReceivedAt` | Among completed and failed incoming e-Transfers for which Pomo received a fraud or scam confirmation by scoring time, find the earliest `TransactionTimestamp` in **Fraud Confirmations**. Count distinct completed transactions of all types and directions across the customer’s accounts strictly before that time. Use `0` if no transactions preceded the transfer and null if no confirmation was available. | Two customers may have been with Pomo for the same number of days before their first confirmed fraud or scam case. This count distinguishes an inactive customer from one who had already used Pomo regularly. |
| `HasPriorConfirmedFraudOrScamFromSameSender` | **Transaction Fact** — `CustomerID`, `CounterpartyID`, `TransactionID`, `TransactionTimestamp`, `TransactionType`, `ActionType`. **Fraud Confirmations** — `CustomerID`, `ReferenceNumber`, `IsCompleted`, `ConfirmationReceivedAt` | For an incoming e-Transfer (`RTP`, `credit`), use `1` if Pomo had received a fraud or scam confirmation by scoring time for any earlier completed incoming e-Transfer with the same `CustomerID` and `CounterpartyID`. Search all prior history across the customer’s accounts. Match the earlier `TransactionID` to `ReferenceNumber`. Use `0` if no match exists and null for other transactions. | **Optional candidate for real data.** A scam victim may send several payments to the same recipient. A previous confirmation involving that sender and recipient may help identify repeat payments. |
| `OtherCustomersWithConfirmedTransfersFromSameSenderCount` | **Transaction Fact** — `CustomerID`, `CounterpartyID`, `TransactionID`, `TransactionTimestamp`, `TransactionType`, `ActionType`. **Fraud Confirmations** — `CustomerID`, `ReferenceNumber`, `IsCompleted`, `ConfirmationReceivedAt` | For an incoming e-Transfer (`RTP`, `credit`), count distinct **other** Pomo customers who previously received a completed incoming e-Transfer from the same `CounterpartyID` that Pomo knew was linked to fraud or a scam by scoring time. Match each earlier `TransactionID` to `ReferenceNumber` for that recipient. Use all prior history and count each customer once across all accounts. Use `0` if none qualify and null for other transactions. | **Optional candidate for real data.** Previous cases involving the same sender and other recipients may help identify risk even when the current customer has little transaction history. |
| `HasPreviouslyPaidRecipientWithin48HOfConfirmedIncomingETransfer` | **Transaction Fact** — `CustomerID`, `CounterpartyID`, `TransactionTimestamp`, `TransactionType`, `ActionType`. **Fraud Confirmations** — `CustomerID`, `TransactionTimestamp`, `IsCompleted`, `ConfirmationReceivedAt` | For an outgoing e-Transfer (`RTP`, `debit`), search all prior payments by the same customer across all accounts. Use `1` if an earlier outgoing e-Transfer to the same `CounterpartyID` occurred within **48 hours after** the customer received a completed incoming e-Transfer that Pomo had confirmed as fraud or scam by the current scoring time. Use `0` if no earlier payment qualifies and null for other transactions. | A customer may repeatedly use the same recipient to move funds out after receiving fraud or scam proceeds. Timing alone cannot establish where the money came from or whether the recipient was involved. |
| `HistoricalConfirmedIncomingETransferRate` | **Transaction Fact** — `CustomerID`, `TransactionID`, `TransactionTimestamp`, `TransactionType`, `ActionType`. **Fraud Confirmations** — `CustomerID`, `ReferenceNumber`, `IsCompleted`, `ConfirmationReceivedAt` | Across all of the customer’s accounts, count completed incoming e-Transfers (`RTP`, `credit`) that occurred **more than 48 hours before scoring**. Of those, count how many Pomo knew were linked to fraud or a scam by scoring time. Divide the confirmed count by the total. Match `TransactionID` to `ReferenceNumber` and count each transfer once. Exclude failed attempts from both counts. Use `0` if none were confirmed and null if there were no qualifying transfers. | The same number of confirmations can represent a small or large share of a customer’s incoming activity. A high share may help identify customers who primarily use Pomo to move fraud or scam proceeds. |
| `HistoricalConfirmedIncomingETransferAmountShare` | **Transaction Fact** — `CustomerID`, `TransactionID`, `TransactionTimestamp`, `TransactionType`, `ActionType`, `TransactionAmount`. **Fraud Confirmations** — `CustomerID`, `ReferenceNumber`, `IsCompleted`, `ConfirmationReceivedAt` | Use the same completed incoming e-Transfers as `HistoricalConfirmedIncomingETransferRate` across all of the customer’s accounts, **more than 48 hours before scoring**. Sum `TransactionAmount` for transfers Pomo knew were linked to fraud or a scam by scoring time. Divide by the total amount of all qualifying transfers. Count each transfer once. Use `0` if none were confirmed and null if the denominator is zero. | A few confirmed transfers may account for most of the money a customer receives through e-Transfers. The share of dollars captures this pattern even when the share of transfers is low. |
| `DistinctConfirmedIncomingETransferSenderCount30D` | **Fraud Confirmations** — `CustomerID`, `ReferenceNumber`, `IsCompleted`, `ConfirmationReceivedAt`, `TransactionTimestamp`. **Transaction Fact** — `CustomerID`, `TransactionID`, `CounterpartyID` | Select completed incoming e-Transfers for which Pomo received a fraud or scam confirmation in the **30 days up to scoring time**. Match each `ReferenceNumber` to the same customer’s `TransactionID`. Count each distinct `CounterpartyID` once across all the customer’s accounts. Use `0` if none qualify. | **Optional candidate for real data.** Customers with the same number of confirmed incoming transfers may have received repeated payments from one sender or payments from several senders. |
| `HistoricalRapidOutflowAfterConfirmedIncomingRate` | **Transaction Fact** — `CustomerID`, `TransactionID`, `TransactionTimestamp`, `TransactionType`, `ActionType`. **Fraud Confirmations** — `CustomerID`, `ReferenceNumber`, `IsCompleted`, `ConfirmationReceivedAt` | Of all completed incoming e-Transfers that occurred **more than 48 hours before scoring** and that Pomo knew were linked to fraud or a scam by scoring time, calculate the share followed by a qualifying outgoing payment within **60 minutes**. | **Optional candidate.** Customers with similar confirmation histories may differ in how consistently they send money out soon after receiving fraud or scam proceeds. |
| `IncomingETransfersFromPreviouslyConfirmedSendersCount48H` | **Transaction Fact** — `CustomerID`, `TransactionID`, `TransactionTimestamp`. **Transaction Fact** and **Fraud Confirmations** — `HasPriorConfirmedFraudOrScamFromSameSender` and `OtherCustomersWithConfirmedTransfersFromSameSenderCount` | At each transaction, count completed incoming e-Transfers across the customer’s accounts in the **past 48 hours**, including the current transfer if it qualifies. Count a transfer if, at receipt, Pomo already knew of an earlier confirmed fraud or scam involving the same sender and either this customer or another Pomo customer. Count each `TransactionID` once even if both conditions apply. Use `0` if none qualify. | **Optional candidate for real data.** This count preserves the sender’s prior history when scoring subsequent payments, including outgoing transactions where the sender features are null. |

### Optional feature separation by fraud classification

The table combines fraud and scam confirmations. To test whether the distinction helps either model, calculate each of the following features twice, filtering `FraudTypePrimary` to `CONFIRMED_FRAUD` for one version and `SCAM` for the other. Keep the same scoring cutoff, lookback, and rules for zero and null values.

- `ConfirmedFraudOrScamCount30D`
- `ConfirmedCompletedIncomingETransferCount30D`
- `ConfirmedFailedIncomingETransferCount30D`
- `DaysSinceLastFraudOrScamConfirmationReceived`
- `DaysSinceLastConfirmedFraudOrScamIncomingETransferOccurred`
- `MinutesBetweenLastTwoConfirmedFraudOrScamIncomingETransfers`
- `MedianMinutesBetweenConfirmedFraudOrScamIncomingETransfers`
- `DaysFromOnboardingToFirstConfirmedFraudOrScamIncomingETransfer`
- `TransactionCountBeforeFirstConfirmedFraudOrScamIncomingETransfer`

**Which timestamp determines whether a confirmation counts?**

- Use `ConfirmationReceivedAt` for the rolling 30-day count. A confirmation becomes available when Pomo receives it and drops out of the count 30 days later.
- Use `TransactionTimestamp` in **Fraud Confirmations** to determine whether a completed or failed incoming e-Transfer falls within the 48-hour target window. For confirmations received by scoring time, [check eligibility separately for each model](methodology.md#step-1--set-the-eligibility-flags-at-scoring-time). A known scam excludes the row from training and scoring for the scam model only. A known fraud does the same for the fraud model. If both are known, skip both models.

For example, if Pomo has confirmed only a scam for an incoming e-Transfer in the past 48 hours, the fraud model still runs. That scam confirmation counts toward `ConfirmedFraudOrScamCount30D` because Pomo received it within the past 30 days.

For `MinutesBetweenLastTwoConfirmedFraudOrScamIncomingETransfers`, suppose the two latest qualifying incoming e-Transfers occurred at 9 a.m. and 11 a.m. on the same day. One completed and one failed. Once Pomo has both confirmations, the gap is `120` minutes, even if the reports arrived days apart.

**How to calculate `OutgoingAmountToSelectedServicesAfterConfirmedIncomingETransfer30D`**

1. Apply the 30-day window to the **outgoing payment time**. Find the customer’s outgoing e-Transfers (`RTP`, `debit`) to the three providers across all Pomo accounts.
2. For each payment, look back 48 hours from that payment for a completed incoming e-Transfer to the same customer. The incoming transfer must precede the payment and can fall just outside the 30-day window.
3. Include the payment if Pomo received confirmation for at least one such incoming transfer by the time of the transaction being scored. The confirmation can arrive after the payment. Add each outgoing `TransactionID` only once, even if several incoming transfers qualify.

**How to calculate `HistoricalRapidOutflowAfterConfirmedIncomingRate`**

1. For the denominator, count each confirmed incoming e-Transfer defined above once across all the customer’s accounts. Match `TransactionID` to `ReferenceNumber` for the same customer.
2. For the numerator, apply the pairing rule from `RapidOutflowCount7D` across the full history. Count a transfer if the first outgoing e-Transfer, EFT, or bill payment follows within 60 minutes and before the next completed incoming e-Transfer. If another incoming e-Transfer arrives first, or no payment follows within 60 minutes, keep the original transfer in the denominator only.
3. Divide the numerator by the denominator. Use `0` if none of the confirmed transfers had a qualifying payment and null if the customer had no qualifying confirmed transfers.

### EDA considerations

#### `ConfirmedFraudOrScamCount30D` and optional splits

- [ ] Compare confirmation counts over the past 7, 14, 30, and 60 days and across all available history. Use `ConfirmationReceivedAt` and include only confirmations known at scoring time.
- [ ] For each model (`IsFraud` and `IsScam`), compare the best single window with multiple windows together, such as 7 and 30 days. Does a recent concentration of confirmations improve validation results?
- [ ] For each model (`IsFraud` and `IsScam`), compare the combined features with their fraud-only and scam-only versions. Does the split improve validation results? Recheck on real data because the simulation assigns classifications and completion status at random.
- [ ] Within each classification, compare the count with a simple indicator of any confirmation. For customers with the same count, does it matter how many transfers completed?
- [ ] Does knowing when the last confirmed incoming e-Transfer occurred or when Pomo received the last confirmation improve predictions beyond the count for that classification?
- [ ] Check for redundancy. The total count equals both completed plus failed and fraud plus scam. Avoid including a total and both of its parts together in logistic regression. For either recency feature, the combined value is the smaller available day count. It is null only if both values are null.

#### `ConfirmedFailedIncomingETransferCount30D`

- [ ] How does the positive rate vary across transactions with zero, one, or multiple prior confirmations of failed attempts? How many distinct customers contribute to each group?
- [ ] Does the count add predictive value beyond a binary indicator of any prior confirmation of a failed attempt?
- [ ] Compare the 30-day window with 60 days and all available prior history.

#### `ConfirmedCompletedIncomingETransferCount30D`

- [ ] Compare positive rates across four groups based on prior confirmations of completed transfers only, failed attempts only, both, or neither.
- [ ] Which count is more predictive on its own? Does keeping the two counts separate improve predictions compared with using their sum?
- [ ] Compare the 30-day window with 60 days and all available prior history. Use the same window for both counts in each comparison.

#### `DaysSinceLastFraudOrScamConfirmationReceived`

- [ ] Does the positive rate decrease as more time passes since the last confirmation? Compare customers with no prior confirmation separately.
- [ ] Does recency improve predictions beyond the two 30-day counts, especially when both counts are zero?
- [ ] Does measuring recency separately for completed and failed incoming e-Transfers improve predictions over the combined feature?

#### `DistinctConfirmedSenderFICount30D`

**Synthetic data limitation.** The simulation assigns sending institutions at random. Use real data to assess whether the number of distinct institutions helps predict risk.

- [ ] Among customers with the same number of confirmations in the past 30 days, does the positive rate vary with the number of distinct sending institutions?
- [ ] Does this feature improve predictions beyond `ConfirmedCompletedIncomingETransferCount30D` and `ConfirmedFailedIncomingETransferCount30D`?
- [ ] Does counting institutions separately for completed and failed incoming e-Transfers improve predictions over the combined count?

#### `ConfirmedCompletedIncomingETransferAmountSum30D`

- [ ] Among customers with the same number of confirmed completed transfers in the past 30 days, does the positive rate rise as the total amount increases?
- [ ] Does adding the total amount improve predictions beyond confirmation counts and time since the last confirmation?

#### `DistinctConfirmedIncomingETransferDays30D`

**Synthetic data limitation.** Most incoming e-Transfers linked to fraud or scams in the simulation occur on different days, so the distinct day count often equals the transfer count.

- [ ] Among customers with the same number of confirmed incoming e-Transfers, compare positive rates when the transfers occurred on one day versus several days. How many customers are in each group?
- [ ] Does the number of distinct days improve predictions beyond the existing counts of completed and failed incoming e-Transfers linked to fraud or scams?

#### `MaxConfirmedIncomingETransferCountWithin24H`

- [ ] For customers with similar tenure and total confirmed transfer counts, how do the positive rates for `IsFraud` and `IsScam` vary with the maximum?
- [ ] Does the maximum improve predictions beyond `DistinctConfirmedIncomingETransferDays30D` and the latest and median gaps? Repeat the comparison using the same 30 days of confirmations for both the maximum and the calendar-day count to isolate the effect of rolling windows.
- [ ] Compare rolling windows of 12, 24, and 48 hours.
- [ ] **Optional.** For each confirmed incoming e-Transfer known at scoring time, count qualifying transfers in the 24 hours ending at its occurrence, including the transfer itself. Does the median of these counts improve either model beyond the maximum?

#### `OutgoingAmountToSelectedServicesAfterConfirmedIncomingETransfer30D`

- [ ] Among customers with similar confirmed incoming amounts, does the positive rate vary with how much they sent to these providers within 48 hours?
- [ ] Does this amount improve predictions beyond the existing 24-hour provider payment count and amount share, together with the 30-day confirmed incoming amount?

#### `DaysSinceLastConfirmedFraudOrScamIncomingETransferOccurred`

- [ ] For each model, compare time since the incoming e-Transfer occurred with time since Pomo received the confirmation. Does keeping both features improve predictions?

#### `MinutesBetweenLastTwoConfirmedFraudOrScamIncomingETransfers`

- [ ] Among customers with similar confirmation counts and equally recent confirmed incoming e-Transfers, do shorter gaps correspond to higher positive rates for `IsFraud` or `IsScam`?
- [ ] For customers with at least three qualifying transfers, compare the latest gap with the average and shortest gaps between consecutive transfers.

#### `MedianMinutesBetweenConfirmedFraudOrScamIncomingETransfers`

With a three-transfer minimum, 913 eligible transactions across 80 customers have a value in the simulation. The remaining 97.4% have too little history.

- [ ] Compare minimums of three and four qualifying transfers. How many transactions and distinct customers remain covered at each threshold?
- [ ] For each model, compare the latest gap alone, the median gap alone, and both together. Does the median improve predictions enough to justify keeping it?

#### `DaysFromOnboardingToFirstConfirmedFraudOrScamIncomingETransfer`

- [ ] Among customers with similar tenure, how do the positive rates for `IsFraud` and `IsScam` vary with the time from onboarding to the first confirmed incoming e-Transfer? Examine customers with no prior confirmation separately.
- [ ] Does this interval improve either model beyond `CustomerTenureDays` and time since the latest confirmation?
- [ ] Check cases where confirmations arrive out of order. A later report about an earlier transfer can shorten the interval for subsequent scores. Earlier scores must retain the value known at the time.

#### `TransactionCountBeforeFirstConfirmedFraudOrScamIncomingETransfer`

- [ ] Do transactions involving customers with little or no preceding activity have higher positive rates for `IsFraud` or `IsScam`? Examine customers without a prior confirmation separately.
- [ ] Does the relationship hold among customers with similar tenure and a similar interval between onboarding and their first confirmed incoming e-Transfer?
- [ ] Does the transaction count improve either model beyond `DaysFromOnboardingToFirstConfirmedFraudOrScamIncomingETransfer`?

#### `HasPriorConfirmedFraudOrScamFromSameSender`

**Exclude from training on the current synthetic data.** Only one eligible incoming e-Transfer has a value of `1`. The simulation assigns sender identities differently depending on whether a transfer was reported, so it cannot reliably show how often these relationships recur.

- [ ] In real data, how often does the same sender pay the same customer again after Pomo receives a confirmation?
- [ ] Compare the positive rates for `IsScam` and `IsFraud` between incoming e-Transfers with and without a prior confirmed case involving the same sender.
- [ ] For each model, does the sender match improve predictions beyond the customer’s overall confirmation history?

#### `OtherCustomersWithConfirmedTransfersFromSameSenderCount`

**Exclude from training on the current synthetic data.** Each of the 6,934 simulated sender identifiers appears with only one Pomo customer, so the count is always zero for incoming e-Transfers.

- [ ] In real data, how often does an incoming e-Transfer have a sender linked to a confirmed case involving another Pomo customer?
- [ ] How do the positive rates for `IsFraud` and `IsScam` vary with the number of other customers involved?
- [ ] Does this count improve predictions for newly onboarded customers or customers with no prior confirmed case involving the same sender?

#### `HasPreviouslyPaidRecipientWithin48HOfConfirmedIncomingETransfer`

- [ ] Among outgoing e-Transfers to previously used recipients, compare the positive rates for `IsScam` and `IsFraud` when the flag is `1` versus `0`.
- [ ] Does the relationship persist when customers have paid the recipient a similar number of times?
- [ ] For each model, does the flag improve predictions beyond the customer’s overall confirmation history?

#### `HistoricalConfirmedIncomingETransferRate`

- [ ] As the historical rate rises, how do the positive rates for `IsFraud` and `IsScam` change? Does this feature improve either model beyond the existing confirmation counts?
- [ ] Compare customers with few historical transfers against those with longer histories. Would a minimum transfer count help distinguish one confirmation out of one from a consistently high rate?
- [ ] Delayed confirmations can temporarily lower the rate. How often do transfers in the denominator receive a confirmation after scoring? Use those later reports only for this check.

#### `HistoricalConfirmedIncomingETransferAmountShare`

- [ ] How do the positive rates for `IsFraud` and `IsScam` change as the share of confirmed dollars rises?
- [ ] Does this share improve either model beyond `HistoricalConfirmedIncomingETransferRate`?
- [ ] How often does a single large confirmed transfer account for most of the confirmed amount? Check how much the share changes when that transfer is removed from both totals.
- [ ] Does the relationship hold for customers with few historical transfers? Would a minimum transfer count help?

#### `DistinctConfirmedIncomingETransferSenderCount30D`

`DistinctIncomingETransferSenderCount24H` counts all senders whose incoming e-Transfers were completed in the past 24 hours. This feature counts only senders linked to confirmations Pomo received in the past 30 days, even if the transfers occurred earlier.

**Exclude from training on the current synthetic data.** Of 577 eligible transactions with at least two confirmed completed transfers in the window, only three had a repeated sender. The sender count therefore adds little variation beyond `ConfirmedCompletedIncomingETransferCount30D`.

- [ ] In real data, compare customers with the same number of confirmed completed transfers. How do the positive rates for `IsScam` and `IsFraud` vary with the number of distinct senders?
- [ ] Does the sender count improve either model beyond the confirmed completed transfer count?

#### `HistoricalRapidOutflowAfterConfirmedIncomingRate`

About 94% of eligible transactions in the simulation have no prior confirmed completed incoming e-Transfer. Keep these null values separate from a rate of zero.

- [ ] For each of `IsScam` and `IsFraud`, does this rate improve predictions beyond `RapidOutflowRate7D` and the historical confirmation counts?
- [ ] Compare rates based on one confirmed transfer with those based on several. Would requiring a minimum number of confirmed transfers improve predictions enough to justify the loss of coverage?

#### `IncomingETransfersFromPreviouslyConfirmedSendersCount48H`

**Exclude from training on the current synthetic data.** The simulation rarely reuses a confirmed sender for the same customer and never shares incoming sender identifiers across customers.

- [ ] On real data, does the count improve predictions for subsequent outgoing payments? Evaluate `IsFraud` and `IsScam` separately.
- [ ] For each model, does the count improve predictions over a binary indicator of at least one qualifying transfer?

## Device Fact features

### Device sharing and historical fraud associations

Join **Device Fact** to **Transaction Fact** on `SessionID`, keeping every transaction. Use `DeviceID` to link sessions across all available history. For each transaction, consider only device use strictly before its `TransactionTimestamp` and confirmations Pomo received by scoring time (`ConfirmationReceivedAt`).

For all three features, use null if the current transaction has no device information. Use `0` if the device is known but has no qualifying history.

| Feature name | Source | Definition | Business rationale |
|---|---|---|---|
| `OtherCustomersUsingDeviceCount` | **Device Fact** — `SessionID`, `DeviceID`. **Transaction Fact** — `SessionID`, `CustomerID`, `TransactionTimestamp` | Count distinct other Pomo customers who previously used the current device. Exclude the current customer and count each other customer once across all accounts and sessions. | People coordinating the movement of fraud proceeds may operate several customer profiles from one device. Legitimate household members may also share a device. |
| `OtherCustomersWithPriorFraudOrScamConfirmationsUsingDeviceCount` | **Device Fact** and **Transaction Fact** — customers identified for `OtherCustomersUsingDeviceCount`. **Fraud Confirmations** — `CustomerID`, `ConfirmationReceivedAt` | Count each of those other customers once if Pomo had received at least one fraud or scam confirmation for a completed or failed incoming e-Transfer by scoring time. The transfer may have occurred on another device. | A shared device may link a customer with no known fraud history to other customers whose incoming e-Transfers were linked to fraud or scams. |
| `HasPriorConfirmedIncomingETransferOnDevice` | **Device Fact** — `SessionID`, `DeviceID`. **Transaction Fact** — `SessionID`, `CustomerID`, `TransactionID`, `TransactionTimestamp`, `TransactionType`, `ActionType`, `IsAutoDepositEnabled`. **Fraud Confirmations** — `CustomerID`, `ReferenceNumber`, `IsCompleted`, `ConfirmationReceivedAt` | Use `1` if any customer, including the current customer, previously used this device to manually accept an incoming e-Transfer (`RTP`, `credit`, `IsAutoDepositEnabled = false`) that Pomo had confirmed as fraud or scam by scoring time. Match the earlier `TransactionID` to `ReferenceNumber` for the same customer. | The same device may be used repeatedly to accept fraudulent incoming e-Transfers. This flag identifies a direct link between the device and a confirmed transfer. |

### Device history and consistency

Use `SessionID` to link transactions to devices. Calculate both features across all accounts for the same customer. Device history starts with the first transaction Pomo can link to a device, so Pomo may have missed earlier app use.

| Feature name | Source | Definition | Business rationale |
|---|---|---|---|
| `DistinctCustomerDeviceCount30D` | **Transaction Fact** — `CustomerID`, `SessionID`, `TransactionTimestamp`. **Device Fact** — `SessionID`, `DeviceID` | Count distinct devices observed for the customer in the **past 30 days** up to scoring time. Include the current device when available. If the current transaction has no device, still count devices observed earlier in the window. Use `0` if none were observed. | Several people may use different devices to operate one customer profile. Legitimate customers may also use several devices, so compare customers with similar activity levels. |
| `DaysSinceCustomerFirstUsedDevice` | **Transaction Fact** — `CustomerID`, `SessionID`, `TransactionTimestamp`. **Device Fact** — `SessionID`, `DeviceID` | Count calendar days from the first observed transaction for the current `CustomerID` and `DeviceID` together to the current transaction. Use all history available at scoring time. Use `0` on the first observed day and null when the current device is unknown. | A customer with established transaction history may start using a different device to receive or send funds. Compare device history with customer tenure to distinguish this from a newly onboarded customer. |

### Device associations with historical fraud and scam activity

For the current `DeviceID`, use all prior activity across customers and accounts. Match completed incoming e-Transfers (`RTP`, `credit`) to **Fraud Confirmations** using `CustomerID` and `TransactionID` = `ReferenceNumber`. Use only device activity before scoring and confirmations received by scoring time. Link each transaction to **Device Fact** through its own `SessionID`.

| Feature name | Source | Definition | Business rationale |
|---|---|---|---|
| `ConfirmedIncomingETransfersAcceptedOnDeviceCount` | **Device Fact**, **Transaction Fact**, **Fraud Confirmations** — same fields as `HasPriorConfirmedIncomingETransferOnDevice` | Count distinct incoming e-Transfers confirmed as fraud or scam that any customer manually accepted on this device (`IsAutoDepositEnabled = false`). | The count distinguishes one confirmed transfer from repeated use of the device to accept such transfers. |
| `ConfirmedIncomingETransfersFollowedByOutgoingPaymentOnDeviceCount` | **Device Fact**, **Transaction Fact**, **Fraud Confirmations** — shared fields above plus `TransactionTimestamp`, `ActionType`, `CustomerInitiated`, `IsCompleted`, `ConfirmationReceivedAt` | Count distinct incoming e-Transfers confirmed as fraud or scam for which the recipient used this device to initiate at least one outgoing e-Transfer, EFT, or bill payment **within 48 hours after receipt**. Include manual and automatic deposits. The payment can precede the confirmation. | The outgoing payment can link a device to activity following an auto-deposit or a transfer accepted on another device. Timing alone cannot establish which funds the customer sent. |

For each count, include a given incoming `ReferenceNumber` only once per device, even if the customer split the money across several payments. Use `0` for a known device with no qualifying history and null if the current device is unavailable. Both counts can optionally be split by `FraudTypePrimary` (`CONFIRMED_FRAUD` or `SCAM`).

**Geographic checks to revisit with real data.** We set aside three ideas for now. `IsIPProvinceMatch` checks whether the IP province matches the customer’s registered province, `IsIPOutsideCanada` checks whether the IP address is outside Canada, and `IsIPCountryDifferentFromTrueIPCountry` compares the countries reported for `IP` and `TrueIP`. The simulated data shows no geographic mismatches or foreign IP addresses, so we can’t assess whether these checks help identify incoming e-Transfers linked to fraud or scams.

**IP sharing to revisit with real data.** `OtherCustomersUsingIPCount24H` counts distinct other customers who used the current IP address in the 24 hours before scoring. `OtherCustomersWithPriorFraudOrScamConfirmationsUsingIPCount24H` counts how many of those customers had at least one fraud or scam confirmation for a completed or failed incoming e-Transfer by scoring time. The 24-hour window applies only to IP use. A shared IP can connect customers using different devices, though unrelated customers can also share a network. Each simulated session has a unique IP address, so both counts would always be zero when an IP is available.

**Device and network risk signals to revisit during EDA.** Keep the original Device Fact fields and defer new features such as `ElevatedVPNOrProxySessionRatio30D`. The simulation assigned these signals randomly. With real data, first check whether fraud or scam confirmation rates for incoming e-Transfers vary by `VPNLevel`, `ProxyLevel`, or `ProxyType`. Give lower priority to remote desktop use, bot activity, emulators, rooted or jailbroken devices, and incognito mode.

**Device data availability.** Keep `TrueIP` and `BatteryLevel` and defer `IsTrueIPAvailable` and `IsBatteryLevelAvailable`. When a transaction has no matching Device Fact record, leave both fields null. When a record exists, a missing `TrueIP` or a `BatteryLevel` of `-1` means that reading was unavailable. During EDA, compare positive rates for sessions with and without each reading. Revisit the flags only if availability adds information beyond existing features.

### EDA considerations

#### Device sharing counts

**Exclude both sharing counts from training on the current synthetic data.** Each of the 2,618 simulated devices belongs to a single customer, so both counts are always zero when device information is available.

- [ ] In real data, how do the positive rates for `IsFraud` and `IsScam` vary with the number of other customers using the device? Where possible, examine legitimate household sharing separately.
- [ ] For devices shared by the same number of customers, does knowing how many of those customers have confirmed cases improve either model?

#### `HasPriorConfirmedIncomingETransferOnDevice`

**Evaluate on both synthetic and real data.** In the simulation, any earlier confirmed transfer on the device belongs to the same customer.

- [ ] Among customers with a prior confirmed manually accepted incoming e-Transfer, compare positive rates when the current device was used to accept one of those transfers versus when a different device was used.
- [ ] Does the flag improve either model beyond the customer’s confirmation history? Analyze transactions without device information separately.

#### `DistinctCustomerDeviceCount30D`

- [ ] Among customers with similar tenure and numbers of app sessions, do positive rates differ between those using one device and those using several? Examine customers with no observed devices separately.

#### `DaysSinceCustomerFirstUsedDevice`

- [ ] Compare the first observed day on a device with later days. Does the relationship with confirmed fraud or scams persist after accounting for customer tenure?
- [ ] Recheck both device history features on real data. The simulation randomly assigns devices to sessions from each customer’s device pool.

#### Linking devices to Fraud Confirmations

- [ ] **Manual acceptance.** Match `ReferenceNumber` to `TransactionID` for the same customer, then join to Device Fact on `SessionID`. Among manually accepted incoming e-Transfers, compare confirmation rates by device count and device history.
- [ ] **Subsequent payments.** For completed incoming e-Transfers, including auto-deposits, identify devices used for outgoing payments in the following 48 hours. Compare devices with and without this history when scoring later transactions. Check whether this adds information beyond `HasPriorConfirmedIncomingETransferOnDevice`.
- [ ] Keep these links separate. Auto-deposits and failed incoming e-Transfers have no acceptance device. A later payment cannot establish which funds were sent. When using this history for prediction, include only earlier payments and confirmations received by scoring time.

#### Comparing the two device counts

- [ ] Compare positive rates for devices linked to zero, one, or multiple confirmed transfers. Does the manual acceptance count improve predictions over `HasPriorConfirmedIncomingETransferOnDevice`? The flag is `1` whenever the count is positive.
- [ ] Compare the acceptance count, the subsequent payment count, and both together. Do they improve predictions beyond the customer’s confirmation history, particularly for auto-deposits?
- [ ] Compare all available device history with shorter lookbacks while keeping the 48-hour interval between receipt and payment fixed.

## Cross-source features

### Customer onboarding and transaction behavior

Join **Customer Dim** to **Transaction Fact** on `CustomerID`. At each scoring time, use all transactions observed so far across the customer’s accounts, including the current transaction. Leave each feature null until its event occurs. Once it occurs, keep the same value for later transactions. An event on the onboarding date counts as day 0.

| Feature name | Source | Definition | Business rationale |
|---|---|---|---|
| `DaysFromOnboardingToFirstIncomingETransfer` | **Customer Dim** — `OnboardingDate`. **Transaction Fact** — `TransactionTimestamp`, `TransactionType`, `ActionType` | Count calendar days from onboarding to the first completed incoming e-Transfer (`RTP`, `credit`). | Customers who open an account to receive fraud or scam proceeds may start receiving e-Transfers soon after joining Pomo. |
| `DaysFromOnboardingToFirstRapidOutflow` | **Customer Dim** — `OnboardingDate`. **Transaction Fact** — `TransactionTimestamp`, `TransactionType`, `ActionType` | Count calendar days from onboarding to the date of the first outgoing payment that qualifies as a rapid outflow. Use the pairing rule from `RapidOutflowCount7D` (within **60 minutes** of the latest completed incoming e-Transfer) across the full history since onboarding. | Two customers may both receive money soon after joining Pomo. How soon they start sending it out rapidly may help identify customers using Pomo to move fraud or scam proceeds. |

### Shared contact information and prior fraud or scam confirmations

Use the contact details registered for each customer at scoring time. Exclude the current customer. Count each other `CustomerID` once per feature if Pomo had received at least one fraud or scam confirmation for that customer by scoring time (`ConfirmationReceivedAt`). Include both completed and failed incoming e-Transfers across all available history.

| Feature name | Source | Definition | Business rationale |
|---|---|---|---|
| `OtherCustomersWithConfirmedFraudOrScamUsingSamePhoneCount` | **Customer Dim** — `CustomerID`, `CustomerPhone`. **Fraud Confirmations** — `CustomerID`, `ConfirmationReceivedAt` | Count distinct qualifying customers who share the current customer’s phone number. | A person managing multiple customer profiles may reuse a phone number across profiles linked to fraud or scam proceeds. |
| `OtherCustomersWithConfirmedFraudOrScamUsingSameEmailCount` | **Customer Dim** — `CustomerID`, `CustomerEmail`. **Fraud Confirmations** — `CustomerID`, `ConfirmationReceivedAt` | Count distinct qualifying customers who share the current customer’s email address. | A shared email address may link profiles that use different phone numbers, even when the current customer has no prior confirmations. |

Ignore missing contact details when matching. For each feature, use null if the current customer’s corresponding contact detail is missing and `0` if it is available but no other customer qualifies.

### Rapid outflows by device

Use the pairing rule from `RapidOutflowCount7D` across each customer’s accounts. The first outgoing payment after the latest completed incoming e-Transfer qualifies if it occurs within **60 minutes**. Link each qualifying payment to its device using the outgoing payment’s `SessionID`. The incoming e-Transfer can be an auto-deposit or accepted on a different device. Neither count requires a fraud or scam confirmation.

Use payments made on the current device **less than 168 hours before scoring**. Both device counts exclude the current transaction, while `RapidOutflowCount7D` includes it if it qualifies. Use null when the current device is unknown and `0` when the device is known but has no qualifying history for that count.

| Feature name | Source | Definition | Business rationale |
|---|---|---|---|
| `RapidOutflowCountOnDevice7D` | **Transaction Fact** — `CustomerID`, `TransactionTimestamp`, `TransactionType`, `ActionType`, `SessionID`. **Device Fact** — `SessionID`, `DeviceID` | Count the current customer’s prior rapid outflows on this device in the past seven days. | A customer with several devices may consistently use one of them to send money out soon after receiving it. |
| `OtherCustomersWithRapidOutflowsOnDeviceCount7D` | **Transaction Fact** and **Device Fact** — same fields as above | Count distinct other customers who used this device for at least one rapid outflow in the past seven days. Exclude the current customer. | Rapid outflows across several customer profiles on one device may reveal coordinated activity before Pomo receives a confirmation. |

### Recent payments to recipients linked to prior confirmed activity

| Feature name | Source | Definition | Business rationale |
|---|---|---|---|
| `OutgoingETransfersToPreviouslyLinkedRecipientsCount48H` | **Transaction Fact** — `CustomerID`, `TransactionID`, `TransactionTimestamp`. **Transaction Fact** and **Fraud Confirmations** — `HasPreviouslyPaidRecipientWithin48HOfConfirmedIncomingETransfer` | At each transaction, count outgoing e-Transfers across the customer’s accounts in the **past 48 hours** for which the recipient flag was `1` at payment time. Include the current payment if it qualifies. Count each payment once, including repeat payments to the same recipient. Use `0` if none qualify. | A customer may return to a recipient they previously paid soon after receiving confirmed fraud or scam proceeds. The count keeps that pattern visible when scoring later transactions, including incoming e-Transfers, EFTs and bill payments. |

Use only confirmations Pomo had received by the time of each outgoing payment. A later confirmation cannot change an earlier payment’s flag.

### EDA considerations

#### Customer onboarding and transaction behavior

- [ ] Among customers with similar `CustomerTenureDays` in the same month, compare positive rates by time to first incoming e-Transfer and time to first rapid outflow. Examine customers who have yet to reach each event separately.
- [ ] Does `DaysFromOnboardingToFirstRapidOutflow` add information beyond `DaysFromOnboardingToFirstIncomingETransfer` and `RapidOutflowCount7D`? Repeat the comparison after excluding rapid outflows that also qualify as test pairs under `TestTransactionSequenceCount24H`.

#### Shared contact information and prior fraud or scam confirmations

**Evaluate both counts on real data only.** All 3,000 simulated customers have unique phone numbers and email addresses, so both counts are always zero.

- [ ] Check whether Pomo allows customers to share phone numbers or email addresses and whether historical contact details are available as of each transaction.
- [ ] For each contact type, compare positive rates among customers who share contact details with the same number of people. Do rates vary with how many of those people have prior confirmations? Consider legitimate sharing within households.

#### Rapid outflows by device

- [ ] For customers using multiple devices, does `RapidOutflowCountOnDevice7D` improve predictions beyond the customer’s total prior rapid outflows? Exclude the current payment from both counts for this comparison. Validate on real data because the simulation assigns devices randomly within each customer’s device pool.
- [ ] Evaluate `OtherCustomersWithRapidOutflowsOnDeviceCount7D` on real data. No simulated device is shared across customers. Among devices shared by the same number of customers, compare positive rates by how many other customers made rapid outflows, especially before any of them had a known confirmation.

#### `OutgoingETransfersToPreviouslyLinkedRecipientsCount48H`

- [ ] On later transactions where the current recipient flag is `0` or null, does the count improve predictions beyond the customer’s confirmation history and outgoing payment volume?
- [ ] Compare positive rates for zero, one and multiple qualifying payments. Does the count add information beyond a simple indicator of at least one qualifying payment?
