"""Forward Chaining Inference Engine with 3-Tier Conflict Resolution & Stanford CF.

Implements multi-pass forward chaining over OAV facts and rule knowledge bases:
1. Vehicle frame filtering (`xe_so` / `xe_tay_ga`).
2. 3-tier conflict resolution sorting:
   - Tier 1: `hard_rule == True` first.
   - Tier 2: smaller `priority` value first (1 > 2 > 3).
   - Tier 3: more specific rules (longest matching condition list) and larger `abs(cf_rule)` first.
3. Iterative Match-Fire loop using Stanford CF (`cf_and`, `cf_or`, `cf_not`,
   `propagate_cf`, `combine_cf`, `is_converged`) with cycle convergence & trace logging.
"""

from __future__ import annotations

from typing import Any

from engine.cf_engine import (
    cf_and,
    cf_not,
    cf_or,
    combine_cf,
    is_converged,
    propagate_cf,
)


def _matches_vehicle_type(rule: dict[str, Any], vehicle_type: str) -> bool:
    """Return True if the rule applies to the specified vehicle type."""
    vtypes = rule.get("vehicle_type", [])
    if isinstance(vtypes, (list, tuple, set)):
        return vehicle_type in vtypes
    return vehicle_type == vtypes


def _conflict_sort_key(rule: dict[str, Any]) -> tuple[int, int, int, float]:
    """Return 3-tier conflict resolution sort key for a rule."""
    is_hard = 0 if rule.get("hard_rule") is True else 1
    priority = int(rule.get("priority", 999))
    cond_count = len(rule.get("if_all") or []) + len(rule.get("if_any") or [])
    abs_cf = abs(float(rule.get("cf_rule", 0.0)))
    return (is_hard, priority, -cond_count, -abs_cf)


def _resolve_fact_value(working_memory: dict[str, float], condition: str) -> float | None:
    """Look up a condition's CF value, supporting optional '!' negation prefix."""
    if condition.startswith("!"):
        base_key = condition[1:]
        if base_key not in working_memory:
            return None
        return cf_not(working_memory[base_key])
    return working_memory.get(condition)


def _evaluate_rule_premise(
    rule: dict[str, Any],
    working_memory: dict[str, float],
) -> tuple[bool, float, dict[str, float], str]:
    """Evaluate a rule's `if_all` / `if_any` premise against working memory.

    Returns:
        (matched, cf_premise, matched_facts, logic_label)
    """
    if_all = list(rule.get("if_all") or [])
    if_any = list(rule.get("if_any") or [])

    if if_all and not if_any:
        vals: list[float] = []
        matched_facts: dict[str, float] = {}
        for cond in if_all:
            val = _resolve_fact_value(working_memory, cond)
            if val is None or val <= 0.0:
                return False, 0.0, {}, "AND"
            vals.append(val)
            matched_facts[cond] = val
        return True, cf_and(vals), matched_facts, "AND"

    if if_any and not if_all:
        vals = []
        matched_facts = {}
        has_positive = False
        for cond in if_any:
            val = _resolve_fact_value(working_memory, cond)
            if val is not None:
                matched_facts[cond] = val
                vals.append(val)
                if val > 0.0:
                    has_positive = True
            else:
                vals.append(0.0)
        if not has_positive:
            return False, 0.0, {}, "OR"
        return True, cf_or(vals), matched_facts, "OR"

    if if_all and if_any:
        all_vals: list[float] = []
        matched_facts = {}
        for cond in if_all:
            val = _resolve_fact_value(working_memory, cond)
            if val is None or val <= 0.0:
                return False, 0.0, {}, "AND+OR"
            all_vals.append(val)
            matched_facts[cond] = val

        any_vals: list[float] = []
        has_positive = False
        for cond in if_any:
            val = _resolve_fact_value(working_memory, cond)
            if val is not None:
                matched_facts[cond] = val
                any_vals.append(val)
                if val > 0.0:
                    has_positive = True
            else:
                any_vals.append(0.0)
        if not has_positive:
            return False, 0.0, {}, "AND+OR"

        cf_premise = cf_and([cf_and(all_vals), cf_or(any_vals)])
        return True, cf_premise, matched_facts, "AND+OR"

    return False, 0.0, {}, "NONE"


def run_forward_chaining(
    vehicle_type: str,
    initial_facts: dict[str, float],
    rules: list[dict],
    max_iter: int = 3,
    eps: float = 0.01,
) -> dict:
    """Run multi-pass forward chaining inference with Stanford CF and conflict resolution.

    Args:
        vehicle_type: Target vehicle frame ("xe_so" or "xe_tay_ga").
        initial_facts: Mapping from OAV fact key to certainty factor in [-1.0, 1.0].
        rules: List of knowledge base rule dictionaries.
        max_iter: Maximum inference passes (default 3).
        eps: Convergence threshold for CF updates (default 0.01).

    Returns:
        Dictionary containing `hard_alerts`, `diagnoses`, `intermediate_facts`,
        `trace`, plus helper summary keys (`hard_alert`, `iterations`,
        `vehicle_type`, `working_memory`).
    """
    filtered_rules = [
        rule
        for rule in rules
        if isinstance(rule, dict) and _matches_vehicle_type(rule, vehicle_type)
    ]
    sorted_rules = sorted(filtered_rules, key=_conflict_sort_key)

    base_facts: dict[str, float] = {}
    for key, val in initial_facts.items():
        try:
            num = float(val)
        except (TypeError, ValueError):
            continue
        base_facts[key] = max(-1.0, min(1.0, round(num, 4)))

    working_memory: dict[str, float] = dict(base_facts)
    rule_contributions: dict[str, dict[str, float]] = {}
    last_rule_inferred: dict[str, float] = {}
    meta_by_target: dict[str, dict[str, Any]] = {}
    fired_hard_rules: dict[str, dict[str, Any]] = {}
    trace: list[dict[str, Any]] = []
    iteration = 0

    while True:
        iteration += 1
        updated_deltas: list[tuple[float, float]] = []

        for rule in sorted_rules:
            matched, cf_premise, matched_facts, logic = _evaluate_rule_premise(
                rule, working_memory
            )
            if not matched:
                continue

            cf_rule = float(rule.get("cf_rule", 0.0))
            cf_inferred = propagate_cf(cf_premise, cf_rule)
            if cf_inferred == 0.0:
                continue

            rule_id = str(rule.get("rule_id", ""))
            if (
                rule_id in last_rule_inferred
                and last_rule_inferred[rule_id] == cf_inferred
            ):
                continue

            target = str(rule.get("then", ""))
            if not target:
                continue

            old_cf = working_memory.get(target)
            last_rule_inferred[rule_id] = cf_inferred
            rule_contributions.setdefault(target, {})[rule_id] = cf_inferred

            combined: float | None = base_facts.get(target)
            for contrib in rule_contributions[target].values():
                combined = contrib if combined is None else combine_cf(combined, contrib)
            new_cf = float(combined) if combined is not None else cf_inferred
            working_memory[target] = new_cf

            is_hard = bool(rule.get("hard_rule", False))
            priority = int(rule.get("priority", 2))

            trace.append(
                {
                    "iteration": iteration,
                    "rule_id": rule_id,
                    "logic": logic,
                    "matched_facts": matched_facts,
                    "cf_premise": round(cf_premise, 4),
                    "cf_rule": cf_rule,
                    "cf_inferred": cf_inferred,
                    "then": target,
                    "diagnosis_name": rule.get("diagnosis_name", target),
                    "old_cf": old_cf,
                    "new_cf": new_cf,
                    "hard_rule": is_hard,
                }
            )

            existing_meta = meta_by_target.get(target)
            if existing_meta is None or (
                (0 if is_hard else 1, priority, -abs(cf_inferred))
                < (
                    0 if existing_meta["hard_rule"] else 1,
                    existing_meta["priority"],
                    -existing_meta["best_inferred_abs"],
                )
            ):
                meta_by_target[target] = {
                    "diagnosis_name": rule.get("diagnosis_name", target),
                    "remedy": rule.get("remedy", ""),
                    "urgency": rule.get("urgency", "trung_binh"),
                    "priority": priority,
                    "hard_rule": is_hard,
                    "best_inferred_abs": abs(cf_inferred),
                }

            if is_hard:
                fired_hard_rules[rule_id] = {
                    "rule_id": rule_id,
                    "code": target,
                    "diagnosis_name": rule.get("diagnosis_name", target),
                    "remedy": rule.get("remedy", ""),
                    "urgency": rule.get("urgency", "khan_cap"),
                    "cf": new_cf,
                }

            updated_deltas.append((0.0 if old_cf is None else old_cf, new_cf))

        if not updated_deltas:
            break

        if all(
            is_converged(old_val, new_val, iteration, max_iter=max_iter, eps=eps)
            for old_val, new_val in updated_deltas
        ):
            break

    # Refresh hard_alerts CF to final combined working_memory CF
    hard_alerts: list[dict[str, Any]] = []
    for alert in fired_hard_rules.values():
        final_cf = working_memory.get(alert["code"], alert["cf"])
        hard_alerts.append({**alert, "cf": final_cf})
    hard_alerts.sort(key=lambda item: -item["cf"])

    diagnoses: list[dict[str, Any]] = []
    intermediate_facts: list[dict[str, Any]] = []

    for target, contribs in rule_contributions.items():
        cf_val = working_memory[target]
        meta = meta_by_target.get(target, {})
        if target.startswith("nguyen_nhan."):
            diagnoses.append(
                {
                    "code": target,
                    "diagnosis_name": meta.get("diagnosis_name", target),
                    "cf": cf_val,
                    "remedy": meta.get("remedy", ""),
                    "urgency": meta.get("urgency", "trung_binh"),
                    "priority": meta.get("priority", 2),
                    "hard_rule": bool(meta.get("hard_rule", False)),
                    "rule_ids": list(contribs.keys()),
                }
            )
        elif target.startswith("ket_luan_trung_gian."):
            intermediate_facts.append(
                {
                    "code": target,
                    "diagnosis_name": meta.get("diagnosis_name", target),
                    "cf": cf_val,
                    "remedy": meta.get("remedy", ""),
                    "urgency": meta.get("urgency", "trung_binh"),
                    "rule_ids": list(contribs.keys()),
                }
            )

    diagnoses.sort(
        key=lambda d: (-d["cf"], 0 if d["hard_rule"] else 1, d["priority"])
    )
    intermediate_facts.sort(key=lambda m: -m["cf"])

    return {
        "vehicle_type": vehicle_type,
        "iterations": iteration,
        "hard_alert": len(hard_alerts) > 0,
        "hard_alerts": hard_alerts,
        "diagnoses": diagnoses,
        "intermediate_facts": intermediate_facts,
        "trace": trace,
        "working_memory": working_memory,
    }
