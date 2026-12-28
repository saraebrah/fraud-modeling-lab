I think this is a really good time to pause and reflect on the project. We've spent considerable time understanding the business problem, defining the target, and brainstorming features. Before investing more time in implementation, it's worth considering alternative approaches.

**My honest recommendation is to pursue both approaches, but keep your original approach as the primary one and treat your friend's suggestion as an experimental alternative.**

I think this could actually make your project considerably more interesting from a data science perspective.

Let's unpack it gradually.

## 1. Your original approach

What you've been planning is a traditional supervised machine learning pipeline.

```text
Raw data
    ↓
Data preparation and target creation
    ↓
EDA
    ↓
Feature engineering
    ↓
Model training
    ├── Logistic Regression (baseline)
    ├── XGBoost
    └── Neural Network
    ↓
Evaluation and comparison
    ↓
Fraud and scam probability
```

I still believe this is a sound approach for our problem.

Most of our information is structured, numerical, categorical and time-dependent. Tree-based models have demonstrated strong performance on medium-sized tabular datasets, including in comparisons with neural networks. [NeurIPS research on tabular learning](https://proceedings.neurips.cc/paper_files/paper/2022/hash/0378c7692da36807bdec87ab043cdadc-Abstract-Datasets_and_Benchmarks.html)

However, there's absolutely room for experimentation.

## 2. What your friend is suggesting

Based on your explanation, I think your friend is suggesting something along these lines.

```text
Engineered features
        ↓
Convert features into a textual description
        ↓
Generate embeddings
        ↓
Store embeddings in a vector database
        ↓
Retrieve similar historical cases
        ↓
Provide retrieved cases to an LLM
        ↓
Assess fraud and scam risk
```

This is a legitimate area of research. For example, [TabLLM](https://arxiv.org/abs/2210.10723) explores converting tabular data into natural-language descriptions for classification.

However, I want to clarify something important.

**Embeddings and RAG are two separate concepts.** You can use embeddings without using RAG, and for our project, that possibility is particularly interesting.

Let's walk through an example first.

## 3. What would the text actually look like?

I checked our feature dictionary. We currently have **76 explicitly documented candidate features**, excluding optional variations and original source columns.

| Category | Features |
|---|---:|
| Customer characteristics | 4 |
| Transaction features | 36 |
| Historical fraud and scam confirmations | 22 |
| Device features | 7 |
| Cross-source features | 7 |
| **Total** | **76** |

Imagine that after EDA and feature engineering, we have the following information for a transaction.

| Feature | Value |
|---|---:|
| CustomerAgeYears | 27 |
| CustomerTenureDays | 12 |
| EmailAgeDays | 45 |
| TransactionAmount | $2,900 |
| MinutesSinceLastIncomingETransfer | 8 |
| IncomingETransferCount48H | 4 |
| DistinctIncomingETransferSenderCount24H | 3 |
| DistinctOutgoingETransferRecipientCount24H | 1 |
| OutgoingAmountToCustomerBalanceRatio | 0.97 |
| CustomerBalanceDepletionCount7D | 3 |
| ConfirmedFailedIncomingETransferCount30D | 1 |
| HasPriorIncomingETransferInSameSession | 1 |

We could use a predefined Python template to generate the following description.

> The customer is 27 years old and joined Pomo 12 days ago. Their email address was created 45 days ago.
>
> The customer is requesting an outgoing e-Transfer of $2,900, representing 97% of their total available balance.
>
> The customer received their most recent incoming e-Transfer eight minutes ago and manually accepted an incoming e-Transfer during the current session.
>
> Over the past 48 hours, the customer received four incoming e-Transfers. During the past 24 hours, they received funds from three distinct senders and sent funds to one recipient.
>
> The customer's total balance reached zero three times during the past seven days.
>
> Pomo received one fraud or scam confirmation involving a failed incoming e-Transfer during the past 30 days.

That's approximately 120 words.

We don't even need an LLM to generate this text. A Python function with a consistent template would be sufficient and would give us greater control over accuracy and reproducibility.

### Do we need to include all 76 features?

No.

I would initially experiment with approximately 15–25 carefully selected features, organized into sections covering:

- Customer characteristics
- Current transaction
- Recent incoming activity
- Fund movement
- Counterparty behavior
- Historical fraud and scam activity
- Device associations

We could subsequently investigate whether adding more information improves performance.

Longer text is technically possible. My bigger concern is whether the embedding preserves the information that actually matters.

## 4. One important correction to your proposed approach

You mentioned creating a textual description for every customer.

For our particular problem, **I would create a description for every transaction being scored, rather than one description per customer.**

Remember that we're assessing a customer's circumstances at a specific point in time.

Consider the following example.

| Time | Transaction | Customer's circumstances |
|---|---|---|
| 9:00 | Incoming $3,000 | First incoming e-Transfer |
| 9:05 | Outgoing $1,000 | $2,000 remaining after payment |
| 9:10 | Outgoing $1,500 | $500 remaining after payment |
| 9:15 | Outgoing $500 | Balance would reach zero |

Even though it's the same customer, the information available at each scoring time is different.

Consequently, we would generate four different textual descriptions and four different embeddings.

Based on our current eligibility rules, we would have approximately **34,971 descriptions and embeddings** in our historical modeling dataset.

Using one description per customer containing their entire history would introduce serious data leakage.

## 5. What happens after generating the text?

This is where things become interesting.

An embedding model converts the textual description into a numerical vector.

For illustration:

```text
"The customer is 27 years old and joined Pomo..."
                       ↓
                Embedding model
                       ↓
[0.182, -0.341, 0.729, 0.015, ..., -0.092]
```

The idea is that descriptions with similar meanings should be located relatively close to each other in this numerical space.

Now we have several possible approaches.

### Approach A — Embeddings + supervised machine learning

We generate embeddings for our historical transactions and use them as input features for a classification model.

```text
Text descriptions
       ↓
Embeddings
       ↓
Logistic Regression / Neural Network / XGBoost
       ↓
Predicted probability
```

We still use our actual historical labels for training.

This approach requires neither a vector database nor RAG.

**I would definitely experiment with this.** It gives us a relatively straightforward way to compare structured features against embeddings.

### Approach B — Embeddings + similarity search

Imagine we receive a new transaction.

We generate its textual description and embedding, then retrieve the 20 most similar historical transactions using a vector database such as Qdrant.

Suppose we retrieve the following results.

| Historical outcome | Number of similar transactions |
|---|---:|
| Neither fraud nor scam | 5 |
| Scam only | 10 |
| Fraud only | 3 |
| Both | 2 |
| **Total** | **20** |

We could calculate:

- Scam proportion = 12/20 = **60%**
- Fraud proportion = 5/20 = **25%**

These are the observed proportions among similar cases. We would need to evaluate and calibrate them before interpreting them as reliable probabilities.

This is essentially a form of **nearest-neighbor classification**.

It also doesn't require an LLM or RAG.

### Approach C — Embeddings + RAG

This is probably closest to what your friend has in mind.

After retrieving similar historical cases, we provide them to an LLM alongside the current transaction description.

We might give it a prompt like the following.

> Assess the current transaction using the provided customer characteristics, transaction history and similar historical cases. Identify patterns associated with previously confirmed fraud and scams. Explain the similarities and differences between the current transaction and the retrieved cases.

The LLM could produce a response such as:

> The customer exhibits rapid fund movement, frequent balance depletion and concentration of outgoing payments among a limited number of recipients. Similar historical cases frequently involved confirmed scam proceeds. The customer also has a previous confirmation involving a failed incoming e-Transfer.

This is the retrieval-augmented generation part. The model generates an answer using information retrieved from an external collection of historical cases. [Original RAG research paper](https://papers.neurips.cc/paper/2020/hash/6b493230205f780e1bc26945df7481e5-Abstract.html)

I find this particularly interesting for **fraud investigation and supporting analysts**.

I would be considerably more cautious about using an LLM-generated probability as our primary production risk score.

## 6. My concerns about your friend's approach

I have several, and I think they're particularly relevant to our problem.

### Concern 1 — We might lose numerical information

Consider these two descriptions.

**Customer A**

> The customer received an incoming e-Transfer of $3,000 and sent $2,950 out five minutes later.

**Customer B**

> The customer received an incoming e-Transfer of $3,000 and sent $250 out five days later.

Linguistically, these descriptions are extremely similar.

From our fraud detection perspective, they represent substantially different behavior.

| Feature | Customer A | Customer B |
|---|---:|---:|
| Time elapsed in minutes | 5 | 7,200 |
| Outgoing-to-incoming amount ratio | 98.3% | 8.3% |

XGBoost can directly evaluate these numerical differences.

An embedding model might capture these differences, but we cannot assume that it will preserve their importance to our particular prediction problem. Research has demonstrated limitations in how language embeddings represent numerical values. [Do NLP Models Know Numbers?](https://aclanthology.org/D19-1534/)

**This is my biggest concern with converting our features into text.** So much of our problem depends on amounts, ratios, frequencies, and precise timing.

### Concern 2 — We're converting numbers into text and then back into numbers

Our existing process would be:

```text
Raw transactions → Numerical features → Classification model
```

The proposed alternative would be:

```text
Raw transactions → Numerical features → Text → Numerical embeddings → Classification model
```

We're introducing an additional transformation.

The embedding model might discover useful relationships through its pretrained knowledge. It could also discard useful distinctions we already captured through feature engineering.

We need an experiment to determine which effect dominates.

### Concern 3 — Similarity doesn't necessarily mean similar fraud risk

Two customers might share:

- Similar ages
- Similar customer tenure
- Similar transaction amounts
- Similar transaction frequencies
- Similar devices

One might be legitimately transferring money between accounts. The other might be distributing scam proceeds.

A general-purpose embedding model hasn't necessarily learned which similarities matter for Pomo's fraud detection problem.

A supervised classifier learns those relationships from our historical outcomes.

### Concern 4 — Data leakage becomes more complicated

This is particularly important given all the discussions we've had about delayed fraud confirmations.

Imagine we're evaluating a transaction that occurred on September 1.

Our retrieval system must not retrieve:

- Transactions occurring after September 1.
- Fraud confirmations Pomo hadn't received by September 1 as known historical outcomes.
- Information learned from subsequent transactions.
- The transaction being evaluated itself.

We also need rules for handling historical cases whose negative outcomes weren't sufficiently established by that date.

With RAG, we need to apply our point-in-time methodology to both the features and the retrieved information.

### Concern 5 — Our dataset is synthetic

We generated the data using specific behavioral assumptions.

For example, we intentionally simulated relationships involving rapid fund movement, customer characteristics and historical activity.

A supervised model may learn these relationships particularly well because they are embedded in the simulation logic.

Whichever approach performs best on our synthetic dataset might perform differently on real banking data.

This applies to every approach we're considering.

## 7. There's one more approach I would seriously consider

### Approach D — Hybrid model

This might actually be my favorite experimental approach for our project.

We retain our original numerical features and introduce additional features derived from similarity search.

For example:

| New feature | Definition |
|---|---|
| `SimilarTransactionFraudRate` | Proportion of retrieved historical cases associated with fraud |
| `SimilarTransactionScamRate` | Proportion associated with scams |
| `AverageSimilarityToFraudCases` | Average similarity to retrieved confirmed fraud cases |
| `AverageSimilarityToScamCases` | Average similarity to retrieved confirmed scam cases |

Then we combine them.

```text
                   Raw data
                      │
             Feature engineering
                      │
          ┌───────────┴───────────┐
          │                       │
    Original features       Text descriptions
                                  │
                              Embeddings
                                  │
                           Similarity search
                                  │
                          Additional features
          └───────────┬───────────┘
                      │
                   XGBoost
                      │
             Predicted probabilities
```

This allows the supervised model to determine whether information retrieved from similar historical cases contributes to predicting fraud and scams.

We would have to construct those retrieval-based features carefully during training to prevent leakage.

## 8. How I would restructure our project

If I were leading this project as a data scientist, I would propose the following roadmap.

| Stage | Description | Status |
|---|---|---|
| 1 | Business problem definition | Completed |
| 2 | Synthetic data generation | Completed |
| 3 | Feature brainstorming | Completed |
| 4 | Finalize target structure | Pending |
| 5 | Data preparation and target creation | Pending |
| 6 | EDA | Pending |
| 7 | Feature engineering and selection | Pending |
| 8 | Traditional supervised ML | Pending |
| 9 | Embedding-based classification | Pending |
| 10 | Similarity-based classification | Pending |
| 11 | Hybrid model | Pending |
| 12 | RAG-based investigation and assessment | Optional |
| 13 | Model comparison and evaluation | Pending |

I would compare the approaches using the same chronological training, validation and test periods.

Our experiments could look like this.

| Experiment | Model inputs | Model |
|---|---|---|
| 1 | Structured features | Logistic Regression |
| 2 | Structured features | XGBoost |
| 3 | Structured features | Neural Network |
| 4 | Text embeddings | Logistic Regression |
| 5 | Text embeddings | Neural Network |
| 6 | Structured features | Nearest Neighbors |
| 7 | Text embeddings | Nearest Neighbors |
| 8 | Structured + similarity-based features | XGBoost |
| 9 | Retrieved historical cases | LLM with RAG |

Experiment 6 is particularly important. It would tell us whether converting our features into text actually improves similarity search compared with performing similarity search directly on appropriately scaled numerical features.

We should evaluate predictive performance, probability calibration, inference latency, cost and interpretability.

## 9. My honest opinion

If you asked me to predict which model would perform best on our current dataset, **my money would be on XGBoost using carefully engineered structured features.**

That's my hypothesis. We haven't conducted the experiments yet.

If you asked me which approach would make this project more interesting from a research, learning and professional portfolio perspective, I would absolutely include embeddings and retrieval.

You would have a project that demonstrates knowledge of:

- Traditional machine learning
- Fraud detection
- Feature engineering
- Deep learning
- Embeddings
- Vector databases
- Similarity search
- RAG
- Model evaluation and comparison

And more importantly, you would be investigating a meaningful research question:

> **Can embedding-based representations and retrieval of similar historical transactions improve the detection of incoming fraud and scam proceeds beyond traditional supervised machine learning using structured banking data?**

I think that's a genuinely interesting question to investigate.

And the good news is that **none of the work we've done so far has been wasted.** Almost everything we've established, including our feature dictionary, target definition, confirmation timing, and scoring methodology, remains relevant to all these approaches.

I wouldn't change any of our existing documents or start implementing anything yet. I think we should spend some time discussing these architectures and understanding their differences before committing to the expanded scope.

---

## 10. Follow-up notes — What have we decided?

**Pomo needs two risk scores.** We settled on the prediction targets and the eligibility rules in [methodology.md](methodology.md). We’ll decide how to represent the features and which classifiers to use after EDA and feature engineering.

One clarification to Sections 2 and 5 is that the proposed scoring workflow can end as soon as we have the scores. We don’t need a generative LLM to produce them. We can write the descriptions with a Python template and use an embedding model to turn each description into numbers.

### How do the approaches fit together?

We gave the original approach the name **Approach 0** so we could distinguish it from A. The easiest way to tell them apart is to ask what information reaches the classifier.

| Approach | How it works | Where it fits |
|---|---|---|
| **0 — Structured features** | Give the classifier the original features, such as minutes since the last incoming e-Transfer and the share of the balance being sent out. | Establish the baseline. |
| **A — Text embeddings** | Describe the transaction and the customer’s history at scoring time. Give the classifier the resulting embedding. | Test how well the embedding represents the information in the original features. |
| **B — Similarity search** | Retrieve similar historical transactions and estimate risk from their outcomes. | We can reuse the search step in D without adopting a separate nearest-neighbor classifier. |
| **C — Retrieval-augmented generation (RAG)** | Give retrieved cases to a generative model to produce an assessment. | Outside the current scoring scope. It could be explored separately for analyst support. |
| **D — Structured features plus retrieval (0 + B)** | Add summaries of similar historical cases to the original features. A supervised classifier produces the score. | Test whether the experience of similar customers adds predictive value. |
| **E — Structured features plus embeddings (0 + A)** | Give the classifier both the original features and the embedding dimensions directly. | Test whether the text representation adds value while preserving exact numbers. |

**Is this natural language processing (NLP)?** Turning text into embeddings is already an NLP task. A, B, D and E use NLP when they use text embeddings. C also generates language. A and E require neither similarity search nor a vector database.

## 11. What’s the difference between D and E?

Imagine we select 50 structured features and generate a 384-dimensional embedding for each transaction. These numbers are illustrative.

| Approach | Inputs to the classifier | Number of inputs |
|---|---|---:|
| 0 | 50 structured features | 50 |
| A | 384 embedding dimensions | 384 |
| D | 50 structured features plus the four summaries from Section 7 | 54 |
| E | 50 structured features plus 384 embedding dimensions | 434 |

In **D**, the embedding helps find similar transactions. The classifier sees the resulting summaries, such as the share of similar cases later confirmed as scams. In **E**, the classifier sees the embedding itself. We can calculate it once per transaction and reuse it for both models.

### What happens to the numbers in the text?

The concern in Section 6 applies to **every approach that converts numbers to text and then to embeddings**. Think back to the customer who sent $2,950 after five minutes and the one who sent $250 after five days.

- In **A**, the classifier can learn the difference only if the embedding preserves enough information about the amounts and timing.
- In **B**, similar embeddings may lead us to retrieve very similar cases for both customers. This also affects the retrieval step in **C** and **D**.
- In **D and E**, the classifier still sees the original amounts and time intervals. E also introduces many extra inputs, so we should check whether it overfits, particularly for the less frequent fraud outcome.

A useful first comparison is to give 0 and A the same underlying facts. If the text leaves out half the features, it becomes harder to tell whether a difference in performance came from the embedding or the information we omitted.

## 12. Is nearest-neighbor search another model we have to train?

**No.** A nearest neighbor is a historical observation that is close to the current observation under our chosen measure of similarity. The letter *k* tells us how many neighbors to retrieve.

Suppose a customer joined 11 days ago and received an incoming e-Transfer six minutes ago. Using just those two features, we might find these three nearby cases.

| Historical case | Tenure in days | Minutes since incoming e-Transfer | Known scam label |
|---|---:|---:|---:|
| A | 10 | 5 | 1 |
| B | 12 | 8 | 1 |
| C | 9 | 6 | 0 |

**Search** finds the three cases. **K-nearest neighbors (KNN) classification** uses their labels to predict the outcome. Here, the observed scam rate is 2 out of 3. That small sample alone gives us little reason to trust 67% as a calibrated probability.

For Approach D, we could pass that rate to XGBoost alongside the original features and let XGBoost learn how much weight to give it. We can also compare search using scaled structured features with search using text embeddings. That comparison tells us whether converting the data to text helps us find more useful cases.

### Why is September 1 a leakage risk if we’re already on September 1?

In live scoring, September 5 hasn’t happened yet. The risk arises when we replay September 1 in December using a database that already contains the rest of the year.

| Event | What could Pomo use on September 1? |
|---|---|
| August 28 — A customer receives an incoming e-Transfer. | The transaction details available at the time. |
| September 1 — Pomo scores a new transaction. | Earlier cases only. Exclude the transaction being scored, even if it is already in the search index. |
| September 5 — Pomo learns the August 28 transfer was linked to fraud. | The confirmation was unavailable on September 1. It cannot contribute to a fraud rate used that day. |

The August 28 transfer is outside the September 1 target window, but it could still appear in a search of historical cases. **The 48-hour target window and the history searched for similar cases serve different purposes.**

Before trying D, decide how to establish when historical outcomes are available for retrieval. A case awaiting confirmation cannot automatically count as a negative. For each category, calculate rates using only cases with a usable outcome for that category at scoring time. Keep a missing rate distinct from a rate of zero. Apply the same restrictions when creating retrieval features for training rows.

## 13. Two targets, one shared dataset

We chose **multilabel classification with two independent binary classifiers**, also called *binary relevance*. Different incoming e-Transfers in the same 48-hour window can lead to both a scam and a fraud confirmation. The two probabilities can therefore add up to more than 100%.

At every transaction, look across all accounts belonging to the customer. Include completed and failed incoming e-Transfers from other financial institutions that occurred in the preceding 48 hours, including the current transaction if applicable.

| What Pomo already knows about those transfers | Run scam model? | Run fraud model? |
|---|---|---|
| Neither category confirmed | Yes | Yes |
| Scam only | No | Yes |
| Fraud only | Yes | No |
| Both confirmed | No | No |

**Eligibility comes first.** Suppose Pomo scores an outgoing EFT at 8:15 a.m. after an incoming e-Transfer at 8 a.m. Neither category is known, so both models would run. Two days later, Pomo receives a scam confirmation for the incoming e-Transfer. No fraud confirmation arrives for the window.

| Transaction | EligibleForScamModel | EligibleForFraudModel | IsScam | IsFraud |
|---|---:|---:|---:|---:|
| Outgoing EFT at 8:15 a.m. | 1 | 1 | 1 | 0 |

The EFT is a positive example for the scam model because of the earlier incoming e-Transfer. The label makes no claim about which funds paid for the EFT. A skipped model gets a null target for that row. Version one does not try to find additional cases in a category Pomo has already confirmed for the window.

### How many descriptions would we need?

The 34,971 figure in Section 4 counts transactions eligible for **both** models. With independent eligibility, some transactions need only one score.

| Eligible models in the current simulation | Transactions |
|---|---:|
| Both | 34,971 |
| Scam only | 9 |
| Fraud only | 19 |
| Neither | 1 |
| **Total** | **35,000** |

With a shared template, we would need **34,999 descriptions** to cover every transaction eligible for at least one model. Keep all 35,000 transactions for historical context.

| Model | Eligible rows before splitting | Positive labels |
|---|---:|---:|
| Scam | 34,980 | 962 |
| Fraud | 34,990 | 387 |

We can prepare the features once, use the same chronological splits and filter each split by the relevant eligibility flag. Keep targets and eligibility flags out of the model inputs and the text template. Start with the same candidate features and evaluate each model separately.

## 14. Revised experiment plan

The numbers in Section 8 refer to the original experiment list. Experiments 1–3 were Approach 0, 4–5 were A, 6 used structured nearest neighbors, 7 was B, 8 was D and 9 was C. We later added E and narrowed our choice of classifiers.

**Suggested order for exploration** — 0 → A → E → D. For each approach, we can try logistic regression, XGBoost and a neural network. Compare approaches using the same classifier first, so we can tell what changed when we changed the inputs.

| Approach | What would the comparison tell us? |
|---|---|
| 0 — Structured features | How well can we predict each outcome using the original features alone? |
| A — Text embeddings | How much predictive information survives when we express the same facts as text and embed them? |
| E — Structured features and embeddings | Does adding the embedding improve on 0 enough to justify the extra dimensions? |
| D — Structured features and retrieval summaries | Does adding information about similar historical cases improve on 0? Does the choice of search method matter? |

Trying every combination would mean 12 experiments with two classifiers per experiment, or 24 model fits before tuning. We can reuse the preparation and evaluation code. We can also choose different winning classifiers for fraud and scams.

### What comes before choosing an approach?

1. **Prepare the data and create targets.** Check the source tables and implement the [agreed eligibility and label rules](methodology.md) on one shared dataset.
2. **Define chronological splits.** Reserve later periods for validation and final testing. Check which labels would have been available at each training cutoff.
3. **Explore the training data.** Check integrity across all splits, but use training data to investigate relationships with the targets and propose features.
4. **Build and evaluate candidate features.** Use the [feature dictionary](feature_dictionary.md) as a starting point. Calculate features such as `RapidOutflowRate7D` before judging their usefulness. Revisit thresholds and lookbacks using training data and validate the choices on the validation set.
5. **Compare approaches.** Use the same periods and eligible rows for each comparison within a target. Compare precision and recall, probability calibration, inference time and cost. Reserve the final test period for the selected models.

Some early exploration, including the tenure analysis, used the full simulated period. Record that limitation when interpreting the eventual test results.
