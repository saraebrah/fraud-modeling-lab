# Project instructions

## Python code

- Write reusable, scalable Python code that is easy to read, test, and maintain. Use descriptive names and keep each function focused on one task.
- Put reusable logic in Python modules under `src/`. Use notebooks to call that logic, explore data, and interpret results.
- Prefer functions for straightforward transformations and calculations. Use classes when related operations share state or configuration and grouping them makes the code easier to understand.
- Pass data and configuration explicitly so the same code can run across notebooks, tests, and datasets without relying on notebook globals.
- For large datasets, avoid repeated full-table scans and unnecessary copies. Prefer clear, vectorized operations where practical.
