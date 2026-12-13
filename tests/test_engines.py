"""Unit & Integration Test Suite for cf_engine.py, backward_engine.py, and JSON KBs.

Verifies:
1. All 6 Stanford CF (MYCIN) functions and edge cases in `cf_engine.py`.
2. Exact results of Chapter 4 Exercise 1 (Slide 77) and Exercise 2 (Slide 78).
3. Backward chaining DFS (`backward_engine.py`) on 2-tier rules, `A -> B -> A` cycles,
   `if_any` disjunctions, deduplication, and `vehicle_type` filtering.
4. OAV conventions, schema compliance, and end-to-end evaluation of the 3 JSON datasets.
"""

import json
from pathlib import Path
import re
import sys
import unittest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from engine.backward_engine import get_missing_questions
from engine.cf_engine import (
    cf_and,
    cf_not,
    cf_or,
    combine_cf,
    is_converged,
    propagate_cf,
)

DATA_DIR = PROJECT_ROOT / "data"


class TestCFEnginePrimitives(unittest.TestCase):
    """Unit tests for the 6 mandatory functions in cf_engine.py."""

    def test_cf_and(self) -> None:
        self.assertEqual(cf_and([0.9, 0.6, 0.8]), 0.6)
        self.assertEqual(cf_and([0.7, -0.2, 0.4]), -0.2)
        self.assertEqual(cf_and([]), 0.0)

    def test_cf_or(self) -> None:
        self.assertEqual(cf_or([0.2, 0.85, 0.5]), 0.85)
        self.assertEqual(cf_or([-0.8, -0.3]), -0.3)
        self.assertEqual(cf_or([]), 0.0)

    def test_cf_not(self) -> None:
        self.assertEqual(cf_not(0.75), -0.75)
        self.assertEqual(cf_not(-0.4), 0.4)
        self.assertEqual(cf_not(0.0), 0.0)

    def test_propagate_cf(self) -> None:
        # Slide 50 example: fever (0.8) * rule (0.5) = 0.4
        self.assertEqual(propagate_cf(0.8, 0.5), 0.4)
        self.assertEqual(propagate_cf(0.5512, 0.6), 0.3307)
        # Non-positive premise does not activate the rule
        self.assertEqual(propagate_cf(0.0, 0.85), 0.0)
        self.assertEqual(propagate_cf(-0.5, 0.85), 0.0)

    def test_combine_cf(self) -> None:
        # Both positive (Slide 51 example: 0.4 and 0.6 -> 0.76)
        self.assertEqual(combine_cf(0.4, 0.6), 0.76)
        # Both negative: -0.4 + -0.5 + (-0.4 * -0.5) = -0.7
        self.assertEqual(combine_cf(-0.4, -0.5), -0.7)
        # Opposite signs: (0.6 + (-0.4)) / (1 - 0.4) = 0.2 / 0.6 = 0.3333
        self.assertEqual(combine_cf(0.6, -0.4), 0.3333)
        # Neutral 0.0 combined with positive/negative
        self.assertEqual(combine_cf(0.0, 0.7), 0.7)
        self.assertEqual(combine_cf(-0.65, 0.0), -0.65)
        # Complete contradiction (+1.0 and -1.0) -> denominator 0 -> 0.0
        self.assertEqual(combine_cf(1.0, -1.0), 0.0)

    def test_is_converged(self) -> None:
        # Converged by delta < eps (0.01) before max_iter
        self.assertTrue(is_converged(0.4075, 0.4141, iteration=2, max_iter=3, eps=0.01))
        # Converged by reaching max_iter even when delta >= eps
        self.assertTrue(is_converged(0.3072, 0.326, iteration=3, max_iter=3, eps=0.01))
        # Not converged when delta >= eps and iteration < max_iter
        self.assertFalse(is_converged(0.0, 0.24, iteration=1, max_iter=3, eps=0.01))
        self.assertFalse(is_converged(0.24, 0.3072, iteration=2, max_iter=3, eps=0.01))


class TestChapter4Exercises(unittest.TestCase):
    """Verification tests against Chapter 4 Slide 77 (Bài tập 1) & Slide 78 (Bài tập 2)."""

    def test_chapter4_exercise_1(self) -> None:
        """Bài tập 1 Chương 4 (Chẩn đoán chân của John - Slide 77)."""
        facts = {
            "dau": 1.0,
            "sung": 0.7,
            "do": 0.1,
            "sot": 0.4,
            "qua_tai": 1.0,
            "di_chuyen_duoc": 0.8,
        }

        # Rule 1: IF đau AND sốt THEN bị nhiễm trùng (0.6)
        cf_r1_nhiem_trung = propagate_cf(cf_and([facts["dau"], facts["sot"]]), 0.6)
        self.assertEqual(cf_r1_nhiem_trung, 0.24)

        # Rule 2: IF đau AND sưng THEN bị chấn thương (0.8)
        cf_chan_thuong = propagate_cf(cf_and([facts["dau"], facts["sung"]]), 0.8)
        self.assertEqual(cf_chan_thuong, 0.56)

        # Rule 3: IF quá tải THEN bị nhiễm trùng (0.5)
        cf_r3_nhiem_trung = propagate_cf(facts["qua_tai"], 0.5)
        self.assertEqual(cf_r3_nhiem_trung, 0.5)

        # Combine Rule 1 and Rule 3 for "bị nhiễm trùng"
        cf_nhiem_trung = combine_cf(cf_r1_nhiem_trung, cf_r3_nhiem_trung)
        self.assertEqual(cf_nhiem_trung, 0.62)

        # Rule 4: IF bị chấn thương AND đỏ THEN bị gãy (0.8)
        cf_bi_gay = propagate_cf(cf_and([cf_chan_thuong, facts["do"]]), 0.8)
        self.assertEqual(cf_bi_gay, 0.08)

        # Rule 5: IF bị chấn thương AND di chuyển được THEN quá mỏi (0.9)
        cf_qua_moi = propagate_cf(
            cf_and([cf_chan_thuong, facts["di_chuyen_duoc"]]), 0.9
        )
        self.assertEqual(cf_qua_moi, 0.504)

        conclusions = {
            "bi_nhiem_trung": cf_nhiem_trung,
            "bi_chan_thuong": cf_chan_thuong,
            "qua_moi": cf_qua_moi,
            "bi_gay": cf_bi_gay,
        }
        top_diagnosis = max(conclusions, key=conclusions.get)
        self.assertEqual(top_diagnosis, "bi_nhiem_trung")

    def test_chapter4_exercise_2(self) -> None:
        """Bài tập 2 Chương 4 (Xử lý xung đột NOT & vòng lặp hội tụ - Slide 78)."""
        base_facts = {
            "dau": 0.9,
            "sung": 0.6,
            "do": 0.4,
            "sot": 0.7,
            "met_moi": 0.5,
            "van_dong_kem": 0.3,
        }

        # Rule 2: IF sưng AND đỏ THEN viêm (0.6)
        cf_viem = propagate_cf(cf_and([base_facts["sung"], base_facts["do"]]), 0.6)
        self.assertEqual(cf_viem, 0.24)

        # Rule 1: IF đau AND sốt THEN nhiễm trùng (0.7)
        cf_nt_r1 = propagate_cf(cf_and([base_facts["dau"], base_facts["sot"]]), 0.7)
        # Rule 3: IF viêm AND sốt THEN nhiễm trùng (0.5)
        cf_nt_r3 = propagate_cf(cf_and([cf_viem, base_facts["sot"]]), 0.5)
        cf_nhiem_trung = combine_cf(cf_nt_r1, cf_nt_r3)
        self.assertEqual(cf_nhiem_trung, 0.5512)

        # Rule 4: IF nhiễm trùng THEN mệt mỏi (0.6), combined with initial mệt mỏi (0.5)
        cf_met_moi_r4 = propagate_cf(cf_nhiem_trung, 0.6)
        self.assertEqual(cf_met_moi_r4, 0.3307)
        cf_met_moi = combine_cf(base_facts["met_moi"], cf_met_moi_r4)
        self.assertEqual(cf_met_moi, 0.6653)

        # Cycle between Rule 5 (mệt mỏi AND vận động kém -> suy nhược 0.8)
        # and Rule 6 (suy nhược -> vận động kém 0.5), max_iter=3, eps=0.01
        cf_suy_nhuoc = 0.0
        cf_van_dong_kem = base_facts["van_dong_kem"]
        iteration = 0

        while True:
            iteration += 1
            new_suy_nhuoc = propagate_cf(cf_and([cf_met_moi, cf_van_dong_kem]), 0.8)
            new_van_dong_kem = combine_cf(
                base_facts["van_dong_kem"], propagate_cf(new_suy_nhuoc, 0.5)
            )

            sn_done = is_converged(
                cf_suy_nhuoc, new_suy_nhuoc, iteration, max_iter=3, eps=0.01
            )
            vdk_done = is_converged(
                cf_van_dong_kem, new_van_dong_kem, iteration, max_iter=3, eps=0.01
            )
            cf_suy_nhuoc = new_suy_nhuoc
            cf_van_dong_kem = new_van_dong_kem

            if sn_done and vdk_done:
                break

        self.assertEqual(iteration, 3)
        self.assertEqual(cf_suy_nhuoc, 0.326)
        self.assertEqual(cf_van_dong_kem, 0.4141)

        # Conflict between "chấn thương" (Rule 7, Rule 10) and "NOT chấn thương" (Rule 9)
        cf_ct_r7 = propagate_cf(cf_and([base_facts["dau"], cf_van_dong_kem]), 0.7)
        cf_ct_r9 = cf_not(propagate_cf(cf_nhiem_trung, 0.4))
        cf_ct_r10 = propagate_cf(cf_viem, 0.3)

        self.assertEqual(cf_ct_r7, 0.2899)
        self.assertEqual(cf_ct_r9, -0.2205)
        self.assertEqual(cf_ct_r10, 0.072)

        cf_chan_thuong = combine_cf(combine_cf(cf_ct_r7, cf_ct_r9), cf_ct_r10)
        self.assertEqual(cf_chan_thuong, 0.1546)

        # Rule 8: IF chấn thương AND đỏ THEN gãy (0.6)
        cf_gay = propagate_cf(cf_and([cf_chan_thuong, base_facts["do"]]), 0.6)
        self.assertEqual(cf_gay, 0.0928)

        # Final comparison across the 5 target diagnoses required by Slide 78
        target_conclusions = {
            "nhiem_trung": cf_nhiem_trung,
            "viem": cf_viem,
            "chan_thuong": cf_chan_thuong,
            "gay": cf_gay,
            "suy_nhuoc": cf_suy_nhuoc,
        }
        top_conclusion = max(target_conclusions, key=target_conclusions.get)
        self.assertEqual(top_conclusion, "nhiem_trung")


class TestBackwardEngine(unittest.TestCase):
    """Unit tests for backward_engine.get_missing_questions."""

    def test_two_tier_rules_find_missing_root_symptoms(self) -> None:
        """Test case 1: 2-tier rules trace backward to missing root symptoms in order."""
        rules = [
            {
                "rule_id": "R_TIER1_A",
                "vehicle_type": ["xe_so", "xe_tay_ga"],
                "if_all": ["dien.den_pha=mo_yeu", "dien.coi_xe=keu_yeu_hoac_khan"],
                "if_any": [],
                "then": "ket_luan_trung_gian.dien=dien_ap_thap",
            },
            {
                "rule_id": "R_TIER2_GOAL",
                "vehicle_type": ["xe_tay_ga"],
                "if_all": [
                    "ket_luan_trung_gian.dien=dien_ap_thap",
                    "dien.ac_quy=nhanh_het_dien_sau_sac",
                    "dien.den_pha=mo_yeu",
                ],
                "if_any": [],
                "then": "nguyen_nhan.dien=hong_bo_sac",
            },
            {
                "rule_id": "R_OTHER_VEHICLE",
                "vehicle_type": ["xe_so"],
                "if_all": ["khoi_dong.dap_chan=khong_no"],
                "if_any": [],
                "then": "nguyen_nhan.dien=hong_bo_sac",
            },
        ]
        known_facts = {"dien.den_pha=mo_yeu": 0.8}

        missing = get_missing_questions(
            goal="nguyen_nhan.dien=hong_bo_sac",
            known_facts=known_facts,
            rules=rules,
            vehicle_type="xe_tay_ga",
        )

        # Must skip known "dien.den_pha=mo_yeu", ignore "xe_so"-only rule,
        # expand intermediate conclusion first, preserve order, and deduplicate.
        self.assertEqual(
            missing,
            [
                "dien.coi_xe=keu_yeu_hoac_khan",
                "dien.ac_quy=nhanh_het_dien_sau_sac",
            ],
        )

    def test_cyclic_rules_a_to_b_to_a_no_recursion_error(self) -> None:
        """Test case 2: Rule graph with cycle A -> B -> A terminates cleanly without error."""
        cyclic_rules = [
            {
                "rule_id": "R_CYCLE_1",
                "vehicle_type": ["xe_so", "xe_tay_ga"],
                "if_all": ["ket_luan_trung_gian.dien=B", "dien.symptom_1=co"],
                "if_any": [],
                "then": "nguyen_nhan.dien=A",
            },
            {
                "rule_id": "R_CYCLE_2",
                "vehicle_type": ["xe_so", "xe_tay_ga"],
                "if_all": ["nguyen_nhan.dien=A", "dien.symptom_2=co"],
                "if_any": ["dien.symptom_1=co", "dien.symptom_3=co"],
                "then": "ket_luan_trung_gian.dien=B",
            },
        ]
        known_facts = {"dien.symptom_3=co": 0.9}

        missing = get_missing_questions(
            goal="nguyen_nhan.dien=A",
            known_facts=known_facts,
            rules=cyclic_rules,
            vehicle_type="xe_so",
        )

        # Must not raise RecursionError, must not leak intermediate nodes A or B,
        # and must deduplicate "dien.symptom_1=co" while preserving DFS discovery order.
        self.assertEqual(missing, ["dien.symptom_2=co", "dien.symptom_1=co"])

    def test_known_intermediate_fact_short_circuits_subgoal(self) -> None:
        """If an intermediate conclusion is already in known_facts, do not re-ask its inputs."""
        rules = [
            {
                "rule_id": "R1",
                "vehicle_type": ["xe_tay_ga"],
                "if_all": ["dien.s1=yes", "dien.s2=yes"],
                "if_any": [],
                "then": "ket_luan_trung_gian.dien=mid",
            },
            {
                "rule_id": "R2",
                "vehicle_type": ["xe_tay_ga"],
                "if_all": ["ket_luan_trung_gian.dien=mid", "khoi_dong.s3=yes"],
                "if_any": [],
                "then": "nguyen_nhan.dien=final",
            },
        ]
        known = {"ket_luan_trung_gian.dien=mid": 0.75}
        missing = get_missing_questions(
            "nguyen_nhan.dien=final", known, rules, "xe_tay_ga"
        )
        self.assertEqual(missing, ["khoi_dong.s3=yes"])


class TestDatasetsAndBetaScenarios(unittest.TestCase):
    """Schema validation and forward/backward integration tests for the 3 JSON files."""

    @classmethod
    def setUpClass(cls) -> None:
        with (DATA_DIR / "symptoms_electric_start.json").open(encoding="utf-8") as f:
            cls.symptoms: dict = json.load(f)
        with (DATA_DIR / "kb_electric_start.json").open(encoding="utf-8") as f:
            cls.rules: list[dict] = json.load(f)
        with (DATA_DIR / "beta_tests.json").open(encoding="utf-8") as f:
            cls.beta_tests: list[dict] = json.load(f)

    def test_json_conventions_and_partition_constraints(self) -> None:
        oav_pattern = re.compile(
            r"^(khoi_dong|dien|ket_luan_trung_gian|nguyen_nhan)\.[a-z0-9_]+=[a-z0-9_]+$"
        )
        allowed_vtypes = {"xe_so", "xe_tay_ga"}
        allowed_urgencies = {"khan_cap", "cao", "trung_binh", "thap"}

        # Validate symptoms_electric_start.json
        self.assertGreaterEqual(len(self.symptoms), 15)
        for key, meta in self.symptoms.items():
            self.assertRegex(key, oav_pattern)
            prefix = key.split(".", 1)[0]
            self.assertIn(prefix, {"khoi_dong", "dien"})
            self.assertEqual(meta["category"], prefix)
            self.assertTrue(meta["question"].strip())
            self.assertTrue(set(meta["vehicle_type"]).issubset(allowed_vtypes))

        # Validate kb_electric_start.json (20-25 rules, >= 4 two-tier rules, R3_ prefix)
        self.assertGreaterEqual(len(self.rules), 20)
        self.assertLessEqual(len(self.rules), 25)

        intermediate_targets = {
            r["then"]
            for r in self.rules
            if r["then"].startswith("ket_luan_trung_gian.")
        }
        seen_ids: set[str] = set()
        two_tier_count = 0

        for rule in self.rules:
            rid = rule["rule_id"]
            self.assertTrue(rid.startswith("R3_"))
            self.assertNotIn(rid, seen_ids)
            seen_ids.add(rid)

            self.assertTrue(set(rule["vehicle_type"]).issubset(allowed_vtypes))
            self.assertIn(rule["urgency"], allowed_urgencies)
            self.assertIsInstance(rule["hard_rule"], bool)
            self.assertGreater(rule["cf_rule"], 0.0)
            self.assertLessEqual(rule["cf_rule"], 1.0)
            self.assertRegex(rule["then"], oav_pattern)

            if_all = rule["if_all"]
            if_any = rule["if_any"]
            # Must use either AND (if_all) or OR (if_any), not both simultaneously
            self.assertTrue(
                (bool(if_all) and not bool(if_any))
                or (bool(if_any) and not bool(if_all)),
                f"Rule {rid} must populate exclusively if_all or if_any",
            )

            conditions = if_all + if_any
            if any(c in intermediate_targets for c in conditions):
                two_tier_count += 1

            for cond in conditions:
                self.assertRegex(cond, oav_pattern)
                if cond.startswith("ket_luan_trung_gian."):
                    self.assertIn(cond, intermediate_targets)
                else:
                    self.assertIn(cond, self.symptoms)
                    self.assertTrue(
                        set(rule["vehicle_type"]).issubset(
                            set(self.symptoms[cond]["vehicle_type"])
                        ),
                        f"Symptom {cond} in {rid} does not cover rule vehicle_type",
                    )

        self.assertGreaterEqual(two_tier_count, 4)
        self.assertEqual(len(self.beta_tests), 10)

    def test_beta_scenarios_forward_and_backward_execution(self) -> None:
        """Simulate multi-pass Stanford CF forward inference on all 10 beta test cases."""
        for case in self.beta_tests:
            vtype = case["vehicle_type"]
            base_facts: dict[str, float] = dict(case["facts"])

            for fact_key in base_facts:
                self.assertIn(fact_key, self.symptoms)

            working_facts = dict(base_facts)
            rule_contributions: dict[str, dict[str, float]] = {}
            hard_alert_triggered = False

            for iteration in range(1, 4):
                prev_facts = dict(working_facts)
                for rule in self.rules:
                    if vtype not in rule["vehicle_type"]:
                        continue

                    if rule["if_all"]:
                        premise_cf = cf_and(
                            [working_facts.get(c, 0.0) for c in rule["if_all"]]
                        )
                    else:
                        premise_cf = cf_or(
                            [working_facts.get(c, 0.0) for c in rule["if_any"]]
                        )

                    inferred_cf = propagate_cf(premise_cf, rule["cf_rule"])
                    if inferred_cf == 0.0:
                        continue

                    if rule["hard_rule"]:
                        hard_alert_triggered = True

                    target = rule["then"]
                    rule_contributions.setdefault(target, {})[
                        rule["rule_id"]
                    ] = inferred_cf

                    combined: float | None = base_facts.get(target)
                    for contrib in rule_contributions[target].values():
                        combined = (
                            contrib
                            if combined is None
                            else combine_cf(combined, contrib)
                        )
                    if combined is not None:
                        working_facts[target] = combined

                all_keys = set(prev_facts) | set(working_facts)
                if all(
                    is_converged(
                        prev_facts.get(k, 0.0),
                        working_facts.get(k, 0.0),
                        iteration,
                    )
                    for k in all_keys
                ):
                    break

            diagnoses = {
                k: v for k, v in working_facts.items() if k.startswith("nguyen_nhan.")
            }
            self.assertTrue(
                diagnoses, f"No diagnosis fired for {case['case_id']}"
            )
            top_diagnosis = max(diagnoses, key=diagnoses.get)

            self.assertEqual(
                top_diagnosis,
                case["expected_top_diagnosis"],
                f"Mismatch on {case['case_id']}: got {diagnoses}",
            )
            self.assertEqual(
                hard_alert_triggered,
                case["expect_hard_alert"],
                f"Hard alert mismatch on {case['case_id']}",
            )

            # Backward chaining on top diagnosis must only return valid unasked symptoms
            missing = get_missing_questions(
                top_diagnosis, base_facts, self.rules, vtype
            )
            for sym in missing:
                self.assertIn(sym, self.symptoms)
                self.assertNotIn(sym, base_facts)

        # Explicitly verify BETA_01 backward engine discovers missing "khoi_dong.tieng_de=quay_yeu"
        beta_01 = self.beta_tests[0]
        missing_b01 = get_missing_questions(
            beta_01["expected_top_diagnosis"],
            beta_01["facts"],
            self.rules,
            beta_01["vehicle_type"],
        )
        self.assertIn("khoi_dong.tieng_de=quay_yeu", missing_b01)


if __name__ == "__main__":
    unittest.main(verbosity=2)
