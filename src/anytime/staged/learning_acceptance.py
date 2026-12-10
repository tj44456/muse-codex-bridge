"""Pure finite candidate-evaluation gate; never grants permission or publishes.

Only the trusted host may derive the evidence checks used for real publication.
Passing caller-supplied booleans is a conditional calculation, not evidence that
the checks happened.  The existing host authority, provenance, resource, pause,
and publication controls must remain in force.
"""

SCHEMA = "learning-acceptance/v1"
MAX_TOTAL = 1_000_000_000
REQUIRED_CHECKS = (
    "trusted_targets", "isolated_candidate", "disjoint_evaluation", "same_cases",
    "retention", "constraints", "resources", "authority",
)
EQUATION = (
    "E_old=N-C_old; E_new=N-C_new; eligible iff valid finite inputs and "
    "every required evidence check is literally true and "
    "C_new-C_old>=minimum_gain and E_new<=maximum_errors"
)
SCOPE = (
    "Conditional finite evaluation only. Counts and evidence must be derived "
    "and independently checked by the trusted host on the same evaluation "
    "cases. An eligible result grants no authority, changes no weights, and "
    "does not prove biological equivalence, general intelligence, future "
    "performance, or safety beyond these checked cases. External callers "
    "cannot authorize publication by supplying true booleans."
)


def assess(*, total, old_correct, new_correct, minimum_gain=1,
           maximum_errors, checks):
    """Return a JSON-compatible, fail-closed assessment without any I/O.

    The count inputs must be built-in integers (not bool, float, NaN, or an
    int subclass). ``checks`` must be a built-in dictionary containing exactly
    REQUIRED_CHECKS; each value must be literally True. Missing, false, and
    unknown evidence all reject. A gain greater than the entire evaluation set
    remains an unmet requirement, never an automatically lowered threshold.
    """
    reasons = []
    normalized = {name: False for name in REQUIRED_CHECKS}

    if type(checks) is not dict:
        reasons.append("checks_must_be_a_plain_dict")
    elif any(type(key) is not str for key in checks):
        reasons.append("checks_keys_must_be_plain_strings")
    else:
        if set(checks) != set(REQUIRED_CHECKS):
            reasons.append("checks_keys_must_match_required_set")
        for name in REQUIRED_CHECKS:
            normalized[name] = checks.get(name) is True
    for name in REQUIRED_CHECKS:
        if not normalized[name]:
            reasons.append("check_not_verified:" + name)

    values = {
        "total": total, "old_correct": old_correct, "new_correct": new_correct,
        "minimum_gain": minimum_gain, "maximum_errors": maximum_errors,
    }
    valid = {name: type(value) is int for name, value in values.items()}
    for name in values:
        if not valid[name]:
            reasons.append(name + "_must_be_an_exact_integer")
    if valid["total"] and not 1 <= total <= MAX_TOTAL:
        valid["total"] = False
        reasons.append("total_out_of_bounds")
    if valid["minimum_gain"] and minimum_gain < 1:
        valid["minimum_gain"] = False
        reasons.append("minimum_gain_must_be_positive")
    if valid["total"]:
        for name in ("old_correct", "new_correct", "maximum_errors"):
            if valid[name] and not 0 <= values[name] <= total:
                valid[name] = False
                reasons.append(name + "_out_of_bounds")

    numeric_valid = all(valid.values())
    errors_before = errors_after = observed_gain = None
    if numeric_valid:
        errors_before = total - old_correct
        errors_after = total - new_correct
        observed_gain = new_correct - old_correct
        if observed_gain < minimum_gain:
            reasons.append("insufficient_gain")
        if errors_after > maximum_errors:
            reasons.append("candidate_errors_exceed_limit")

    # Do not echo invalid arbitrary objects, NaN/Infinity, or bool-as-counts.
    reported = {name: value if valid[name] else None for name, value in values.items()}
    return {
        "schema": SCHEMA,
        "eligible": not reasons,
        "reasons": reasons,
        **reported,
        "errors_before": errors_before,
        "errors_after": errors_after,
        "observed_gain": observed_gain,
        "checks": normalized,
        "equation": EQUATION,
        "scope": SCOPE,
        "grants_authority": False,
        "publishes_candidate": False,
    }
