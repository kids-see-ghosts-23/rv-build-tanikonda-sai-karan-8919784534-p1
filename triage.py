"""Failed-delivery triage: turn attempt rows into a next action per shipment.

Rules are the ones declared in ASSUMPTIONS.md (written before this code):
- Sort each shipment's attempts by attempted_at, never file order.
- Exact duplicate rows count once.
- Normalise outcome text (strip, upper-case, spaces -> underscores).
- DELIVERED anywhere is terminal: no action, excluded from triage.
- Otherwise the latest attempt decides:
    DAMAGED / ADDRESS_ISSUE / unknown (incl. LOST_IN_TRANSIT) -> escalate
    REFUSED                                                    -> return to seller
    CUSTOMER_UNREACHABLE, attempts < 3                         -> retry tomorrow
    CUSTOMER_UNREACHABLE, attempts >= 3 (retries exhausted)    -> return to seller
"""
import csv
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path

MAX_ATTEMPTS = 3
CSV_PATH = Path(__file__).with_name("p1_delivery_attempts.csv")

RETRY = "Retry tomorrow"
RETURN = "Return to seller"
ESCALATE = "Escalate to support"
DELIVERED = "Delivered — no action"
UNKNOWN_HUB = "Unknown (missing)"


def normalize_outcome(raw):
    return re.sub(r"[\s\-]+", "_", (raw or "").strip().upper())


def _parse_ts(value):
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d %H:%M")
    except (ValueError, AttributeError):
        return datetime.min


def load_attempts(csv_path=CSV_PATH):
    """Return {shipment_id: [attempt, ...] sorted by attempted_at}.

    Exact duplicate rows (every field identical) are dropped and counted
    in each attempt dict's shipment-level flag via `duplicates_removed`.
    """
    with open(csv_path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        fields = reader.fieldnames or []
        raw_rows = list(reader)

    seen = set()
    duplicates = defaultdict(int)
    by_shipment = defaultdict(list)
    for order, row in enumerate(raw_rows):
        key = tuple((row.get(f) or "") for f in fields)
        sid = (row.get("shipment_id") or "").strip()
        if key in seen:
            duplicates[sid] += 1
            continue
        seen.add(key)
        attempt = {
            "shipment_id": sid,
            "attempted_at": (row.get("attempted_at") or "").strip(),
            "outcome_raw": row.get("outcome") or "",
            "outcome": normalize_outcome(row.get("outcome")),
            "hub": (row.get("hub") or "").strip(),
            "payment_mode": (row.get("payment_mode") or "").strip(),
            "cod_amount": (row.get("cod_amount") or "").strip(),
            "_ts": _parse_ts(row.get("attempted_at") or ""),
            "_order": order,
        }
        by_shipment[sid].append(attempt)

    for sid, attempts in by_shipment.items():
        attempts.sort(key=lambda a: (a["_ts"], a["_order"]))
        for a in attempts:
            a["duplicates_removed"] = duplicates.get(sid, 0)
    return dict(by_shipment)


def decide(shipment_id, attempts):
    """Decide the next action for one shipment from its sorted attempts."""
    latest = attempts[-1]
    count = len(attempts)
    outcomes = [a["outcome"] for a in attempts]
    flags = []

    if attempts[0]["duplicates_removed"]:
        flags.append(f"{attempts[0]['duplicates_removed']} exact duplicate row(s) removed")
    if any(a["outcome_raw"] != a["outcome"] for a in attempts):
        flags.append("outcome text needed normalising (case/spacing)")
    hubs = [a["hub"] for a in attempts]
    if len({h for h in hubs if h}) > 1:
        flags.append("hub changed between attempts: " + " → ".join(h or UNKNOWN_HUB for h in hubs))
    if not latest["hub"]:
        flags.append("latest attempt has no hub")
    if count > MAX_ATTEMPTS:
        flags.append(f"{count} attempts exceeds the {MAX_ATTEMPTS}-attempt limit")

    delivered_at = None
    for a in attempts:
        if a["outcome"] == "DELIVERED":
            delivered_at = a
            break
    if delivered_at is not None:
        later = [a for a in attempts if a["_ts"] > delivered_at["_ts"]]
        if later:
            flags.append("attempt(s) logged after DELIVERED — treated as data anomaly")
        if "REFUSED" in outcomes:
            flags.append("REFUSED attempt before DELIVERED")
        return {
            "shipment_id": shipment_id,
            "decision": DELIVERED,
            "reason": f"Delivered on {delivered_at['attempted_at']}; delivered is terminal, no next action.",
            "attempts": count,
            "latest_outcome": latest["outcome"],
            "latest_attempted_at": latest["attempted_at"],
            "hub": latest["hub"] or UNKNOWN_HUB,
            "payment_mode": latest["payment_mode"],
            "cod_amount": latest["cod_amount"],
            "flags": flags,
            "history": attempts,
        }

    outcome = latest["outcome"]
    when = latest["attempted_at"]
    if outcome == "DAMAGED":
        decision, reason = ESCALATE, f"Latest attempt ({when}) was DAMAGED — damaged parcels go to support."
        if "REFUSED" in outcomes[:-1]:
            flags.append("earlier REFUSED attempt(s) before this DAMAGED attempt")
    elif outcome == "REFUSED":
        decision, reason = RETURN, f"Latest attempt ({when}) was REFUSED — refused parcels go back to the seller."
    elif outcome == "ADDRESS_ISSUE":
        decision, reason = ESCALATE, f"Latest attempt ({when}) was ADDRESS_ISSUE — support must verify/correct the address before another attempt."
    elif outcome == "CUSTOMER_UNREACHABLE":
        if count < MAX_ATTEMPTS:
            decision, reason = RETRY, f"Latest attempt ({when}) was CUSTOMER_UNREACHABLE ({count} of {MAX_ATTEMPTS} attempts used) — customer may be reachable tomorrow."
        else:
            decision, reason = RETURN, f"Latest attempt ({when}) was CUSTOMER_UNREACHABLE after {count} attempt(s) (limit {MAX_ATTEMPTS}) — retries exhausted, return to seller."
    else:
        decision, reason = ESCALATE, f"Latest attempt ({when}) outcome '{outcome}' is not retryable/returnable (e.g. lost) — support must trace it."

    return {
        "shipment_id": shipment_id,
        "decision": decision,
        "reason": reason,
        "attempts": count,
        "latest_outcome": outcome,
        "latest_attempted_at": when,
        "hub": latest["hub"] or UNKNOWN_HUB,
        "payment_mode": latest["payment_mode"],
        "cod_amount": latest["cod_amount"] if latest["cod_amount"] != "" else "—",
        "flags": flags,
        "history": attempts,
    }


def triage_all(csv_path=CSV_PATH):
    """Return (decisions, summary) for every shipment in the CSV."""
    grouped = load_attempts(csv_path)
    decisions = [decide(sid, grouped[sid]) for sid in sorted(grouped)]
    summary = {
        "shipments": len(decisions),
        "triage": sum(1 for d in decisions if d["decision"] != DELIVERED),
        "delivered": sum(1 for d in decisions if d["decision"] == DELIVERED),
        RETRY: sum(1 for d in decisions if d["decision"] == RETRY),
        RETURN: sum(1 for d in decisions if d["decision"] == RETURN),
        ESCALATE: sum(1 for d in decisions if d["decision"] == ESCALATE),
        "hubs": sorted({d["hub"] for d in decisions}),
    }
    return decisions, summary


if __name__ == "__main__":
    decisions, summary = triage_all()
    print(summary)
    for d in decisions:
        print(f"{d['shipment_id']:8s} {d['decision']:22s} attempts={d['attempts']} hub={d['hub']}")
