"""Stanford Certainty Factor (CF) Engine — MYCIN model (Chapter 4).

Provides the 6 core certainty factor operations for uncertainty propagation,
evidence combination, logical connectives, and cycle convergence checking.
Uses only Python 3.10+ standard library features.
"""


def cf_and(cf_values: list[float]) -> float:
    """Compute CF for a conjunction (AND) of premises: min(cf_values)."""
    if not cf_values:
        return 0.0
    result = float(min(cf_values))
    return 0.0 if result == 0.0 else result


def cf_or(cf_values: list[float]) -> float:
    """Compute CF for a disjunction (OR) of premises: max(cf_values)."""
    if not cf_values:
        return 0.0
    result = float(max(cf_values))
    return 0.0 if result == 0.0 else result


def cf_not(cf_value: float) -> float:
    """Compute CF for negation (NOT): -cf_value."""
    if cf_value == 0.0:
        return 0.0
    return -float(cf_value)


def propagate_cf(cf_premise: float, cf_rule: float) -> float:
    """Propagate premise certainty through a rule's certainty factor.

    Fires only when cf_premise > 0; otherwise returns 0.0.
    Rounds the result to 4 decimal places.
    """
    if cf_premise <= 0.0:
        return 0.0
    result = round(float(cf_premise) * float(cf_rule), 4)
    return 0.0 if result == 0.0 else result


def combine_cf(cf1: float, cf2: float) -> float:
    """Combine two certainty factors supporting/opposing the same conclusion.

    Follows the Stanford MYCIN combination formula:
    - Both positive: cf1 + cf2 - cf1 * cf2
    - Both negative: cf1 + cf2 + cf1 * cf2
    - Opposite signs (or zero): (cf1 + cf2) / (1 - min(|cf1|, |cf2|))
      (returns 0.0 if denominator is 0).
    Rounds the result to 4 decimal places.
    """
    if cf1 > 0.0 and cf2 > 0.0:
        result = cf1 + cf2 - (cf1 * cf2)
    elif cf1 < 0.0 and cf2 < 0.0:
        result = cf1 + cf2 + (cf1 * cf2)
    else:
        denominator = 1.0 - min(abs(cf1), abs(cf2))
        if denominator == 0.0:
            return 0.0
        result = (cf1 + cf2) / denominator

    rounded = round(float(result), 4)
    return 0.0 if rounded == 0.0 else rounded


def is_converged(
    old_cf: float,
    new_cf: float,
    iteration: int,
    max_iter: int = 3,
    eps: float = 0.01,
) -> bool:
    """Check whether iterative CF propagation in a rule cycle has converged."""
    return abs(new_cf - old_cf) < eps or iteration >= max_iter
