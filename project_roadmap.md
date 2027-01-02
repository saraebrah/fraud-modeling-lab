# Pomo project roadmap

## Project overview

This project uses synthetic banking data to explore whether Pomo can identify incoming e-Transfers linked to scams or fraud before another financial institution confirms them. The [methodology](methodology.md) explains what the models predict and why.

## Project stages

- [x] Define the business problem.
- [x] Generate the synthetic datasets.
- [x] Identify candidate features and questions for exploratory data analysis (EDA).
- [x] Finalize the target definitions and eligibility rules.
- [x] Prepare the data and create the target columns.
- [x] Define chronological training, validation and test periods.
- [ ] Conduct EDA on the training data.
- [ ] Implement candidate features.
- [ ] Evaluate and refine the engineered features.
- [ ] Select modeling approaches to compare.
- [ ] Train and compare models using the validation data.
- [ ] Evaluate the selected models on the test data and document the results.

## Current focus

**Next up — training data EDA.** The [walk-forward validation notebook](notebooks/03_walk_forward_validation.ipynb) defines the shared periods for both models and explains the seven-day wait.

1. Start with the first round’s training transactions and the labels available at that fit.
2. Use the [feature dictionary](feature_dictionary.md) to guide exploration. Keep validation and test outcomes out of feature selection.

## Documentation index

| Document | What to look up |
|---|---|
| [Methodology](methodology.md) | Prediction objectives, scoring rules, target assignment and the reasoning behind modeling decisions |
| [Feature dictionary](feature_dictionary.md) | Candidate features, source fields, business rationale and EDA questions |
| [Data exploration notebook](notebooks/01_explore_data.ipynb) | Source previews, data quality checks, confirmation delays and scoring opportunities after failed attempts |
| [Data preparation notebook](notebooks/02_prepare_data.ipynb) | Worked example, eligibility flags, historical targets, validation and target distributions |
| [Walk-forward validation notebook](notebooks/03_walk_forward_validation.ipynb) | Delayed confirmations, comparison of waiting periods and the training, validation and test dates |
