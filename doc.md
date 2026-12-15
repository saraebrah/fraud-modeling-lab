# Pomo’s fraud detection problem
Pomo has observed cases where proceeds from fraud or scams at other financial institutions arrive at Pomo through incoming e-Transfers. Shortly afterward, the recipient sends money out, most often by e-Transfer and sometimes by EFT or bill payment. Confirmation from the sending institution can arrive days later. Pomo wants to recognize this pattern when the customer requests an outgoing payment, while there is still an opportunity to act.

Pomo will score each outgoing e-Transfer, EFT, or bill payment request if the customer recently received an e-Transfer from another financial institution in any of their Pomo accounts. The score answers one question: Given what Pomo knows at the time of this request, how likely is it that at least one of this customer’s recent incoming e-Transfers from another financial institution will later be confirmed as fraud or scam proceeds?

Each eligible request triggers a fresh prediction using the information available at that moment. For example, when a customer makes a second outgoing request, the model can consider whether the first payment went through, how much money has already left across the customer’s accounts, how much time has elapsed, and the amount now being requested. The new score may rise, fall, or stay the same. Each score remains associated with the request that produced it.

Pomo will train the model using transaction and device history together with confirmations linked to specific incoming e-Transfers. Each training row represents one eligible outgoing request, with inputs drawn from information Pomo had when the request was made. Once the reporting window has closed for all qualifying deposits, the row receives a label of 1 if at least one was subsequently confirmed as fraud or scam proceeds within its reporting window. It receives 0 if none received confirmation by the cutoff. Several outgoing requests can therefore share the same label while receiving different scores. Pomo still needs to define the lookback window for recent deposits and the reporting window for finalizing labels.

The first model will produce a risk score for each eligible request. Determining how much of an outgoing payment came from scam proceeds and deciding whether the score warrants a delay or other friction are outside its scope.

## Source 1 — Incoming e-Transfers with confirmed fraud or scam reports

Generate one row per incoming e-Transfer for which Pomo received a fraud or scam confirmation from another financial institution (OFI). Include both completed and incomplete e-Transfers. Completed e-Transfers entered Pomo’s core banking system. Incomplete e-Transfers never entered Pomo and appear only in the Interac portal.

### Table specifications

| Property | Target |
|---|---|
| Table shape | 714 rows × 8 columns |
| Confirmation date range | July 30, 2026 through November 30, 2026, inclusive |
| Unique recipient customers | 260 |
| Confirmed e-Transfers per customer | 1 to 15 |

### Columns

| Column | Description |
|---|---|
| `ConfirmationReceivedAt` | Date and time Pomo received the confirmation from the OFI. The date range above applies to this field. |
| `CustomerID` | Pomo customer ID of the intended recipient. |
| `ReferenceNumber` | Identifier of the incoming e-Transfer covered by the confirmation. |
| `Amount` | Amount of the incoming e-Transfer. |
| `SenderFI` | Financial institution from which the e-Transfer originated. |
| `IsCompleted` | `true` if the e-Transfer entered Pomo, or `false` if it was recorded only in the Interac portal. |
| `FraudTypePrimary` | Primary fraud or scam classification. |
| `FraudTypeSecondary` | Secondary classification. Allowed values depend on `FraudTypePrimary`. |

### Fraud classifications

| `FraudTypePrimary` | Placeholder count | Allowed secondary classifications |
|---|---:|---|
| `SCAM` | 522 | Listed in the table below |
| `CONFIRMED_FRAUD` | 192 | `ATO` only |

For rows with `FraudTypePrimary` set to `SCAM`, use the following secondary classifications and placeholder counts. Preserve the space in `ROMANCE SCAM`.

| `FraudTypeSecondary` | Placeholder count |
|---|---:|
| `OTHER` | 98 |
| `APP_FRAUD` | 12 |
| `BUYER_SELLER_SCAM` | 201 |
| `INTERCEPTED_PAYMENT` | 123 |
| `INVESTMENT_LOAN_SCAM` | 14 |
| `JOB_SCAM` | 20 |
| `ROMANCE SCAM` | 17 |
| `THREAT_EMERGENCY_SCAM` | 14 |
| `FRAUD_BUS` | 23 |

### Confirmed e-Transfers per customer

Count confirmed e-Transfers by `CustomerID` across the customer’s Pomo accounts.

| Confirmed e-Transfers per customer | Placeholder number of customers |
|---|---:|
| 1 | 110 |
| 2 | 49 |
| 3 | 29 |
| 4 | 25 |
| 5 | 16 |
| 6 | 10 |
| 7 | 11 |
| 8–15 | 10 |

## Source 2 — Customer dimension

Generate 3,000 rows, one per Pomo customer, with 3,000 unique `CustomerID` values. The same `CustomerID` applies across all of the customer’s Pomo accounts.

| Column | Description |
|---|---|
| `CustomerID` | Pomo customer identifier shared with Sources 1 and 3. |
| `CustomerDOB` | Customer’s date of birth. |
| `CustomerCity` | Customer’s city of residence. |
| `CustomerProvince` | Customer’s province of residence. |
| `CustomerPhone` | Customer’s phone number. |
| `CustomerEmail` | Customer’s email address. |
| `EmailAgeDays` | Number of days since the email account was created. |
| `PhoneType` | `mobile`, `fixed VoIP`, or `non-fixed VoIP`. VoIP stands for voice over Internet Protocol. |

## Source 3 — Transaction fact table

Generate 35,000 rows, one per transaction. Include incoming and outgoing activity across customers’ Pomo accounts. Vary transaction counts widely across customers. Some customers in Source 2 should have no transactions, while others should have many.

### Session, customer, and transaction details

| Column | Description |
|---|---|
| `SessionID` | Identifier linking the transaction to device data in Source 4. |
| `CustomerID` | Identifier linking the transaction to the customer in Source 2. |
| `TransactionID` | Identifier of the transaction. |
| `TransactionTimestamp` | Date and time Pomo recorded the transaction, from July 30, 2026 through November 30, 2026, inclusive. |
| `TransactionType` | Allowed values are `ACH` for EFT, `RTP` for e-Transfer, and `rpps` for bill payment. |
| `CustomerInitiated` | `true` if the Pomo customer initiated the transaction, otherwise `false`. |
| `ActionType` | `debit` for an outgoing payment or `credit` for an incoming payment. |
| `IsAutoDepositEnabled` | For incoming e-Transfers (`RTP`, `credit`), use `true` if auto-deposit was enabled for the recipient at the time of the transfer and `false` if manual acceptance was required. Use `NULL` for all other transactions. |
| `PomoAccountNumber` | Pomo account debited or credited. |
| `TransactionAmount` | Amount of the transaction. |
| `PomoAccountBalance` | Available balance in Pomo account at this time. |

### Allowed transaction combinations

| Payment | `TransactionType` | Direction | `ActionType` | `CustomerInitiated` | `IsAutoDepositEnabled` |
|---|---|---|---|---|---|
| EFT | `ACH` | Incoming | `credit` | `true` or `false` | `NULL` |
| EFT | `ACH` | Outgoing | `debit` | `true` or `false` | `NULL` |
| e-Transfer | `RTP` | Incoming | `credit` | `false` | `true` or `false` |
| e-Transfer | `RTP` | Outgoing | `debit` | `true` | `NULL` |
| Bill payment | `rpps` | Outgoing | `debit` | `true` | `NULL` |

### Counterparty and intended recipient details

For incoming e-Transfers, the counterparty is the sender. The intended recipient fields describe the person the sender addressed the transfer to.

| Column | Description |
|---|---|
| `CounterpartyID` | Identifier determined by the payment type and direction, as shown below. |
| `CounterpartyName` | Name of the other party. For EFTs, use the counterparty account holder’s name, which should match the Pomo customer’s name. For bill payments, use the provider’s name such as Capital One Mastercard. |
| `CounterpartyEmail` | Sender’s email for incoming e-Transfers. For outgoing e-Transfers, populate this field when the customer sends money by email. |
| `CounterpartyPhone` | Recipient’s phone number when the customer sends an outgoing e-Transfer by phone. |
| `CounterpartyAccountNumber` | For EFTs, the counterparty’s account number. For bill payments, the customer’s billing account number with the provider. Use it with `CounterpartyID` to group payments by billing account. |
| `CounterpartyRoutingNumber` | Counterparty’s routing number for incoming and outgoing EFTs. |
| `CounterpartyBank` | Name of the counterparty’s bank for incoming and outgoing EFTs. |
| `IntendedRecipientEmail` | Email address used to direct an incoming e-Transfer to the recipient, when sent by email. |
| `IntendedRecipientPhone` | Phone number used to direct an incoming e-Transfer to the recipient, when sent by phone. |
| `IntendedRecipientContactName` | Contact name the sender used for the intended recipient of an incoming e-Transfer. |

### Counterparty ID rules

| Payment and direction | Value of `CounterpartyID` |
|---|---|
| Incoming e-Transfer | Sender’s email address (`CounterpartyEmail`). |
| Outgoing e-Transfer sent by email | Recipient’s email address (`CounterpartyEmail`). |
| Outgoing e-Transfer sent by phone | Recipient’s phone number (`CounterpartyPhone`). |
| Incoming or outgoing EFT | Assign one unique ID to each distinct pair of `CounterpartyAccountNumber` and `CounterpartyRoutingNumber`. Reuse it in both directions. |
| Outgoing bill payment | Assign one unique ID per provider name (`CounterpartyName`). Reuse it across all customers and billing accounts that pay that provider. |

## Source 4 — Device fact table

Use `SessionID` to link device and network information to transactions in Source 3.

### Session and device details

| Column | Description |
|---|---|
| `SessionID` | Session identifier shared with Source 3. |
| `DeviceID` | Identifier of the device used during the session. |
| `DeviceOS` | Device operating system. |
| `DeviceLanguage` | Language configured on the device. |
| `BatteryLevel` | Battery percentage or reported battery level. Use `-1` when unavailable. |
| `IsCharging` | `true` if the device is charging, otherwise `false`. |
| `IsEmulator` | `true` if the session uses an emulator, otherwise `false`. |
| `IsIncognito` | `true` if the session uses incognito mode, otherwise `false`. |
| `IsRootedOrJailbroken` | `true` if the device is rooted or jailbroken, otherwise `false`. |

### Session risk indicators

| Column | Allowed values |
|---|---|
| `BotLevel` | `low`, `medium`, `high`, `very high` |
| `RemoteDesktopLevel` | `low`, `medium`, `high`, `very high` |
| `ProxyLevel` | `low`, `medium`, `high`, `very high` |
| `ProxyType` | `tor`, `web`, `socks`, `socks http` |
| `VPNLevel` | `low`, `medium`, `high` |

### IP addresses and locations

| Attribute | Session IP column | True IP column |
|---|---|---|
| IP address | `IP` | `TrueIP` |
| Country | `IPCountry` | `TrueIPCountry` |
| Province | `IPProvince` | `TrueIPProvince` |
| City | `IPCity` | `TrueIPCity` |
| Time zone offset | `IPTimeZoneOffset` | `TrueIPTimeZoneOffset` |

| Additional column | Description |
|---|---|
| `IPISP` | Internet service provider associated with the session IP address. |
| `IPType` | Classification of the session IP address. Examples include `invalid IP` and `unknown data center`. |

## Additional notes for data generation

- **Customer links.** Use the same `CustomerID` for each customer across Sources 1, 2, and 3. Each customer may have one or more Pomo accounts, each with its own `PomoAccountNumber`.
- **Session links.** When a transaction involves the Pomo app, use `SessionID` to link the transaction in Source 3 to its device record in Source 4.
- **Transfer links.** For each completed e-Transfer in Source 1, match its `ReferenceNumber` to the corresponding incoming e-Transfer’s `TransactionID` in Source 3. Incomplete e-Transfers appear only in the Interac portal and have no matching core banking transaction.
- **Devices per customer.** A customer may use one or more distinct devices (`DeviceID`) across sessions.
- **True IP availability.** Some sessions may have no `TrueIP`. In those sessions, leave `TrueIP`, `TrueIPCity`, `TrueIPCountry`, `TrueIPProvince`, and `TrueIPTimeZoneOffset` empty.

### Device data availability

Keep each transaction in Source 3. Generate a linked device record in Source 4 according to whether the customer used the Pomo app.

| Transaction | `CustomerInitiated` | `IsAutoDepositEnabled` | Device data in Source 4 |
|---|---|---|---|
| Incoming e-Transfer (`RTP`, `credit`) with manual acceptance | `false` | `false` | Link the device record from the session in which the recipient logged in to accept the transfer. |
| Incoming e-Transfer (`RTP`, `credit`) with auto-deposit | `false` | `true` | No linked device record. The deposit happens automatically without the recipient opening the app. |
| Incoming or outgoing EFT (`ACH`, `credit` or `debit`) initiated by another party | `false` | `NULL` | No linked device record. The customer did not use the app to initiate the EFT. |

### Distribution guidelines for Sources 2–4

Use the counts specified in Source 1. For Sources 2–4, use the following approximate distributions.

- **Source 2 — Location.** Exclude Quebec and all cities in Quebec. Match each Canadian city to its province. Give Ontario the largest share of customers, followed by Alberta , Saskatchewan, and British Columbia. Include other served provinces in smaller proportions.
- **Source 2 — Age.** Generate a broad age range, with most customers under 45.
- **Source 3 — Transaction mix.** Make incoming and outgoing e-Transfers the two most frequent categories, followed by substantially fewer incoming and outgoing EFTs. Keep non-customer-initiated EFTs rare and outgoing bill payments the least frequent of all.
- **Source 3 — Test transactions.** For some customers, start a payment sequence with one or two small incoming e-Transfers, then have the customer send the funds out shortly afterward. Examples include receiving $1 and sending $1, receiving $1 and $4 and sending $5, or receiving $10 and sending $10.
- **Source 3 — Balances.** In some scam-related cases, simulate rapid outflows that bring the account balance to zero after a payment or by day-end. Allow other balance patterns as well.
- **Source 4 — Device signals.** Use similar patterns for scam-related and other sessions. Keep bot, remote desktop, proxy, and VPN risk levels generally low, with modest variation across sessions. Make emulator and incognito use uncommon. Let battery level and charging status vary naturally.

