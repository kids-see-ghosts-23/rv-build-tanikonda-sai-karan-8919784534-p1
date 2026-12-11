"""Expected decisions hand-computed from the CSV (see ASSUMPTIONS.md §5/§12).

Run:  python3 -m unittest -v
"""
import unittest

from triage import ESCALATE, RETRY, RETURN, DELIVERED, triage_all

EXPECTED = {
    # Retry tomorrow (latest CUSTOMER_UNREACHABLE, attempts remain)
    "SF1001": RETRY, "SF1003": RETRY, "SF1008": RETRY,
    "SF1018": RETRY, "SF1025": RETRY, "SF2004": RETRY,
    # Return to seller (REFUSED latest, or retries exhausted)
    "SF1005": RETURN, "SF1010": RETURN, "SF2001": RETURN,
    # Escalate to support (DAMAGED / ADDRESS_ISSUE / LOST_IN_TRANSIT latest)
    "SF1004": ESCALATE, "SF1007": ESCALATE, "SF1009": ESCALATE,
    "SF1011": ESCALATE, "SF1013": ESCALATE, "SF1014": ESCALATE,
    "SF1017": ESCALATE, "SF1021": ESCALATE, "SF1024": ESCALATE,
    "SF1026": ESCALATE, "SF1027": ESCALATE, "SF1028": ESCALATE,
    "SF1029": ESCALATE, "SF1030": ESCALATE, "SF2005": ESCALATE,
    "SF2006": ESCALATE,
    # Delivered — terminal, excluded from triage
    "SF1002": DELIVERED, "SF1006": DELIVERED, "SF1012": DELIVERED,
    "SF1015": DELIVERED, "SF1016": DELIVERED, "SF1019": DELIVERED,
    "SF1020": DELIVERED, "SF1022": DELIVERED, "SF1023": DELIVERED,
    "SF2002": DELIVERED, "SF2003": DELIVERED,
}


class TriageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.decisions, cls.summary = triage_all()
        cls.by_id = {d["shipment_id"]: d for d in cls.decisions}

    def test_every_shipment_decision_matches_hand_table(self):
        self.assertEqual({sid: d["decision"] for sid, d in self.by_id.items()}, EXPECTED)

    def test_summary_counts(self):
        self.assertEqual(self.summary["shipments"], 36)
        self.assertEqual(self.summary["triage"], 25)
        self.assertEqual(self.summary["delivered"], 11)
        self.assertEqual(self.summary[RETRY], 6)
        self.assertEqual(self.summary[RETURN], 3)
        self.assertEqual(self.summary[ESCALATE], 16)

    def test_duplicate_row_counts_once_sf1001(self):
        d = self.by_id["SF1001"]
        self.assertEqual(d["attempts"], 1)
        self.assertTrue(any("duplicate" in f for f in d["flags"]))

    def test_messy_outcome_normalised_sf2004(self):
        d = self.by_id["SF2004"]
        self.assertEqual(d["latest_outcome"], "CUSTOMER_UNREACHABLE")
        self.assertTrue(any("normalis" in f for f in d["flags"]))

    def test_missing_hub_sf2005_still_escalates(self):
        d = self.by_id["SF2005"]
        self.assertEqual(d["decision"], ESCALATE)
        self.assertEqual(d["hub"], "Unknown (missing)")

    def test_over_attempted_sf2001_returns_and_flags(self):
        d = self.by_id["SF2001"]
        self.assertEqual(d["attempts"], 4)
        self.assertTrue(any("exceeds" in f for f in d["flags"]))
        # Regression: reason must not claim "all 3 attempts" for a 4-attempt shipment.
        self.assertIn("4 attempt(s)", d["reason"])

    def test_delivered_then_later_attempt_sf2002_flagged(self):
        d = self.by_id["SF2002"]
        self.assertEqual(d["decision"], DELIVERED)
        self.assertTrue(any("after DELIVERED" in f for f in d["flags"]))

    def test_refused_then_damaged_sf1017_latest_wins(self):
        d = self.by_id["SF1017"]
        self.assertEqual(d["decision"], ESCALATE)
        self.assertEqual(d["latest_outcome"], "DAMAGED")

    def test_hub_is_latest_attempts_hub(self):
        self.assertEqual(self.by_id["SF1004"]["hub"], "BLR-WHFD")


if __name__ == "__main__":
    unittest.main()
