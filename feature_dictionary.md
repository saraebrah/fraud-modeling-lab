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
