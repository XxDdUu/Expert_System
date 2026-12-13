"""Integrated Web Application for Motorcycle Diagnostic Expert System (Topic 9).

Integrates:
- Member 3: Stanford CF engine (`cf_engine.py`), DFS backward chaining
  (`backward_engine.py`), Electrical & Starting KB (`kb_electric_start.json`,
  `symptoms_electric_start.json`, `beta_tests.json`).
- Member 2: Engine/Fuel/Transmission/Safety KB (`kb_engine_fuel.json`,
  `symptoms_engine_fuel.json`, `alpha_tests.json`) and KB validator
  (`kb_validator.py`).

Uses only Python 3.10+ standard library (`http.server`, `json`, `pathlib`, etc.).
Run with: `python3 app.py` (default: http://127.0.0.1:8765).
"""

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
from typing import Any
from urllib.parse import urlparse

from engine.backward_engine import get_missing_questions
from engine.cf_engine import (
    cf_and,
    cf_or,
    combine_cf,
    is_converged,
    propagate_cf
)
from engine.kb_validator import validate_kb
BASE_DIR = Path(__file__).resolve().parent

RULE_FILES = [
    BASE_DIR / "kb_engine_fuel.json",
    BASE_DIR / "kb_electric_start.json",
]
SYMPTOM_FILES = [
    BASE_DIR / "symptoms_engine_fuel.json",
    BASE_DIR / "symptoms_electric_start.json",
]
ALPHA_TEST_FILE = BASE_DIR / "alpha_tests.json"
BETA_TEST_FILE = BASE_DIR / "beta_tests.json"

URGENCY_ORDER = {"khan_cap": 0, "cao": 1, "trung_binh": 2, "thap": 3}


def load_system_data() -> dict[str, Any]:
    """Load and merge all symptoms, rules, test suites, and validation results."""
    symptoms: dict[str, dict[str, Any]] = {}
    for path in SYMPTOM_FILES:
        if path.is_file():
            with path.open("r", encoding="utf-8") as f:
                data = json.load(f)
                source = "TV2" if "engine_fuel" in path.name else "TV3"
                for key, meta in data.items():
                    symptoms[key] = {**meta, "source": source}

    rules: list[dict[str, Any]] = []
    for path in RULE_FILES:
        if path.is_file():
            with path.open("r", encoding="utf-8") as f:
                data = json.load(f)
                source = "TV2" if "engine_fuel" in path.name else "TV3"
                for rule in data:
                    rules.append({**rule, "source": source})

    alpha_tests: list[dict[str, Any]] = []
    if ALPHA_TEST_FILE.is_file():
        with ALPHA_TEST_FILE.open("r", encoding="utf-8") as f:
            alpha_tests = json.load(f)

    beta_tests: list[dict[str, Any]] = []
    if BETA_TEST_FILE.is_file():
        with BETA_TEST_FILE.open("r", encoding="utf-8") as f:
            beta_tests = json.load(f)

    validation_errors = validate_kb(
        [str(p) for p in RULE_FILES if p.is_file()],
        [str(p) for p in SYMPTOM_FILES if p.is_file()],
    )

    return {
        "symptoms": symptoms,
        "rules": rules,
        "alpha_tests": alpha_tests,
        "beta_tests": beta_tests,
        "validation_errors": validation_errors,
    }


def diagnose(
    vehicle_type: str,
    input_facts: dict[str, float],
    rules: list[dict[str, Any]],
    symptoms: dict[str, dict[str, Any]],
    max_iter: int = 3,
    eps: float = 0.01,
) -> dict[str, Any]:
    """Run multi-pass Stanford CF forward chaining + DFS backward question discovery."""
    base_facts: dict[str, float] = {}
    for key, val in input_facts.items():
        try:
            num = float(val)
        except (TypeError, ValueError):
            continue
        base_facts[key] = max(-1.0, min(1.0, round(num, 4)))

    working_facts: dict[str, float] = dict(base_facts)
    rule_contributions: dict[str, dict[str, float]] = {}
    rule_traces: dict[str, dict[str, Any]] = {}
    meta_by_target: dict[str, dict[str, Any]] = {}
    hard_alerts: list[dict[str, Any]] = []
    hard_alert_ids: set[str] = set()
    iterations_run = 0

    for iteration in range(1, max_iter + 1):
        iterations_run = iteration
        prev_facts = dict(working_facts)

        for rule in rules:
            if vehicle_type not in rule.get("vehicle_type", []):
                continue

            if rule.get("if_all"):
                conds = rule["if_all"]
                logic = "AND"
                cond_values = {c: working_facts.get(c, 0.0) for c in conds}
                premise_cf = cf_and(list(cond_values.values()))
            else:
                conds = rule.get("if_any", [])
                logic = "OR"
                cond_values = {c: working_facts.get(c, 0.0) for c in conds}
                premise_cf = cf_or(list(cond_values.values()))

            inferred_cf = propagate_cf(premise_cf, rule["cf_rule"])
            if inferred_cf == 0.0:
                continue

            target = rule["then"]
            rule_id = rule["rule_id"]
            rule_contributions.setdefault(target, {})[rule_id] = inferred_cf

            # Combine evidence for `target` cleanly without double-counting across passes
            combined: float | None = base_facts.get(target)
            for contrib in rule_contributions[target].values():
                combined = contrib if combined is None else combine_cf(combined, contrib)
            if combined is not None:
                working_facts[target] = combined

            rule_traces[rule_id] = {
                "rule_id": rule_id,
                "source": rule.get("source", ""),
                "logic": logic,
                "conditions": cond_values,
                "premise_cf": round(premise_cf, 4),
                "cf_rule": rule["cf_rule"],
                "inferred_cf": inferred_cf,
                "then": target,
                "combined_cf": working_facts[target],
                "hard_rule": rule["hard_rule"],
                "diagnosis_name": rule["diagnosis_name"],
                "urgency": rule["urgency"],
                "iteration": iteration,
            }

            existing = meta_by_target.get(target)
            if existing is None or rule["priority"] < existing["priority"] or rule["hard_rule"]:
                meta_by_target[target] = {
                    "diagnosis_name": rule["diagnosis_name"],
                    "remedy": rule["remedy"],
                    "urgency": rule["urgency"],
                    "priority": rule["priority"],
                    "hard_rule": rule["hard_rule"],
                }

            if rule["hard_rule"] and rule_id not in hard_alert_ids:
                hard_alert_ids.add(rule_id)
                hard_alerts.append(
                    {
                        "rule_id": rule_id,
                        "target": target,
                        "diagnosis_name": rule["diagnosis_name"],
                        "remedy": rule["remedy"],
                        "cf": working_facts[target],
                        "urgency": rule["urgency"],
                    }
                )

        all_keys = set(prev_facts) | set(working_facts)
        if all(
            is_converged(
                prev_facts.get(k, 0.0),
                working_facts.get(k, 0.0),
                iteration,
                max_iter=max_iter,
                eps=eps,
            )
            for k in all_keys
        ):
            break

    # Build intermediate and final diagnosis lists
    intermediates: list[dict[str, Any]] = []
    diagnoses: list[dict[str, Any]] = []

    for target, cf_val in working_facts.items():
        if target in base_facts and target not in rule_contributions:
            continue
        meta = meta_by_target.get(target, {})
        fired_rules = [
            rule_traces[rid]
            for rid in rule_contributions.get(target, {})
            if rid in rule_traces
        ]
        if target.startswith("ket_luan_trung_gian."):
            intermediates.append(
                {
                    "code": target,
                    "name": meta.get("diagnosis_name", target),
                    "cf": cf_val,
                    "urgency": meta.get("urgency", "trung_binh"),
                    "fired_rules": fired_rules,
                }
            )
        elif target.startswith("nguyen_nhan."):
            missing_keys = get_missing_questions(target, base_facts, rules, vehicle_type)
            missing_details = [
                {
                    "code": key,
                    "question": symptoms.get(key, {}).get("question", key),
                    "category": symptoms.get(key, {}).get("category", key.split(".")[0]),
                }
                for key in missing_keys
                if key in symptoms
            ]
            diagnoses.append(
                {
                    "code": target,
                    "diagnosis_name": meta.get("diagnosis_name", target),
                    "remedy": meta.get("remedy", ""),
                    "cf": cf_val,
                    "urgency": meta.get("urgency", "trung_binh"),
                    "priority": meta.get("priority", 2),
                    "hard_rule": bool(meta.get("hard_rule", False)),
                    "fired_rules": fired_rules,
                    "missing_questions": missing_details,
                }
            )

    diagnoses.sort(
        key=lambda d: (
            0 if d["hard_rule"] else 1,
            -d["cf"],
            URGENCY_ORDER.get(d["urgency"], 9),
        )
    )
    intermediates.sort(key=lambda x: -x["cf"])

    # If no diagnosis fired yet, suggest high-value partial-match follow-up questions
    suggested_questions: list[dict[str, Any]] = []
    if diagnoses:
        suggested_questions = diagnoses[0]["missing_questions"][:6]
    elif base_facts:
        positive_facts = {k for k, v in base_facts.items() if v > 0}
        candidate_scores: list[tuple[int, str]] = []
        for rule in rules:
            if vehicle_type not in rule.get("vehicle_type", []):
                continue
            conds = rule.get("if_all", []) + rule.get("if_any", [])
            overlap = sum(1 for c in conds if c in positive_facts)
            if overlap > 0:
                candidate_scores.append((overlap, rule["then"]))
        candidate_scores.sort(key=lambda pair: -pair[0])
        seen_q: set[str] = set()
        for _, goal in candidate_scores[:5]:
            for key in get_missing_questions(goal, base_facts, rules, vehicle_type):
                if key not in seen_q and key in symptoms:
                    seen_q.add(key)
                    suggested_questions.append(
                        {
                            "code": key,
                            "question": symptoms[key]["question"],
                            "category": symptoms[key]["category"],
                            "for_goal": goal,
                        }
                    )
                if len(suggested_questions) >= 6:
                    break
            if len(suggested_questions) >= 6:
                break

    return {
        "vehicle_type": vehicle_type,
        "iterations": iterations_run,
        "hard_alert": len(hard_alerts) > 0,
        "hard_alerts": hard_alerts,
        "diagnoses": diagnoses,
        "intermediates": intermediates,
        "fired_traces": list(rule_traces.values()),
        "suggested_questions": suggested_questions,
    }


def run_benchmark(system_data: dict[str, Any]) -> dict[str, Any]:
    """Execute all Alpha (15) and Beta (10) test cases against the merged KB."""
    results: dict[str, list[dict[str, Any]]] = {"alpha": [], "beta": []}
    for suite_key, cases in (
        ("alpha", system_data["alpha_tests"]),
        ("beta", system_data["beta_tests"]),
    ):
        for case in cases:
            out = diagnose(
                vehicle_type=case["vehicle_type"],
                input_facts=case["facts"],
                rules=system_data["rules"],
                symptoms=system_data["symptoms"],
            )
            top = out["diagnoses"][0] if out["diagnoses"] else None
            actual_top = top["code"] if top else None
            actual_cf = top["cf"] if top else 0.0
            passed = (
                actual_top == case["expected_top_diagnosis"]
                and out["hard_alert"] == case["expect_hard_alert"]
            )
            results[suite_key].append(
                {
                    "case_id": case["case_id"],
                    "description": case["description"],
                    "vehicle_type": case["vehicle_type"],
                    "facts": case["facts"],
                    "expected_top_diagnosis": case["expected_top_diagnosis"],
                    "actual_top_diagnosis": actual_top,
                    "actual_diagnosis_name": top["diagnosis_name"] if top else None,
                    "actual_cf": actual_cf,
                    "expect_hard_alert": case["expect_hard_alert"],
                    "actual_hard_alert": out["hard_alert"],
                    "passed": passed,
                }
            )

    total = len(results["alpha"]) + len(results["beta"])
    passed_count = sum(1 for r in results["alpha"] + results["beta"] if r["passed"])
    return {
        "total": total,
        "passed": passed_count,
        "alpha": results["alpha"],
        "beta": results["beta"],
    }


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Hệ Chuyên Gia Chẩn Đoán Sự Cố Xe Máy — Đề tài 9</title>
  <style>
    :root {
      --bg: #0f172a;
      --surface: #1e293b;
      --surface-2: #273449;
      --border: #334155;
      --text: #f1f5f9;
      --muted: #94a3b8;
      --primary: #38bdf8;
      --primary-dark: #0284c7;
      --accent: #a78bfa;
      --ok: #22c55e;
      --warn: #f59e0b;
      --danger: #ef4444;
      --danger-bg: rgba(239, 68, 68, 0.14);
      --radius: 12px;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
      background: linear-gradient(180deg, #0b1120 0%, #0f172a 100%);
      color: var(--text);
      min-height: 100vh;
    }
    header {
      background: rgba(15, 23, 42, 0.92);
      backdrop-filter: blur(10px);
      border-bottom: 1px solid var(--border);
      position: sticky;
      top: 0;
      z-index: 20;
    }
    .header-inner {
      max-width: 1360px;
      margin: 0 auto;
      padding: 14px 20px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      flex-wrap: wrap;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 12px;
    }
    .brand-icon {
      width: 42px;
      height: 42px;
      border-radius: 10px;
      background: linear-gradient(135deg, var(--primary), var(--accent));
      display: grid;
      place-items: center;
      font-size: 22px;
      font-weight: 800;
      color: #0f172a;
      flex-shrink: 0;
    }
    .brand h1 {
      margin: 0;
      font-size: 1.15rem;
      letter-spacing: -0.01em;
    }
    .brand p {
      margin: 2px 0 0;
      font-size: 0.82rem;
      color: var(--muted);
    }
    .kb-pill {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 6px 12px;
      border-radius: 999px;
      font-size: 0.8rem;
      background: rgba(34, 197, 94, 0.14);
      border: 1px solid rgba(34, 197, 94, 0.35);
      color: #86efac;
      font-weight: 600;
    }
    .kb-pill.error {
      background: var(--danger-bg);
      border-color: rgba(239, 68, 68, 0.5);
      color: #fca5a5;
    }
    .tabs {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
    }
    .tab-btn {
      background: transparent;
      border: 1px solid var(--border);
      color: var(--muted);
      padding: 8px 14px;
      border-radius: 8px;
      cursor: pointer;
      font-size: 0.88rem;
      font-weight: 600;
      transition: all 0.15s ease;
    }
    .tab-btn:hover { color: var(--text); border-color: var(--primary); }
    .tab-btn.active {
      background: var(--primary);
      color: #0b1120;
      border-color: var(--primary);
    }
    main {
      max-width: 1360px;
      margin: 0 auto;
      padding: 20px;
    }
    .tab-panel { display: none; }
    .tab-panel.active { display: block; }

    .grid-2 {
      display: grid;
      grid-template-columns: minmax(340px, 1.05fr) minmax(360px, 1fr);
      gap: 20px;
      align-items: start;
    }
    @media (max-width: 960px) {
      .grid-2 { grid-template-columns: 1fr; }
    }
    .card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 18px;
    }
    .card-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 14px;
      flex-wrap: wrap;
    }
    .card-title {
      margin: 0;
      font-size: 1rem;
      font-weight: 700;
    }
    .vehicle-switch {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
      margin-bottom: 14px;
    }
    .vehicle-btn {
      padding: 12px;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: var(--surface-2);
      color: var(--text);
      cursor: pointer;
      text-align: left;
      transition: all 0.15s ease;
    }
    .vehicle-btn strong { display: block; font-size: 0.95rem; }
    .vehicle-btn span { font-size: 0.78rem; color: var(--muted); }
    .vehicle-btn.active {
      border-color: var(--primary);
      background: rgba(56, 189, 248, 0.14);
      box-shadow: 0 0 0 1px var(--primary) inset;
    }
    .search-row {
      display: flex;
      gap: 8px;
      margin-bottom: 12px;
    }
    input[type="text"], select {
      background: #0f172a;
      border: 1px solid var(--border);
      color: var(--text);
      padding: 9px 12px;
      border-radius: 8px;
      font-size: 0.88rem;
      outline: none;
    }
    input[type="text"]:focus, select:focus { border-color: var(--primary); }
    .search-row input { flex: 1; }
    .cat-pills {
      display: flex;
      gap: 6px;
      flex-wrap: wrap;
      margin-bottom: 12px;
    }
    .cat-pill {
      padding: 5px 10px;
      border-radius: 999px;
      font-size: 0.78rem;
      font-weight: 600;
      border: 1px solid var(--border);
      background: #0f172a;
      color: var(--muted);
      cursor: pointer;
    }
    .cat-pill.active {
      background: rgba(56, 189, 248, 0.2);
      color: var(--primary);
      border-color: var(--primary);
    }
    .symptom-list {
      max-height: 490px;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 8px;
      padding-right: 4px;
    }
    .symptom-item {
      border: 1px solid var(--border);
      background: rgba(15, 23, 42, 0.55);
      border-radius: 10px;
      padding: 10px 12px;
      transition: border-color 0.15s ease;
    }
    .symptom-item.selected {
      border-color: var(--primary);
      background: rgba(56, 189, 248, 0.08);
    }
    .symptom-top {
      display: flex;
      align-items: flex-start;
      gap: 10px;
      cursor: pointer;
    }
    .symptom-top input[type="checkbox"] {
      margin-top: 3px;
      width: 16px;
      height: 16px;
      accent-color: var(--primary);
      cursor: pointer;
    }
    .symptom-q { font-size: 0.89rem; line-height: 1.38; font-weight: 500; }
    .symptom-meta {
      margin-top: 4px;
      display: flex;
      gap: 6px;
      flex-wrap: wrap;
      align-items: center;
    }
    .code-tag {
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.72rem;
      color: var(--muted);
      background: rgba(148, 163, 184, 0.1);
      padding: 2px 6px;
      border-radius: 5px;
    }
    .badge {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 0.72rem;
      font-weight: 700;
    }
    .badge-an_toan { background: rgba(239, 68, 68, 0.2); color: #fca5a5; }
    .badge-dong_co { background: rgba(245, 158, 11, 0.2); color: #fcd34d; }
    .badge-nhien_lieu { background: rgba(16, 185, 129, 0.2); color: #6ee7b7; }
    .badge-truyen_dong { background: rgba(167, 139, 250, 0.2); color: #ddd6fe; }
    .badge-khoi_dong { background: rgba(56, 189, 248, 0.2); color: #7dd3fc; }
    .badge-dien { background: rgba(236, 72, 153, 0.2); color: #f9a8d4; }
    .badge-khan_cap { background: rgba(239, 68, 68, 0.22); color: #fca5a5; border: 1px solid rgba(239,68,68,0.45); }
    .badge-cao { background: rgba(249, 115, 22, 0.22); color: #fdba74; }
    .badge-trung_binh { background: rgba(234, 179, 8, 0.2); color: #fde047; }
    .badge-thap { background: rgba(34, 197, 94, 0.2); color: #86efac; }

    .cf-controls {
      margin-top: 10px;
      padding-top: 10px;
      border-top: 1px dashed var(--border);
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .cf-slider-row {
      display: flex;
      align-items: center;
      gap: 10px;
      font-size: 0.8rem;
    }
    .cf-slider-row input[type="range"] { flex: 1; accent-color: var(--primary); }
    .cf-val {
      min-width: 48px;
      text-align: right;
      font-family: ui-monospace, monospace;
      font-weight: 700;
      color: var(--primary);
    }
    .cf-presets {
      display: flex;
      gap: 5px;
      flex-wrap: wrap;
    }
    .mini-btn {
      padding: 4px 8px;
      border-radius: 6px;
      border: 1px solid var(--border);
      background: var(--surface-2);
      color: var(--text);
      font-size: 0.74rem;
      cursor: pointer;
    }
    .mini-btn:hover { border-color: var(--primary); color: var(--primary); }
    .btn {
      padding: 10px 16px;
      border-radius: 9px;
      border: none;
      cursor: pointer;
      font-weight: 700;
      font-size: 0.9rem;
      transition: transform 0.1s ease, opacity 0.15s ease;
    }
    .btn:active { transform: scale(0.98); }
    .btn-primary { background: linear-gradient(135deg, var(--primary), #60a5fa); color: #0b1120; }
    .btn-secondary { background: var(--surface-2); color: var(--text); border: 1px solid var(--border); }
    .btn-danger { background: rgba(239, 68, 68, 0.2); color: #fca5a5; border: 1px solid rgba(239, 68, 68, 0.45); }
    .action-bar {
      display: flex;
      gap: 10px;
      margin-top: 14px;
      flex-wrap: wrap;
      align-items: center;
    }
    .selected-chips {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin-bottom: 12px;
    }
    .chip {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 4px 9px;
      border-radius: 999px;
      background: rgba(56, 189, 248, 0.15);
      border: 1px solid rgba(56, 189, 248, 0.35);
      font-size: 0.78rem;
    }
    .chip button {
      background: none;
      border: none;
      color: #fca5a5;
      cursor: pointer;
      font-weight: 800;
      padding: 0 2px;
    }

    .hard-alert-banner {
      background: linear-gradient(135deg, rgba(239, 68, 68, 0.25), rgba(185, 28, 28, 0.32));
      border: 1.5px solid #ef4444;
      border-radius: 12px;
      padding: 14px 16px;
      margin-bottom: 16px;
    }
    .hard-alert-banner h3 {
      margin: 0 0 6px;
      color: #fecaca;
      font-size: 1rem;
    }
    .diag-card {
      border: 1px solid var(--border);
      background: rgba(15, 23, 42, 0.65);
      border-radius: 11px;
      padding: 14px;
      margin-bottom: 12px;
    }
    .diag-card.top {
      border-color: var(--primary);
      box-shadow: 0 0 0 1px rgba(56, 189, 248, 0.25);
    }
    .diag-card.hard {
      border-color: var(--danger);
      background: rgba(239, 68, 68, 0.08);
    }
    .diag-head {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 10px;
      margin-bottom: 8px;
    }
    .diag-name { font-size: 1rem; font-weight: 700; margin: 0; }
    .cf-bar-wrap {
      background: #0f172a;
      height: 8px;
      border-radius: 999px;
      overflow: hidden;
      margin: 8px 0;
    }
    .cf-bar {
      height: 100%;
      background: linear-gradient(90deg, var(--primary), var(--ok));
      border-radius: 999px;
    }
    .diag-card.hard .cf-bar { background: linear-gradient(90deg, #f97316, #ef4444); }
    .remedy-box {
      background: rgba(34, 197, 94, 0.09);
      border-left: 3px solid var(--ok);
      padding: 9px 11px;
      border-radius: 6px;
      font-size: 0.86rem;
      line-height: 1.45;
      margin-top: 8px;
    }
    .backward-box {
      border: 1px solid rgba(167, 139, 250, 0.4);
      background: rgba(167, 139, 250, 0.08);
      border-radius: 11px;
      padding: 14px;
      margin-top: 14px;
    }
    .backward-item {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      padding: 8px 0;
      border-bottom: 1px dashed rgba(148, 163, 184, 0.25);
      flex-wrap: wrap;
    }
    .backward-item:last-child { border-bottom: none; }
    details {
      margin-top: 10px;
      background: rgba(15, 23, 42, 0.6);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 8px 10px;
      font-size: 0.82rem;
    }
    details summary { cursor: pointer; font-weight: 600; color: var(--primary); }
    .trace-item {
      margin-top: 6px;
      padding: 6px 8px;
      border-radius: 6px;
      background: rgba(30, 41, 59, 0.8);
      font-family: ui-monospace, monospace;
      font-size: 0.76rem;
      line-height: 1.5;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 0.84rem;
    }
    th, td {
      padding: 9px 10px;
      border-bottom: 1px solid var(--border);
      text-align: left;
      vertical-align: top;
    }
    th { color: var(--muted); font-weight: 700; font-size: 0.78rem; text-transform: uppercase; }
    .status-pass { color: #4ade80; font-weight: 800; }
    .status-fail { color: #f87171; font-weight: 800; }
    .stats-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
      gap: 12px;
      margin-bottom: 16px;
    }
    .stat-box {
      background: var(--surface-2);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 12px 14px;
    }
    .stat-box .num { font-size: 1.5rem; font-weight: 800; color: var(--primary); }
    .stat-box .lbl { font-size: 0.78rem; color: var(--muted); margin-top: 2px; }
    .empty-state {
      text-align: center;
      padding: 36px 16px;
      color: var(--muted);
      font-size: 0.92rem;
      line-height: 1.6;
    }
  </style>
</head>
<body>
  <header>
    <div class="header-inner">
      <div class="brand">
        <div class="brand-icon">ES</div>
        <div>
          <h1>Hệ Chuyên Gia Chẩn Đoán Sự Cố Xe Máy</h1>
          <p>Đề tài 9 • Stanford CF (MYCIN) + Suy diễn Tiến &amp; Lùi (DFS) • TV2 + TV3</p>
        </div>
      </div>
      <div id="kb-health" class="kb-pill">Đang tải cơ sở tri thức...</div>
      <nav class="tabs">
        <button class="tab-btn active" data-tab="diagnose">Chẩn đoán</button>
        <button class="tab-btn" data-tab="benchmark">Kiểm thử Alpha &amp; Beta (25 ca)</button>
        <button class="tab-btn" data-tab="kb">Cơ sở Tri thức (54 luật)</button>
      </nav>
    </div>
  </header>

  <main>
    <!-- TAB 1: DIAGNOSIS -->
    <section id="tab-diagnose" class="tab-panel active">
      <div class="grid-2">
        <!-- LEFT: INPUT SYMPTOMS -->
        <div class="card">
          <div class="card-header">
            <h2 class="card-title">1. Chọn dòng xe &amp; Triệu chứng quan sát</h2>
            <span id="selected-count" class="code-tag">0 triệu chứng đã chọn</span>
          </div>

          <div class="vehicle-switch">
            <button class="vehicle-btn active" data-vehicle="xe_tay_ga" onclick="setVehicle('xe_tay_ga')">
              <strong>Xe tay ga (xe_tay_ga)</strong>
              <span>Nồi CVT, dây curoa, bi nồi, Smartkey, chân chống điện</span>
            </button>
            <button class="vehicle-btn" data-vehicle="xe_so" onclick="setVehicle('xe_so')">
              <strong>Xe số / Côn tay (xe_so)</strong>
              <span>Sên tải, lá bố nồi, hộp số, côn tay, cần đạp chân</span>
            </button>
          </div>

          <div class="selected-chips" id="selected-chips"></div>

          <div class="search-row">
            <input type="text" id="symptom-search" placeholder="Tìm nhanh triệu chứng (vd: rung đầu, khói trắng, đề, mất phanh...)" oninput="renderSymptoms()" />
          </div>

          <div class="cat-pills" id="cat-pills"></div>
          <div class="symptom-list" id="symptom-list"></div>

          <div class="action-bar">
            <button class="btn btn-primary" onclick="runDiagnosis()">Chẩn đoán ngay</button>
            <button class="btn btn-secondary" onclick="clearSelection()">Xóa hết</button>
            <button class="btn btn-secondary" onclick="loadQuickDemo('ALPHA_01')">Mẫu: Rung đầu tay ga</button>
            <button class="btn btn-secondary" onclick="loadQuickDemo('BETA_01')">Mẫu: Thiếu dữ liệu (CF thấp)</button>
            <button class="btn btn-danger" onclick="loadQuickDemo('ALPHA_12')">Mẫu: Cảnh báo Hard Rule</button>
          </div>
        </div>

        <!-- RIGHT: RESULTS & BACKWARD CHAINING -->
        <div class="card">
          <div class="card-header">
            <h2 class="card-title">2. Kết quả Chẩn đoán &amp; Suy diễn lùi</h2>
            <span id="iter-badge" class="code-tag">Sẵn sàng</span>
          </div>
          <div id="diagnosis-output">
            <div class="empty-state">
              Chọn dòng xe và tick các triệu chứng ở cột bên trái (hoặc bấm nút <strong>Mẫu</strong> bên dưới), sau đó nhấn <strong>Chẩn đoán ngay</strong>.<br /><br />
              Hệ thống sẽ chạy <strong>Suy diễn tiến Stanford CF (MYCIN)</strong> qua cả 2 bộ tri thức TV2 + TV3 và tự động chạy <strong>Suy diễn lùi (DFS)</strong> để gợi ý câu hỏi còn thiếu.
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- TAB 2: BENCHMARK -->
    <section id="tab-benchmark" class="tab-panel">
      <div class="card">
        <div class="card-header">
          <h2 class="card-title">Bộ Kiểm thử Chuẩn hóa (15 Alpha-Test TV2 + 10 Beta-Test TV3)</h2>
          <button class="btn btn-primary" onclick="runBenchmarkUI()">Chạy lại toàn bộ 25 kịch bản</button>
        </div>
        <div class="stats-grid" id="bench-stats"></div>
        <div style="overflow-x:auto">
          <table>
            <thead>
              <tr>
                <th>Mã ca</th>
                <th>Loại xe</th>
                <th>Mô tả kịch bản</th>
                <th>Kết quả kỳ vọng vs Thực tế</th>
                <th>CF</th>
                <th>Hard Alert</th>
                <th>Trạng thái</th>
                <th>Thử nghiệm</th>
              </tr>
            </thead>
            <tbody id="bench-tbody"></tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- TAB 3: KNOWLEDGE BASE & VALIDATOR -->
    <section id="tab-kb" class="tab-panel">
      <div class="card">
        <div class="card-header">
          <h2 class="card-title">Cơ sở Tri thức hợp nhất &amp; Kiểm chuẩn (`kb_validator.py`)</h2>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <select id="kb-source-filter" onchange="renderKBTable()">
              <option value="all">Tất cả nguồn (TV2 + TV3)</option>
              <option value="TV2">Thành viên 2 (R2_01–R2_30)</option>
              <option value="TV3">Thành viên 3 (R3_01–R3_24)</option>
            </select>
            <select id="kb-type-filter" onchange="renderKBTable()">
              <option value="all">Mọi loại luật</option>
              <option value="hard">Chỉ Hard Rules</option>
              <option value="tier1">Luật tầng 1 (trung gian)</option>
              <option value="tier2">Luật 2 tầng</option>
            </select>
            <input type="text" id="kb-search" placeholder="Lọc mã luật / tên lỗi..." oninput="renderKBTable()" />
          </div>
        </div>
        <div class="stats-grid" id="kb-stats"></div>
        <div id="kb-validator-box" style="margin-bottom:14px"></div>
        <div style="overflow-x:auto">
          <table>
            <thead>
              <tr>
                <th>Mã luật</th>
                <th>Xe</th>
                <th>Điều kiện (IF)</th>
                <th>Kết luận (THEN)</th>
                <th>CF</th>
                <th>Mức độ</th>
              </tr>
            </thead>
            <tbody id="kb-tbody"></tbody>
          </table>
        </div>
      </div>
    </section>
  </main>

  <script>
    const CATEGORY_LABELS = {
      all: "Tất cả",
      an_toan: "An toàn (Khẩn cấp)",
      khoi_dong: "Khởi động",
      dien: "Điện & Đánh lửa",
      dong_co: "Động cơ",
      nhien_lieu: "Nhiên liệu",
      truyen_dong: "Truyền động"
    };
    const URGENCY_LABELS = {
      khan_cap: "KHẨN CẤP",
      cao: "Cao",
      trung_binh: "Trung bình",
      thap: "Thấp"
    };

    let STATE = {
      symptoms: {},
      rules: [],
      alphaTests: [],
      betaTests: [],
      validationErrors: [],
      vehicleType: "xe_tay_ga",
      activeCategory: "all",
      selectedFacts: {}
    };

    document.querySelectorAll(".tab-btn").forEach(btn => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
        document.querySelectorAll(".tab-panel").forEach(p => p.classList.remove("active"));
        btn.classList.add("active");
        document.getElementById("tab-" + btn.dataset.tab).classList.add("active");
        if (btn.dataset.tab === "benchmark") runBenchmarkUI();
        if (btn.dataset.tab === "kb") renderKBTable();
      });
    });

    async function init() {
      const res = await fetch("/api/meta");
      const data = await res.json();
      STATE.symptoms = data.symptoms;
      STATE.rules = data.rules;
      STATE.alphaTests = data.alpha_tests;
      STATE.betaTests = data.beta_tests;
      STATE.validationErrors = data.validation_errors;

      const healthEl = document.getElementById("kb-health");
      if (STATE.validationErrors.length === 0) {
        healthEl.textContent = `${STATE.rules.length} luật • ${Object.keys(STATE.symptoms).length} triệu chứng • Kiểm chuẩn: 0 lỗi`;
      } else {
        healthEl.classList.add("error");
        healthEl.textContent = `Cảnh báo: ${STATE.validationErrors.length} lỗi kiểm chuẩn`;
      }

      renderCategoryPills();
      renderSymptoms();
      renderKBStats();
      renderKBTable();
    }

    function setVehicle(vtype) {
      STATE.vehicleType = vtype;
      document.querySelectorAll(".vehicle-btn").forEach(b => {
        b.classList.toggle("active", b.dataset.vehicle === vtype);
      });
      // Remove selected symptoms incompatible with new vehicle type
      for (const code of Object.keys(STATE.selectedFacts)) {
        const meta = STATE.symptoms[code];
        if (meta && !meta.vehicle_type.includes(vtype)) {
          delete STATE.selectedFacts[code];
        }
      }
      renderSelectedChips();
      renderSymptoms();
      if (Object.keys(STATE.selectedFacts).length > 0) runDiagnosis();
    }

    function renderCategoryPills() {
      const container = document.getElementById("cat-pills");
      container.innerHTML = Object.entries(CATEGORY_LABELS).map(([k, label]) => `
        <button class="cat-pill ${STATE.activeCategory === k ? "active" : ""}" onclick="setCategory('${k}')">${label}</button>
      `).join("");
    }

    function setCategory(cat) {
      STATE.activeCategory = cat;
      renderCategoryPills();
      renderSymptoms();
    }

    function renderSelectedChips() {
      const entries = Object.entries(STATE.selectedFacts);
      document.getElementById("selected-count").textContent = `${entries.length} triệu chứng đã chọn`;
      const chips = document.getElementById("selected-chips");
      if (entries.length === 0) {
        chips.innerHTML = "";
        return;
      }
      chips.innerHTML = entries.map(([code, cf]) => `
        <span class="chip">
          <span>${code} (<strong>${cf}</strong>)</span>
          <button title="Bỏ chọn" onclick="removeFact('${code}')">&times;</button>
        </span>
      `).join("");
    }

    function toggleFact(code, checked) {
      if (checked) {
        if (!(code in STATE.selectedFacts)) STATE.selectedFacts[code] = 0.85;
      } else {
        delete STATE.selectedFacts[code];
      }
      renderSelectedChips();
      renderSymptoms();
    }

    function setFactCF(code, val) {
      STATE.selectedFacts[code] = parseFloat(val);
      const valEl = document.getElementById("cf-val-" + CSS.escape(code));
      if (valEl) valEl.textContent = parseFloat(val).toFixed(2);
      const sliderEl = document.getElementById("cf-range-" + CSS.escape(code));
      if (sliderEl) sliderEl.value = val;
      renderSelectedChips();
    }

    function removeFact(code) {
      delete STATE.selectedFacts[code];
      renderSelectedChips();
      renderSymptoms();
      if (Object.keys(STATE.selectedFacts).length > 0) runDiagnosis();
    }

    function clearSelection() {
      STATE.selectedFacts = {};
      renderSelectedChips();
      renderSymptoms();
      document.getElementById("iter-badge").textContent = "Sẵn sàng";
      document.getElementById("diagnosis-output").innerHTML = `
        <div class="empty-state">Đã xóa danh sách triệu chứng. Hãy chọn triệu chứng mới và bấm <strong>Chẩn đoán ngay</strong>.</div>
      `;
    }

    function renderSymptoms() {
      const query = document.getElementById("symptom-search").value.trim().toLowerCase();
      const catOrder = ["an_toan", "khoi_dong", "dien", "dong_co", "nhien_lieu", "truyen_dong"];
      const items = Object.entries(STATE.symptoms)
        .filter(([code, meta]) => {
          if (!meta.vehicle_type.includes(STATE.vehicleType)) return false;
          if (STATE.activeCategory !== "all" && meta.category !== STATE.activeCategory) return false;
          if (query && !meta.question.toLowerCase().includes(query) && !code.toLowerCase().includes(query)) return false;
          return true;
        })
        .sort((a, b) => catOrder.indexOf(a[1].category) - catOrder.indexOf(b[1].category));

      const listEl = document.getElementById("symptom-list");
      if (items.length === 0) {
        listEl.innerHTML = `<div class="empty-state">Không tìm thấy triệu chứng phù hợp.</div>`;
        return;
      }

      listEl.innerHTML = items.map(([code, meta]) => {
        const isSel = code in STATE.selectedFacts;
        const cfVal = isSel ? STATE.selectedFacts[code] : 0.85;
        return `
          <div class="symptom-item ${isSel ? "selected" : ""}">
            <label class="symptom-top">
              <input type="checkbox" ${isSel ? "checked" : ""} onchange="toggleFact('${code}', this.checked)" />
              <div style="flex:1">
                <div class="symptom-q">${meta.question}</div>
                <div class="symptom-meta">
                  <span class="badge badge-${meta.category}">${CATEGORY_LABELS[meta.category] || meta.category}</span>
                  <span class="code-tag">${code}</span>
                  <span class="code-tag">${meta.source}</span>
                </div>
              </div>
            </label>
            ${isSel ? `
              <div class="cf-controls">
                <div class="cf-slider-row">
                  <span>Độ chắc chắn CF:</span>
                  <input id="cf-range-${code}" type="range" min="-1" max="1" step="0.05" value="${cfVal}" oninput="setFactCF('${code}', this.value)" />
                  <span id="cf-val-${code}" class="cf-val">${cfVal.toFixed(2)}</span>
                </div>
                <div class="cf-presets">
                  <button class="mini-btn" onclick="setFactCF('${code}', 1.0)">Chắc chắn (1.0)</button>
                  <button class="mini-btn" onclick="setFactCF('${code}', 0.85)">Khá chắc (0.85)</button>
                  <button class="mini-btn" onclick="setFactCF('${code}', 0.5)">Có thể (0.5)</button>
                  <button class="mini-btn" onclick="setFactCF('${code}', -0.8)">Không có (-0.8)</button>
                </div>
              </div>
            ` : ""}
          </div>
        `;
      }).join("");
    }

    async function runDiagnosis() {
      if (Object.keys(STATE.selectedFacts).length === 0) {
        document.getElementById("diagnosis-output").innerHTML = `
          <div class="empty-state">Vui lòng chọn ít nhất 1 triệu chứng trước khi chẩn đoán.</div>
        `;
        return;
      }
      const res = await fetch("/api/diagnose", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          vehicle_type: STATE.vehicleType,
          facts: STATE.selectedFacts
        })
      });
      const data = await res.json();
      renderDiagnosisResult(data);
    }

    function answerBackward(code, cfVal) {
      STATE.selectedFacts[code] = cfVal;
      renderSelectedChips();
      renderSymptoms();
      runDiagnosis();
    }

    function renderDiagnosisResult(data) {
      document.getElementById("iter-badge").textContent =
        `Hội tụ sau ${data.iterations} vòng • ${data.fired_traces.length} luật kích hoạt`;

      let html = "";

      if (data.hard_alert && data.hard_alerts.length > 0) {
        html += `
          <div class="hard-alert-banner">
            <h3>⚠ CẢNH BÁO AN TOÀN KHẨN CẤP (HARD RULE)</h3>
            ${data.hard_alerts.map(a => `
              <div style="margin-top:6px">
                <strong>[${a.rule_id}] ${a.diagnosis_name}</strong> (CF = ${(a.cf * 100).toFixed(1)}%)
                <div style="font-size:0.86rem;margin-top:3px;color:#fee2e2">${a.remedy}</div>
              </div>
            `).join("")}
          </div>
        `;
      }

      if (data.diagnoses.length === 0) {
        html += `
          <div class="empty-state">
            Chưa đủ triệu chứng để kích hoạt kết luận nguyên nhân cụ thể.<br />
            Hãy trả lời thêm các câu hỏi gợi ý từ <strong>Suy diễn lùi (DFS)</strong> bên dưới.
          </div>
        `;
      } else {
        html += data.diagnoses.map((d, idx) => {
          const pct = Math.max(0, Math.min(100, d.cf * 100)).toFixed(1);
          return `
            <div class="diag-card ${idx === 0 ? "top" : ""} ${d.hard_rule ? "hard" : ""}">
              <div class="diag-head">
                <div>
                  <div class="diag-name">${idx === 0 ? "★ " : ""}${d.diagnosis_name}</div>
                  <div style="margin-top:4px;display:flex;gap:6px;flex-wrap:wrap;align-items:center">
                    <span class="badge badge-${d.urgency}">${URGENCY_LABELS[d.urgency] || d.urgency}</span>
                    ${d.hard_rule ? `<span class="badge badge-khan_cap">HARD RULE</span>` : ""}
                    <span class="code-tag">${d.code}</span>
                  </div>
                </div>
                <div style="text-align:right;white-space:nowrap">
                  <div style="font-size:1.25rem;font-weight:800;color:${d.hard_rule ? "#f87171" : "var(--primary)"}">${pct}%</div>
                  <div style="font-size:0.74rem;color:var(--muted)">CF = ${d.cf}</div>
                </div>
              </div>
              <div class="cf-bar-wrap"><div class="cf-bar" style="width:${pct}%"></div></div>
              <div class="remedy-box"><strong>Khuyến nghị xử lý:</strong> ${d.remedy}</div>
              <details>
                <summary>Xem chuỗi suy diễn &amp; phép tính CF (${d.fired_rules.length} luật)</summary>
                ${d.fired_rules.map(t => `
                  <div class="trace-item">
                    <strong>${t.rule_id}</strong> [${t.source}] (${t.logic}): CF_premise = ${t.premise_cf} × CF_rule = ${t.cf_rule} → <strong>${t.inferred_cf}</strong> (Tổng hợp: ${t.combined_cf})<br/>
                    Điều kiện: ${Object.entries(t.conditions).map(([k, v]) => `${k}=${v}`).join(", ")}
                  </div>
                `).join("")}
              </details>
            </div>
          `;
        }).join("");
      }

      if (data.intermediates && data.intermediates.length > 0) {
        html += `
          <details open>
            <summary>Kết luận trung gian 2 tầng đã suy ra (${data.intermediates.length})</summary>
            ${data.intermediates.map(m => `
              <div class="trace-item">
                <strong>${m.code}</strong> — ${m.name} (<strong>CF = ${m.cf}</strong>)
              </div>
            `).join("")}
          </details>
        `;
      }

      if (data.suggested_questions && data.suggested_questions.length > 0) {
        html += `
          <div class="backward-box">
            <div style="font-weight:700;margin-bottom:6px;color:#ddd6fe">
              Suy diễn lùi (DFS) — Triệu chứng còn thiếu nên kiểm tra thêm
            </div>
            ${data.suggested_questions.map(q => `
              <div class="backward-item">
                <div style="flex:1;min-width:200px">
                  <div style="font-size:0.86rem;font-weight:500">${q.question}</div>
                  <span class="code-tag">${q.code}</span>
                </div>
                <div style="display:flex;gap:5px">
                  <button class="mini-btn" onclick="answerBackward('${q.code}', 0.9)">Có (0.9)</button>
                  <button class="mini-btn" onclick="answerBackward('${q.code}', 0.5)">Hơi có (0.5)</button>
                  <button class="mini-btn" onclick="answerBackward('${q.code}', -0.8)">Không (-0.8)</button>
                </div>
              </div>
            `).join("")}
          </div>
        `;
      }

      document.getElementById("diagnosis-output").innerHTML = html;
    }

    function loadCaseIntoDiagnose(vehicleType, facts) {
      document.querySelector('[data-tab="diagnose"]').click();
      STATE.vehicleType = vehicleType;
      document.querySelectorAll(".vehicle-btn").forEach(b => {
        b.classList.toggle("active", b.dataset.vehicle === vehicleType);
      });
      STATE.selectedFacts = { ...facts };
      renderSelectedChips();
      renderSymptoms();
      runDiagnosis();
    }

    function loadQuickDemo(caseId) {
      const all = [...STATE.alphaTests, ...STATE.betaTests];
      const found = all.find(c => c.case_id === caseId);
      if (found) loadCaseIntoDiagnose(found.vehicle_type, found.facts);
    }

    async function runBenchmarkUI() {
      const res = await fetch("/api/benchmark");
      const data = await res.json();
      const alphaPass = data.alpha.filter(r => r.passed).length;
      const betaPass = data.beta.filter(r => r.passed).length;

      document.getElementById("bench-stats").innerHTML = `
        <div class="stat-box"><div class="num">${data.passed}/${data.total}</div><div class="lbl">Tổng kịch bản đạt (PASS)</div></div>
        <div class="stat-box"><div class="num">${alphaPass}/${data.alpha.length}</div><div class="lbl">Alpha-Test (TV2)</div></div>
        <div class="stat-box"><div class="num">${betaPass}/${data.beta.length}</div><div class="lbl">Beta-Test (TV3)</div></div>
        <div class="stat-box"><div class="num">${((data.passed / data.total) * 100).toFixed(0)}%</div><div class="lbl">Độ chính xác tích hợp</div></div>
      `;

      const rows = [...data.alpha, ...data.beta];
      document.getElementById("bench-tbody").innerHTML = rows.map(r => `
        <tr>
          <td><strong>${r.case_id}</strong></td>
          <td><span class="code-tag">${r.vehicle_type}</span></td>
          <td>${r.description}</td>
          <td>
            <div class="code-tag">${r.expected_top_diagnosis}</div>
            <div style="font-size:0.78rem;color:var(--muted);margin-top:3px">${r.actual_diagnosis_name || "(không có)"}</div>
          </td>
          <td><strong>${r.actual_cf}</strong></td>
          <td>${r.actual_hard_alert ? '<span class="badge badge-khan_cap">HARD</span>' : '<span class="code-tag">Không</span>'}</td>
          <td class="${r.passed ? "status-pass" : "status-fail"}">${r.passed ? "PASS" : "FAIL"}</td>
          <td><button class="mini-btn" onclick='loadCaseIntoDiagnose("${r.vehicle_type}", ${JSON.stringify(r.facts)})'>Nạp thử</button></td>
        </tr>
      `).join("");
    }

    function renderKBStats() {
      const hardCount = STATE.rules.filter(r => r.hard_rule).length;
      const intermTargets = new Set(STATE.rules.filter(r => r.then.startsWith("ket_luan_trung_gian.")).map(r => r.then));
      const tier2Count = STATE.rules.filter(r => [...r.if_all, ...r.if_any].some(c => intermTargets.has(c))).length;

      document.getElementById("kb-stats").innerHTML = `
        <div class="stat-box"><div class="num">${STATE.rules.length}</div><div class="lbl">Tổng số luật (TV2 + TV3)</div></div>
        <div class="stat-box"><div class="num">${Object.keys(STATE.symptoms).length}</div><div class="lbl">Tổng triệu chứng OAV</div></div>
        <div class="stat-box"><div class="num">${tier2Count}</div><div class="lbl">Luật suy diễn 2 tầng</div></div>
        <div class="stat-box"><div class="num">${hardCount}</div><div class="lbl">Hard Rules an toàn</div></div>
        <div class="stat-box"><div class="num" style="color:${STATE.validationErrors.length === 0 ? "#4ade80" : "#f87171"}">${STATE.validationErrors.length}</div><div class="lbl">Lỗi kiểm chuẩn (kb_validator)</div></div>
      `;

      const vbox = document.getElementById("kb-validator-box");
      if (STATE.validationErrors.length === 0) {
        vbox.innerHTML = `<div class="remedy-box"><strong>kb_validator.validate_kb():</strong> Hợp nhất <code>kb_engine_fuel.json</code> + <code>kb_electric_start.json</code> và 2 tệp triệu chứng hoàn tất — <strong>0 lỗi định dạng, 0 trùng rule_id, 0 điều kiện mồ côi, 0 chu trình vòng lặp</strong>.</div>`;
      } else {
        vbox.innerHTML = `<div class="hard-alert-banner">${STATE.validationErrors.join("<br/>")}</div>`;
      }
    }

    function renderKBTable() {
      const src = document.getElementById("kb-source-filter").value;
      const typ = document.getElementById("kb-type-filter").value;
      const q = document.getElementById("kb-search").value.trim().toLowerCase();
      const intermTargets = new Set(STATE.rules.filter(r => r.then.startsWith("ket_luan_trung_gian.")).map(r => r.then));

      const filtered = STATE.rules.filter(r => {
        if (src !== "all" && r.source !== src) return false;
        if (typ === "hard" && !r.hard_rule) return false;
        if (typ === "tier1" && !r.then.startsWith("ket_luan_trung_gian.")) return false;
        if (typ === "tier2" && ![...r.if_all, ...r.if_any].some(c => intermTargets.has(c))) return false;
        if (q && !r.rule_id.toLowerCase().includes(q) && !r.diagnosis_name.toLowerCase().includes(q) && !r.then.toLowerCase().includes(q)) return false;
        return true;
      });

      document.getElementById("kb-tbody").innerHTML = filtered.map(r => {
        const logic = r.if_all.length ? "AND" : "OR";
        const conds = r.if_all.length ? r.if_all : r.if_any;
        return `
          <tr>
            <td><strong>${r.rule_id}</strong> <span class="code-tag">${r.source}</span></td>
            <td>${r.vehicle_type.map(v => `<span class="code-tag">${v}</span>`).join(" ")}</td>
            <td>
              <span class="code-tag">${logic}</span>
              ${conds.map(c => `<div class="code-tag" style="margin-top:3px">${c}</div>`).join("")}
            </td>
            <td>
              <div style="font-weight:600">${r.diagnosis_name}</div>
              <div class="code-tag" style="margin-top:3px">${r.then}</div>
            </td>
            <td><strong>${r.cf_rule}</strong></td>
            <td>
              <span class="badge badge-${r.urgency}">${URGENCY_LABELS[r.urgency] || r.urgency}</span>
              ${r.hard_rule ? '<div style="margin-top:4px"><span class="badge badge-khan_cap">HARD</span></div>' : ""}
            </td>
          </tr>
        `;
      }).join("");
    }

    init();
  </script>
</body>
</html>
"""


class ExpertSystemHandler(BaseHTTPRequestHandler):
    """HTTP request handler serving the SPA frontend and JSON API endpoints."""

    system_data: dict[str, Any] = {}

    def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _send_html(self, html: str, status: int = HTTPStatus.OK) -> None:
        raw = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, format: str, *args: Any) -> None:
        sys.stderr.write(f"[ExpertSystem] {self.address_string()} - {format % args}\n")

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            self._send_html(HTML_PAGE)
        elif path == "/api/meta":
            self._send_json(self.system_data)
        elif path == "/api/benchmark":
            self._send_json(run_benchmark(self.system_data))
        else:
            self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path != "/api/diagnose":
            self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length).decode("utf-8")
            req = json.loads(body) if body else {}
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._send_json({"error": f"Invalid JSON: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            return

        vehicle_type = req.get("vehicle_type", "xe_tay_ga")
        facts = req.get("facts", {})
        if vehicle_type not in {"xe_so", "xe_tay_ga"} or not isinstance(facts, dict):
            self._send_json({"error": "Invalid vehicle_type or facts"}, status=HTTPStatus.BAD_REQUEST)
            return

        result = diagnose(
            vehicle_type=vehicle_type,
            input_facts=facts,
            rules=self.system_data["rules"],
            symptoms=self.system_data["symptoms"],
        )
        self._send_json(result)


class ReusableThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True


def run_server(host: str = "127.0.0.1", port: int = 8765) -> None:
    """Start the Expert System web server."""
    ExpertSystemHandler.system_data = load_system_data()
    data = ExpertSystemHandler.system_data
    print(
        f"He Chuyen Gia Chan Doan Xe May dang chay tai http://{host}:{port}\n"
        f"  - Tong so luat: {len(data['rules'])} (TV2 + TV3)\n"
        f"  - Tong trieu chung OAV: {len(data['symptoms'])}\n"
        f"  - Loi kiem chuan (kb_validator): {len(data['validation_errors'])}",
        flush=True,
    )
    server = ReusableThreadingHTTPServer((host, port), ExpertSystemHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDa dung may chu He Chuyen Gia.")
    finally:
        server.server_close()


if __name__ == "__main__":
    port_arg = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    run_server(port=port_arg)

