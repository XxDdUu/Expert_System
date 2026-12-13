"""Automated Evaluation Script for Alpha (15) & Beta (10) Diagnostic Test Suites.

Loads the merged knowledge base (`kb_engine_fuel.json` + `kb_electric_start.json`)
and runs all 25 test cases (`alpha_tests.json` + `beta_tests.json`) through
`run_forward_chaining`. Reports:
- Top-1 diagnostic accuracy
- Hard Rule activation accuracy
- Failed cases classified into False Positive (Type I) and False Negative (Type II)
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from engine.forward_engine import run_forward_chaining
from engine.kb_loader import load_rules, load_test_cases


def _classify_errors(
    expected_top: str,
    actual_top: str | None,
    diagnosis_codes: list[str],
    expect_hard: bool,
    actual_hard: bool,
) -> list[str]:
    """Classify any mismatches into Type I (False Positive) and Type II (False Negative)."""
    error_tags: list[str] = []

    if actual_top != expected_top:
        if actual_top is not None:
            error_tags.append(
                f"False Positive (Type I): suy ra sai '{actual_top}' ở Top-1"
            )
        if expected_top not in diagnosis_codes:
            error_tags.append(
                f"False Negative (Type II): bỏ sót hoàn toàn '{expected_top}'"
            )
        else:
            error_tags.append(
                f"False Negative (Type II): '{expected_top}' xếp dưới Top-1"
            )

    if expect_hard and not actual_hard:
        error_tags.append(
            "False Negative (Type II): bỏ sót cảnh báo Hard Rule (expect=True, actual=False)"
        )
    elif not expect_hard and actual_hard:
        error_tags.append(
            "False Positive (Type I): kích hoạt nhầm Hard Rule (expect=False, actual=True)"
        )

    return error_tags


def evaluate_suite(
    cases: list[dict[str, Any]],
    rules: list[dict[str, Any]],
    suite_name: str,
) -> list[dict[str, Any]]:
    """Evaluate a list of test cases against the given rules."""
    records: list[dict[str, Any]] = []
    for case in cases:
        result = run_forward_chaining(
            vehicle_type=case["vehicle_type"],
            initial_facts=case["facts"],
            rules=rules,
        )
        diagnoses = result["diagnoses"]
        diagnosis_codes = [d["code"] for d in diagnoses]
        top_diag = diagnoses[0] if diagnoses else None
        actual_top = top_diag["code"] if top_diag else None
        actual_cf = top_diag["cf"] if top_diag else 0.0
        actual_hard = bool(result["hard_alert"])

        expected_top = case["expected_top_diagnosis"]
        expect_hard = bool(case["expect_hard_alert"])

        top1_correct = actual_top == expected_top
        hard_correct = actual_hard == expect_hard
        passed = top1_correct and hard_correct

        error_tags = (
            []
            if passed
            else _classify_errors(
                expected_top=expected_top,
                actual_top=actual_top,
                diagnosis_codes=diagnosis_codes,
                expect_hard=expect_hard,
                actual_hard=actual_hard,
            )
        )

        records.append(
            {
                "suite": suite_name,
                "case_id": case["case_id"],
                "description": case.get("description", ""),
                "vehicle_type": case["vehicle_type"],
                "facts": case["facts"],
                "expected_top_diagnosis": expected_top,
                "actual_top_diagnosis": actual_top,
                "actual_diagnosis_name": (
                    top_diag["diagnosis_name"] if top_diag else None
                ),
                "actual_cf": actual_cf,
                "expect_hard_alert": expect_hard,
                "actual_hard_alert": actual_hard,
                "top1_correct": top1_correct,
                "hard_correct": hard_correct,
                "passed": passed,
                "error_tags": error_tags,
                "all_diagnoses": diagnoses,
                "trace": result["trace"],
            }
        )
    return records


def evaluate_all_tests(
    rule_files: list[str] | None = None,
    alpha_file: str | None = None,
    beta_file: str | None = None,
) -> dict[str, Any]:
    """Run both Alpha (15) and Beta (10) test suites and return summary statistics."""
    data_dir = PROJECT_ROOT / "data"
    if rule_files is None:
        rule_files = [
            str(data_dir / "kb_engine_fuel.json"),
            str(data_dir / "kb_electric_start.json"),
        ]
    alpha_path = str(data_dir / "alpha_tests.json") if alpha_file is None else alpha_file
    beta_path = str(data_dir / "beta_tests.json") if beta_file is None else beta_file

    rules = load_rules(rule_files)
    alpha_cases = load_test_cases([alpha_path])
    beta_cases = load_test_cases([beta_path])

    alpha_results = evaluate_suite(alpha_cases, rules, "Alpha (TV2)")
    beta_results = evaluate_suite(beta_cases, rules, "Beta (TV3)")
    all_results = alpha_results + beta_results

    total = len(all_results)
    top1_correct = sum(1 for r in all_results if r["top1_correct"])
    hard_correct = sum(1 for r in all_results if r["hard_correct"])
    passed_count = sum(1 for r in all_results if r["passed"])

    false_positives = [
        r
        for r in all_results
        if any("False Positive (Type I)" in tag for tag in r["error_tags"])
    ]
    false_negatives = [
        r
        for r in all_results
        if any("False Negative (Type II)" in tag for tag in r["error_tags"])
    ]
    failed_cases = [r for r in all_results if not r["passed"]]

    return {
        "total": total,
        "passed": passed_count,
        "top1_correct": top1_correct,
        "top1_accuracy": round((top1_correct / total) * 100, 2) if total else 0.0,
        "hard_correct": hard_correct,
        "hard_accuracy": round((hard_correct / total) * 100, 2) if total else 0.0,
        "alpha": alpha_results,
        "beta": beta_results,
        "results": all_results,
        "failed_cases": failed_cases,
        "false_positives": false_positives,
        "false_negatives": false_negatives,
    }


def print_report(summary: dict[str, Any]) -> None:
    """Print formatted evaluation summary and Type I / Type II error breakdown."""
    alpha_res = summary["alpha"]
    beta_res = summary["beta"]
    alpha_top1 = sum(1 for r in alpha_res if r["top1_correct"])
    beta_top1 = sum(1 for r in beta_res if r["top1_correct"])
    alpha_hard = sum(1 for r in alpha_res if r["hard_correct"])
    beta_hard = sum(1 for r in beta_res if r["hard_correct"])

    print("=" * 78)
    print("BÁO CÁO ĐÁNH GIÁ HỆ CHUYÊN GIA CHẨN ĐOÁN XE MÁY (25 CA ALPHA & BETA)")
    print("=" * 78)
    print(
        f"Tổng số ca kiểm thử : {summary['total']} "
        f"(Alpha TV2: {len(alpha_res)}, Beta TV3: {len(beta_res)})"
    )
    print(
        f"Đúng Top-1 tổng hợp  : {summary['top1_correct']}/{summary['total']} "
        f"({summary['top1_accuracy']:.2f}%)"
    )
    print(
        f"  - Alpha-Test (TV2) : {alpha_top1}/{len(alpha_res)} "
        f"({(alpha_top1 / len(alpha_res) * 100) if alpha_res else 0:.2f}%)"
    )
    print(
        f"  - Beta-Test  (TV3) : {beta_top1}/{len(beta_res)} "
        f"({(beta_top1 / len(beta_res) * 100) if beta_res else 0:.2f}%)"
    )
    print(
        f"Đúng Hard Rule       : {summary['hard_correct']}/{summary['total']} "
        f"({summary['hard_accuracy']:.2f}%)"
    )
    print(
        f"  - Alpha Hard Rule  : {alpha_hard}/{len(alpha_res)} | "
        f"Beta Hard Rule: {beta_hard}/{len(beta_res)}"
    )
    print(
        f"Đạt toàn phần (Pass) : {summary['passed']}/{summary['total']}"
    )
    print("-" * 78)

    for rec in summary["results"]:
        status = "PASS" if rec["passed"] else "FAIL"
        hard_info = f"Hard={rec['actual_hard_alert']}/{rec['expect_hard_alert']}"
        print(
            f"[{status}] {rec['case_id']:<8} ({rec['vehicle_type']:<9}) | "
            f"CF={rec['actual_cf']:<6} | {hard_info:<16} | "
            f"Top1={rec['actual_top_diagnosis']}"
        )

    print("-" * 78)
    print(
        f"Tổng ca lỗi: {len(summary['failed_cases'])} | "
        f"False Positive (Type I): {len(summary['false_positives'])} | "
        f"False Negative (Type II): {len(summary['false_negatives'])}"
    )

    if summary["failed_cases"]:
        print("\nCHI TIẾT CÁC CA SAI (ĐỂ TINH CHỈNH cf_rule):")
        for fail in summary["failed_cases"]:
            print(f"* {fail['case_id']} ({fail['suite']}): {fail['description']}")
            print(f"  - Kỳ vọng : {fail['expected_top_diagnosis']} (Hard={fail['expect_hard_alert']})")
            print(f"  - Thực tế : {fail['actual_top_diagnosis']} (CF={fail['actual_cf']}, Hard={fail['actual_hard_alert']})")
            for tag in fail["error_tags"]:
                print(f"  - Phân loại: {tag}")
    else:
        print("Không có ca sai nào (0 False Positive, 0 False Negative).")
    print("=" * 78)


def main() -> int:
    summary = evaluate_all_tests()
    print_report(summary)
    return 0 if summary["passed"] == summary["total"] else 1


if __name__ == "__main__":
    sys.exit(main())
