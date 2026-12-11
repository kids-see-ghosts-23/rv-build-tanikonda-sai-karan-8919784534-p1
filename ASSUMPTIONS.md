# P1 — Assumptions declared before any code

Data: `p1_delivery_attempts.csv`, 60 rows, 36 distinct `shipment_id`s
(SF1001–SF1030, SF2001–SF2006), attempts dated 2026-12-01 to 2026-12-04.
I read every row grouped by shipment before writing this file. Each call
below names the real shipment IDs it affects.

## 1. Order: sort by `attempted_at`, never by file order
File order is not chronological (e.g. SF1022's DELIVERED row on line 57
precedes its 2026-12-01 attempt on line 60). I sort each shipment's rows by
`attempted_at` ascending and decide from that history.

## 2. DELIVERED is terminal — even if a later row exists
A delivered parcel needs no next action, so any shipment with a DELIVERED
attempt is excluded from the triage table (counted in the summary only).
- SF2002 is the planted conflict: DELIVERED 2026-12-02 18:05, then
  CUSTOMER_UNREACHABLE 2026-12-03 09:20. I treat DELIVERED as terminal,
  exclude SF2002, and flag its later row as a data anomaly. Sending a rider
  back to a customer who already received the parcel would be wrong.
- Plain cases excluded the same way: SF1002, SF1006, SF1012, SF1015,
  SF1016, SF1019, SF1020, SF1022, SF1023, SF2003.

## 3. Non-delivered conflicts: the latest attempt decides, conflict is flagged
- SF1017: REFUSED (12-01), REFUSED (12-02), then DAMAGED (12-03). Latest is
  DAMAGED → **escalate to support**, with a flag that earlier rows say REFUSED.
  (An earlier refusal did not end the story — the parcel was handled again.)
- SF1015: REFUSED on 12-02 then DELIVERED on 12-03 → delivered/excluded, per §2.
- SF1010: CUSTOMER_UNREACHABLE then REFUSED (latest) → **return to seller**.
- SF1025: ADDRESS_ISSUE (12-01) then CUSTOMER_UNREACHABLE (12-02, latest) →
  decided as unreachable (retry), not as address issue.

## 4. Outcome → action mapping (the statement only fixes two of these)
Statement fixes: DAMAGED → escalate to support; REFUSED → return to seller.
I fill the gaps as follows, based on the latest attempt:
- CUSTOMER_UNREACHABLE → **retry tomorrow**, while attempts remain (§5).
  The customer may simply be out today; a retry is a sensible next step.
- ADDRESS_ISSUE → **escalate to support** (to verify/correct the address),
  from the first occurrence. Re-sending a rider to a known-wrong address
  wastes a retry. Affects e.g. SF1013, SF1014, SF1026, SF1029 (single
  attempt) and SF1021 (ADDRESS_ISSUE twice).
- DAMAGED → **escalate to support** (statement rule).
- REFUSED → **return to seller** (statement rule).
- Any other/unknown outcome → **escalate to support** (safe default: never
  auto-return or auto-retry a parcel whose state we do not understand).

## 5. "Retried at most 3 times" = at most 3 attempts in total
After the 3rd failed attempt there is no retry. If the latest of those is
CUSTOMER_UNREACHABLE, the exhausted shipment is **returned to seller**
(three tries at a customer who is never reachable should end the delivery,
not loop). If the latest is ADDRESS_ISSUE, §4 already escalates it.
- SF2001 has FOUR CUSTOMER_UNREACHABLE attempts (12-01 → 12-04, all
  BLR-KORA/COD/499). Under a 3-attempts-total rule it exhausted retries on
  12-03 and the 4th row already violates policy; under the alternative
  "initial + 3 retries = 4 attempts" reading it exhausts on 12-04. Either
  way its next action today is the same: **return to seller**, flagged as
  over-attempted. I checked: no other shipment sits exactly on 3
  unreachable attempts, so this choice changes no other current decision.
- SF1004 and SF1007 each have 3 attempts ending in ADDRESS_ISSUE →
  escalate (address), and no retry is offered either way.

## 6. Exact duplicate rows count once
SF1001 appears twice with every field identical (lines 34–35: same
timestamp 2026-12-01 13:05, outcome, hub, COD 0). Two identical log lines in
the same minute are one attempt logged twice, not two attempts. I dedupe
exact duplicate rows before counting, so SF1001 has 1 attempt → retry.
No other shipment has an exact duplicate.

## 7. Normalise outcome text before matching
SF2004's only row reads ` customer unreachable` (leading space, lowercase).
I strip, upper-case and replace spaces with underscores before matching →
CUSTOMER_UNREACHABLE → retry (1 attempt). Without this, SF2004 would fall
into my unknown-outcome escalate bucket for a purely typographic reason.

## 8. Unknown outcome in the data: LOST_IN_TRANSIT
SF2006's only row is LOST_IN_TRANSIT (2026-12-02, PNQ-HADP) — an outcome the
statement never mentions. A lost parcel cannot be retried and cannot be
returned, so → **escalate to support** to trace it. This matches §4's
unknown-outcome default.

## 9. Missing hub: SF2005
SF2005 (DAMAGED, 2026-12-02) has an empty `hub`. DAMAGED still escalates;
the parcel is shown under hub "Unknown (missing)" and is included by the
"All hubs" filter and an "Unknown" filter choice. It is not dropped.

## 10. Hub filter uses the LATEST attempt's hub
Several shipments change hub between attempts: SF1004 (PNQ-HADP → BLR-WHFD),
SF1007 (PNQ-HADP → BLR-WHFD), SF1015, SF1017, SF1019, SF1022, SF1025.
The hub shown and filtered on is the latest attempt's hub — that is the hub
that must act next. Earlier hubs stay visible in each shipment's history.

## 11. Payment mode / COD amount do not affect the decision
The statement bases the decision on outcome and attempt count only, so
`payment_mode` and `cod_amount` never change the action. I display the
latest row's values. Inconsistencies I noticed but deliberately did not act
on: SF1008 flips PREPAID/(blank) → COD/1250; SF1015 flips PREPAID → COD/1250
→ COD/299; SF1022 flips COD/299 → COD/499 → PREPAID. COD rows with amount 0
(SF1001, SF1003, SF1005, SF1018, SF1028, SF1004's latest) are shown as 0,
not treated as missing. Every PREPAID row has a blank COD amount, which I
read as structural (nothing to collect), not missing data.

## 12. Scope of the page
The table lists only shipments that are not delivered (§2): 25 of the 36.
Delivered shipments appear only in the headline counts. "Retry tomorrow"
is a label — the data has no scheduling field, so no retry date is invented;
the latest attempt date is shown instead.

## Expected result under these rules (to check the app against)
Retry tomorrow: SF1001, SF1003, SF1008, SF1018, SF1025, SF2004.
Return to seller: SF1005, SF1010, SF2001.
Escalate to support: SF1004, SF1007, SF1009, SF1011, SF1013, SF1014, SF1017,
SF1021, SF1024, SF1026, SF1027, SF1028, SF1029, SF1030, SF2005, SF2006.
Delivered/excluded: SF1002, SF1006, SF1012, SF1015, SF1016, SF1019, SF1020,
SF1022, SF1023, SF2002, SF2003. (11) 25 + 11 = 36 shipments accounted for.
