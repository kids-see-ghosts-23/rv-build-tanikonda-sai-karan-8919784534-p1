# P1 — Failed delivery triage

A small web application that reads delivery-attempt logs and produces, for each
shipment that has not yet been delivered, the next action operations should
take: **retry tomorrow**, **return to seller**, or **escalate to support** —
along with the reason for that decision.

## How to run

Requirements: Python 3 (standard library only; nothing to install).

```
python3 app.py
```

Then open http://localhost:8000 in a browser.

Run the tests with:

```
python3 -m unittest -v
```

## Decision rules

Attempts are grouped by `shipment_id`, cleaned, and sorted by `attempted_at`.
A shipment with any `DELIVERED` attempt is treated as complete and excluded
from the triage table. For all other shipments, the latest attempt decides:

| Latest outcome | Next action |
|---|---|
| `DAMAGED` | Escalate to support |
| `ADDRESS_ISSUE` | Escalate to support (address must be verified first) |
| `REFUSED` | Return to seller |
| `CUSTOMER_UNREACHABLE`, fewer than 3 attempts | Retry tomorrow |
| `CUSTOMER_UNREACHABLE`, 3 or more attempts | Return to seller (retries exhausted) |
| Any other outcome (e.g. `LOST_IN_TRANSIT`) | Escalate to support |

The page shows each shipment's decision, reason, attempt history, and any
data-quality flags (duplicate rows removed, hub changed between attempts,
outcome text normalised, attempts beyond the limit, attempts logged after
delivery). The hub shown and used for filtering is the latest attempt's hub.

On the supplied data (60 rows, 36 shipments): 25 shipments require an action
(6 retry, 3 return, 16 escalate) and 11 are already delivered.

## Project structure

| File | Purpose |
|---|---|
| `app.py` | Web server and page rendering (Python standard library only) |
| `triage.py` | Data loading, cleaning, and the decision logic |
| `test_triage.py` | Unit tests, including hand-computed expected decisions for all 36 shipments |
| `p1_delivery_attempts.csv` | Input data, loaded from the repo folder |
| `ASSUMPTIONS.md` | Assumptions declared before any code was written, with the shipment IDs each one affects |
| `SUBMIT.md` | Run instructions and submission notes |

## Assumptions

The problem statement leaves several points open. Each judgement call —
including how delivered-then-retried shipments, exact duplicate rows,
inconsistent outcome text, a missing hub, and an unlisted outcome are handled
— is documented with specific shipment IDs in `ASSUMPTIONS.md`.
