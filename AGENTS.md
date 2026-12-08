# Repository working rules

These rules apply throughout this repository.

## Communication and implementation

- Write documentation in plain, natural English.
- Prefer concrete explanations over generic claims.
- Use descriptive names and readable SQL.
- Comments should explain reasoning, assumptions, or unusual behavior.
- Do not fabricate results, business impact, work experience, development
  history, or commit history.
- Do not add deliberate mistakes to make the work appear human.
- Make routine, reversible decisions independently; ask only when genuinely
  blocked.

## Project organization

- Keep reusable logic in Python modules and SQL files; use notebooks only for
  exploration.
- Keep metric definitions consistent across SQL, Python, and dashboards.
- Preserve source data and document cleaning decisions.
- Keep generated large data, local credentials, and virtual environments out of
  version control. Small, useful portfolio reports and figures may be committed.

## Analytical safeguards

- Keep future information out of prediction features.
- Do not claim that invoice amounts measure cash collected, accounting profit, or
  actual customer lifetime value.
- Do not claim that predicting inactivity proves an outreach campaign would
  improve retention.
- State the population, filters, time grain, and treatment of cancellations and
  missing customer identifiers for every important metric.
- Mark assumptions as provisional until the source data supports them, and update
  the shared metric definitions when an assumption changes.
