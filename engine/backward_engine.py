"""Backward Chaining Inference Engine (DFS) for Missing Symptom Discovery.

Traverses the rule graph backward from a target diagnosis/goal to collect
missing root symptoms to ask the user, with cycle detection via a visited set.
Uses only Python 3.10+ standard library features.
"""


def _matches_vehicle_type(rule: dict, vehicle_type: str) -> bool:
    """Return True if vehicle_type applies to the given rule."""
    rule_vtypes = rule.get("vehicle_type", [])
    if isinstance(rule_vtypes, (list, tuple, set)):
        return vehicle_type in rule_vtypes
    return vehicle_type == rule_vtypes


def get_missing_questions(
    goal: str,
    known_facts: dict[str, float],
    rules: list[dict],
    vehicle_type: str,
    _visited: set[str] | None = None,
) -> list[str]:
    """Find missing root symptoms needed to evaluate `goal` via DFS backward chaining.

    Args:
        goal: Target conclusion (e.g., "nguyen_nhan.dien=ac_quy_yeu_hoac_hong").
        known_facts: Dictionary mapping already-known OAV facts to their CF values.
        rules: List of rule dictionaries from the knowledge base.
        vehicle_type: Vehicle category (e.g., "xe_so" or "xe_tay_ga").
        _visited: Internal set tracking visited goals to prevent infinite recursion
            on cyclic rule dependencies.

    Returns:
        Ordered, deduplicated list of missing root symptom OAV keys.
    """
    visited = set() if _visited is None else _visited
    if goal in visited:
        return []
    visited.add(goal)

    intermediate_conclusions = {
        rule["then"] for rule in rules if isinstance(rule, dict) and "then" in rule
    }

    matching_rules = [
        rule
        for rule in rules
        if isinstance(rule, dict)
        and rule.get("then") == goal
        and _matches_vehicle_type(rule, vehicle_type)
    ]

    missing_questions: list[str] = []
    seen_questions: set[str] = set()

    for rule in matching_rules:
        conditions = list(rule.get("if_all", [])) + list(rule.get("if_any", []))
        for condition in conditions:
            if condition in known_facts:
                continue

            if condition in intermediate_conclusions:
                sub_questions = get_missing_questions(
                    condition,
                    known_facts,
                    rules,
                    vehicle_type,
                    visited,
                )
                for question in sub_questions:
                    if question not in seen_questions:
                        seen_questions.add(question)
                        missing_questions.append(question)
            else:
                if condition not in seen_questions:
                    seen_questions.add(condition)
                    missing_questions.append(condition)

    return missing_questions
