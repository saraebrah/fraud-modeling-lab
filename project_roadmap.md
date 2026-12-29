# Pomo project roadmap

## Project overview

This project uses synthetic banking data to explore whether Pomo can identify incoming e-Transfers linked to scams or fraud before another financial institution confirms them. The [methodology](methodology.md) explains what the models predict and why.

## Project stages

- [x] Define the business problem.
- [x] Generate the synthetic datasets.
- [x] Identify candidate features and questions for exploratory data analysis (EDA).
- [x] Finalize the target definitions and eligibility rules.
- [ ] Prepare the data and create the target columns.
- [ ] Define chronological training, validation and test periods.
- [ ] Conduct EDA on the training data.
- [ ] Implement candidate features.
- [ ] Evaluate and refine the engineered features.
- [ ] Select modeling approaches to compare.
- [ ] Train and compare models using the validation data.
- [ ] Evaluate the selected models on the test data and document the results.

## Current focus

**Next up — eligibility flags and target labels.** The [data exploration notebook](notebooks/01_explore_data.ipynb#data-quality-checks) checks all four source tables. The customer and device joins preserved all 35,000 transactions.

1. Implement the [dataset creation steps](methodology.md#training-dataset-creation) for eligibility and labels. Keep reusable Python functions in `src/` and use a notebook to inspect the results.
2. Verify that the dataset retains one row per transaction in Transaction Fact. Check all four eligibility combinations against the [worked examples](methodology.md#how-to-read-a-historical-row).

## Documentation index

| Document | What to look up |
|---|---|
| [Methodology](methodology.md) | Prediction objectives, scoring rules, target assignment and the reasoning behind modeling decisions |
| [Feature dictionary](feature_dictionary.md) | Candidate features, source fields, business rationale and EDA questions |
| [Data exploration notebook](notebooks/01_explore_data.ipynb) | Source previews, data quality checks, confirmation delays and scoring opportunities after failed attempts |
