# P1 Failed delivery triage — submission notes

## How to run
One command (from the repo folder, no installs — Python 3 standard library only):

```
python3 app.py
```

Then open **http://localhost:8000** in a browser.
Use the hub dropdown on the page to filter by hub (`?hub=BLR-KORA` etc. also works).
To run the tests: `python3 -m unittest -v`

## My first prompt
Tool: OpenCode (Muse Ember). My first prompt to it was, word for word:

> Sai Krishna Raju G <sai.krishna1@shadowfax.in>
>
> Attachments8:31 AM (13 minutes ago)
>
> to Sai, bcc: me
> Dear all,
>
> Your problem for this morning's AI build round is P1, Failed delivery triage. The statement is attached, with the data file you need.
>
> Read it fully before you start. It is deliberately incomplete, and the assumptions you make are part of what is being assessed.
>
> Submit your public GitHub repo link in this form by 9:30 AM IST today:
> https://docs.google.com/forms/d/e/1FAIpQLSdQKOY4czbW4aBU2HvLOVJPaedxBEkLbLNRNoDSEX0deQvnQQ/viewform
>
> Keep the repo public until your interviews are done.
>
> Thanks & Regards,
> Sai Krishna Raju G
> TA & Campus Relations | Human Resources /home/karan/Downloads/p1_delivery_attempts.csv
> /home/karan/Downloads/P1_Failed_delivery_triage.md
> Rules for the build round …
> Repo name: rv-build-<your-name>-<student-id>-<p1|p2|p3|p4>  make sure every this is corercr and follows the instructions

(The AI then asked me one question — my name + student ID for the repo name —
because the prompt didn't contain it. Everything after that it did by asking
nothing else.)

## Assumptions I made
Full list, with real shipment IDs, is in `ASSUMPTIONS.md` — my first commit,
before any code. The calls that change the output:

- **Sort by `attempted_at`, not file order** (SF1022's DELIVERED row appears
  in the file before its earlier attempts).
- **DELIVERED is terminal.** SF2002 (DELIVERED 2026-12-02, then a
  CUSTOMER_UNREACHABLE row on 12-03) is excluded as delivered and flagged as
  anomalous, not retried.
- **Otherwise the latest attempt decides:** SF1017 (REFUSED, REFUSED, then
  DAMAGED) → escalate; SF1010 (…then REFUSED) → return to seller;
  SF1025 (ADDRESS_ISSUE, then CUSTOMER_UNREACHABLE) → retry.
- **ADDRESS_ISSUE → escalate to support** to verify the address, instead of
  blindly retrying a wrong address (SF1013, SF1014, SF1021, SF1026, SF1029…).
- **At most 3 attempts in total.** SF2001 has 4 CUSTOMER_UNREACHABLE attempts
  (12-01→12-04) → return to seller, flagged over-attempted.
- **Exact duplicates count once:** SF1001's two identical rows → 1 attempt → retry.
- **Normalise outcome text:** SF2004's ` customer unreachable` → CUSTOMER_UNREACHABLE → retry.
- **LOST_IN_TRANSIT (SF2006), not mentioned in the statement → escalate.**
- **Missing hub (SF2005, DAMAGED, hub blank) → still escalate**, shown/filterable
  as "Unknown (missing)".
- **Hub shown/filtered = latest attempt's hub** (SF1004/SF1007 moved PNQ-HADP → BLR-WHFD).
- **Payment/COD never affect the decision** (SF1008 and SF1015 flip PREPAID↔COD
  mid-shipment; COD 0 rows shown as 0).

Result: 36 shipments → 25 need an action (6 retry, 3 return, 16 escalate),
11 already delivered and excluded. `test_triage.py` encodes this hand-computed
table for all 36 IDs.

## One thing the AI got wrong and how I caught it
The AI's first-pass rule applied "the latest attempt decides" uniformly to
every shipment. Applied blindly, that resurrects **SF2002**: DELIVERED on
2026-12-02 18:05, then a CUSTOMER_UNREACHABLE row on 2026-12-03 — so the AI
would have told a rider to retry a parcel the customer already received.
I caught it by listing every shipment whose attempts disagree on outcome
(SF1015, SF1017, SF2002, SF2003…) before writing code, and changed the rule:
DELIVERED is terminal wherever it occurs; "latest decides" applies only to
non-delivered shipments. That's §2 of `ASSUMPTIONS.md`, declared before any
code existed, and there's a test (`test_delivered_then_later_attempt_sf2002_flagged`).

## One bug I hit and how I fixed it
For exhausted retries my code generated the reason *"…and all 3 attempts are
used"* — a hardcoded "3". It read fine for a 3-attempt shipment but was wrong
for **SF2001, which has 4 attempts**, so the page would have shown
"all 3 attempts are used" next to "Attempts: 4".
I caught it by printing the generated reason for SF2001 and SF1004 and
comparing it with the attempt count. Fix: the reason now interpolates the
actual count (`"after 4 attempt(s) (limit 3)"`), committed separately as
"Fix SF2001 exhausted-retries reason text…", plus a regression test asserting
SF2001's reason contains "4 attempt(s)".

## What I would do with more time
- Show delivered shipments in a separate tab/section instead of only counting
  them, so ops can audit why SF2002's post-delivery row exists.
- Add a "history" expandable per shipment with raw rows (including the
  duplicate SF1001 row and raw ` customer unreachable` text) for data-quality
  follow-up with the hub that logged them.
- Surface the payment/COD inconsistencies (SF1008, SF1015 flipping
  PREPAID↔COD) as a data-quality queue — I deliberately kept them out of the
  decision, but they deserve an owner.
- Make the retry limit and outcome→action mapping config at the top of
  `triage.py` editable without code changes, and add a CSV upload so ops can
  re-run tomorrow's file instead of replacing the file on disk.
