import unittest
from copy import deepcopy
from domain import EXAMPLE, analyse


class PlanTests(unittest.TestCase):
    def test_new_judgement_rechecks_child_then_holds_grandchild(self):
        report = analyse(EXAMPLE)
        self.assertEqual([row["action"] for row in report["review_order"]],
                         ["judgement_changed", "recheck_parent_judgements", "hold_for_parents"])

    def test_missing_parent_blocks_prior_acceptance(self):
        result = analyse({"works": EXAMPLE["works"][:2]})
        self.assertEqual(result["held_descendants"], 2)
        self.assertEqual(result["review_order"][0]["action"], "locate_missing_evidence")

    def test_interruption_preserves_work_and_independent_branch(self):
        data = deepcopy(EXAMPLE)
        data["works"][-1]["state"] = "check_interrupted"
        data["works"].append({"key": "other", "state": "accepted", "parents": []})
        rows = {row["key"]: row for row in analyse(data)["review_order"]}
        self.assertEqual(rows["source"]["action"], "retry_check_on_saved_work")
        self.assertEqual(rows["other"]["action"], "no_change_reported")
        self.assertEqual(rows["report"]["first_unresolved"], ["summary"])

    def test_change_in_work_or_policy_has_different_cost(self):
        for state, action in [("work_changed", "plan_new_work_key"),
                              ("policy_changed", "recheck_saved_work")]:
            result = analyse({"works": [{"key": "one", "parents": [], "state": state}]})
            self.assertEqual(result["review_order"][0]["action"], action)

    def test_cycle_and_duplicates(self):
        data = deepcopy(EXAMPLE)
        data["works"][-1]["parents"] = ["report"]
        for works in (data["works"], EXAMPLE["works"] * 2,
                      [{"key": "x", "parents": ["p", "p"], "state": "accepted"}]):
            with self.assertRaises(ValueError):
                analyse({"works": works})
