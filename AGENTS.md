# Project instructions

## Python code


- Write clean, simple, and scalable Python code that is easy to read, test, and maintain. Use descriptive names and keep each function focused on one task.
- Prioritize simplicity and readability over reusability. Only introduce reusable components when there is a clear need to reuse them within the project.
- Avoid overengineering, unnecessary abstractions, and premature generalization. Do not introduce complexity to accommodate hypothetical future requirements.
- Put reusable logic in Python modules under `src/`. Use notebooks to call that logic, explore data, and interpret results.
- Prefer functions for straightforward transformations and calculations. Use classes when related operations share state or configuration and grouping them makes the code easier to understand.
- Pass data and configuration explicitly so the same code can run across notebooks, tests, and datasets without relying on notebook globals.
- For large datasets, avoid repeated full-table scans and unnecessary copies. Prefer clear, vectorized operations where practical.


### Notebooks

- Include concise Markdown explanations before each logical block of code, describing what we are trying to accomplish and, where relevant, why.
- Keep explanations brief and meaningful. Avoid lengthy descriptions, unnecessary commentary, or restating what is already obvious from the code.
- Structure notebooks so that a reviewer unfamiliar with the implementation can easily follow the analytical process, understand the purpose of each step, and interpret the results without additional context.