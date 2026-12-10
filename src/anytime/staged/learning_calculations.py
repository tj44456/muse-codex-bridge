"""Closed, offline learning arithmetic; no model changes or execution authority.

Source references and evidence flags are supplied claims, not host attestations.
Reuse the established pure verification and finite acceptance layers.
"""
from __future__ import annotations

from decimal import Decimal, localcontext
from fractions import Fraction
import json

import learning_acceptance as acceptance
import shared_verification as base
from scientific_pieces import source_references

SCHEMA = "execution-kiosk.learning-calculations/v1"
OPERATIONS = ("learning_candidate_gate", "bounded_gradient_update")
MAX_BYTES = base.MAX_BYTES
MAX_DIMENSIONS = 64
MAX_DENOMINATOR = 10**12
POLICY = (
    "Compute bounded finite learning arithmetic only. Evidence flags and source "
    "references are input claims, not independently observed host facts. "
    "Candidate eligibility does not authorize publication. A clipped projected "
    "gradient step does not establish a better model. No model weights, settings, "
    "permissions, jobs, paid services, or external systems are changed."
)


def operations():
    return OPERATIONS


def _n(value, label, **kwargs):
    result = base._number(value, label, **kwargs)
    if result.denominator > MAX_DENOMINATOR:
        raise ValueError(label + " exceeds denominator bound of 1e12")
    return result


def _origin(data):
    if data["input_origin"] not in ("synthetic_model", "provided_data"):
        raise ValueError("Use synthetic_model or provided_data; origin is not attested")
    base._text(data["measurement_notes"], 1500, "measurement notes")


def _validate_gate(data):
    base._fields(data, {"total", "old_correct", "new_correct", "minimum_gain",
                       "maximum_errors", "checks", "input_origin",
                       "measurement_notes"}, "learning candidate gate")
    _origin(data)
    total = base._integer(data["total"], 1, acceptance.MAX_TOTAL, "evaluation size")
    for name in ("old_correct", "new_correct", "maximum_errors"):
        base._integer(data[name], 0, total, name)
    base._integer(data["minimum_gain"], 1, acceptance.MAX_TOTAL, "minimum gain")
    base._fields(data["checks"], acceptance.REQUIRED_CHECKS, "evidence claims")
    for value in data["checks"].values():
        if value is not None and type(value) is not bool:
            raise ValueError("Evidence claims must be true, false, or null (unknown)")


def _vector(value, label):
    if type(value) is not list or not 1 <= len(value) <= MAX_DIMENSIONS:
        raise ValueError(label + " must have one through 64 values")
    return [_n(item, label) for item in value]


def _validate_gradient(data):
    base._fields(data, {"parameters", "gradient", "learning_rate", "gradient_clip",
                       "box_bound", "input_origin", "measurement_notes"},
                 "bounded gradient update")
    _origin(data)
    parameters = _vector(data["parameters"], "parameters")
    gradient = _vector(data["gradient"], "gradient")
    if len(parameters) != len(gradient):
        raise ValueError("Parameters and gradient must have the same dimension")
    for name in ("learning_rate", "gradient_clip", "box_bound"):
        _n(data[name], name, positive=True)


def validate_request(payload):
    base._fields(payload, {"operation", "source_refs", "assumptions", "data"},
                 "learning calculation request")
    if type(payload["operation"]) is not str or payload["operation"] not in OPERATIONS:
        raise ValueError("Choose a fixed learning calculation operation")
    try:
        raw = base.canonical(payload)
    except (ValueError, TypeError, RecursionError, UnicodeError) as error:
        raise ValueError("Use finite serializable JSON") from error
    if len(raw) > MAX_BYTES:
        raise ValueError("Learning calculation request exceeds 64 KiB")
    refs = source_references(payload["source_refs"])
    assumptions = base._texts(payload["assumptions"], 12, 500, "assumptions")
    {"learning_candidate_gate": _validate_gate,
     "bounded_gradient_update": _validate_gradient}[payload["operation"]](payload["data"])
    return {**json.loads(raw), "source_refs": refs, "assumptions": assumptions}


def _gate(data):
    result = acceptance.assess(**{name: data[name] for name in
        ("total", "old_correct", "new_correct", "minimum_gain", "maximum_errors", "checks")})
    # Independently state improvement as reduction in error count rather than
    # difference in correct counts. This checks arithmetic, never provenance.
    before = data["total"] - data["old_correct"]
    after = data["total"] - data["new_correct"]
    expected = (before-after >= data["minimum_gain"] and
                after <= data["maximum_errors"] and
                all(data["checks"][name] is True for name in acceptance.REQUIRED_CHECKS))
    verified = (result["eligible"] is expected and result["errors_before"] == before
                and result["errors_after"] == after and result["observed_gain"] == before-after)
    result.update({
        "decision": "conditionally_eligible" if result["eligible"] else "rejected_or_unverified",
        "independent_check_passed": verified,
        "independent_method": "correct-count gain versus independently recomputed error-count reduction",
        "evidence_is_claimed_not_attested": True,
        "count_truth_independently_verified": False,
        "candidate_model_verified": False,
        "model_update_applied": False,
    })
    return result, verified


def _decimal(value):
    return Decimal(value.numerator) / Decimal(value.denominator)


def _gradient(data):
    parameters = _vector(data["parameters"], "parameters")
    gradient = _vector(data["gradient"], "gradient")
    eta = _n(data["learning_rate"], "learning rate")
    clip = _n(data["gradient_clip"], "gradient clip")
    bound = _n(data["box_bound"], "box bound")
    norm = max(abs(item) for item in gradient)
    scale = min(Fraction(1), clip/norm) if norm else Fraction(1)
    clipped = [scale*item for item in gradient]
    raw = [theta-eta*g for theta, g in zip(parameters, clipped)]
    candidate = [min(bound, max(-bound, item)) for item in raw]

    # Independent integer cross products: establish the maximum, derive the
    # scale pair, expand subtraction, then select the projection branch.
    norm_checks = (any(abs(g.numerator)*norm.denominator == norm.numerator*g.denominator
                       for g in gradient) and
                   all(abs(g.numerator)*norm.denominator <= norm.numerator*g.denominator
                       for g in gradient))
    clipped_by_test = clip.numerator*norm.denominator < norm.numerator*clip.denominator
    sn, sd = ((clip.numerator*norm.denominator, clip.denominator*norm.numerator)
              if clipped_by_test else (1, 1))
    scale_check = scale.numerator*sd == sn*scale.denominator
    independent_coordinates = []
    for theta, grad, answer in zip(parameters, gradient, candidate):
        denominator = theta.denominator*eta.denominator*sd*grad.denominator
        numerator = (theta.numerator*eta.denominator*sd*grad.denominator
                     - eta.numerator*sn*grad.numerator*theta.denominator)
        if numerator*bound.denominator > bound.numerator*denominator:
            numerator, denominator = bound.numerator, bound.denominator
        elif numerator*bound.denominator < -bound.numerator*denominator:
            numerator, denominator = -bound.numerator, bound.denominator
        independent_coordinates.append(answer.numerator*denominator == numerator*answer.denominator)
    exact_checks = (norm_checks and scale_check and all(independent_coordinates)
                    and max(map(abs, clipped)) <= clip and all(abs(x) <= bound for x in candidate))

    # A different arithmetic implementation at explicit higher precision.
    # Decimal is approximate for repeating rational inputs; report tolerance.
    with localcontext() as context:
        context.prec = 120
        dp, dg = list(map(_decimal, parameters)), list(map(_decimal, gradient))
        de, dc, db = _decimal(eta), _decimal(clip), _decimal(bound)
        dn = max(map(abs, dg))
        ds = min(Decimal(1), dc/dn) if dn else Decimal(1)
        decimal_result = [min(db, max(-db, p-de*ds*g)) for p, g in zip(dp, dg)]
        differences = [abs(value-_decimal(exact)) for value, exact in zip(decimal_result, candidate)]
        maximum_difference = max(differences)
        decimal_check = maximum_difference <= Decimal("1e-80")
    verified = bool(exact_checks and decimal_check)
    return {
        "decision": "finite_proposed_step" if verified else "independent_check_failed",
        "equation": "g'=g*min(1,clip/||g||_infinity), with scale=1 at zero gradient; theta'=projection_[-B,B](theta-eta*g')",
        "norm": "infinity (largest absolute coordinate), not Euclidean/L2",
        "dimension": len(parameters),
        "gradient_norm": base._rational(norm),
        "gradient_scale": base._rational(scale),
        "clipped_gradient": [base._rational(x) for x in clipped],
        "unprojected_parameters": [base._rational(x) for x in raw],
        "proposed_parameters": [base._rational(x) for x in candidate],
        "gradient_was_clipped": scale < 1,
        "parameter_projection_used": candidate != raw,
        "initial_parameters_within_box": all(abs(x) <= bound for x in parameters),
        "proposed_parameters_within_box": all(abs(x) <= bound for x in candidate),
        "exact_integer_cross_product_check_passed": bool(exact_checks),
        "decimal_cross_check_passed": bool(decimal_check),
        "decimal_precision_digits": 120,
        "decimal_absolute_tolerance": "1e-80",
        "decimal_maximum_observed_difference": str(maximum_difference),
        "independent_check_passed": verified,
        "independent_method": "Fraction arithmetic versus integer cross products and 120-digit Decimal recomputation",
        "gradient_truth_verified": False,
        "loss_evaluated": False,
        "improvement_established": False,
        "model_update_applied": False,
    }, verified


def protocol(operation=None):
    if operation is not None and operation not in OPERATIONS:
        raise ValueError("Unknown learning calculation operation")
    return {
        "schema": SCHEMA, "version": 1, "operations": list(OPERATIONS),
        "request_fields": ["operation", "source_refs", "assumptions", "data"],
        "source_reference_schema": "scientific_pieces.source_references",
        "max_request_and_report_bytes": MAX_BYTES,
        "max_vector_dimensions": MAX_DIMENSIONS,
        "max_evaluation_count": acceptance.MAX_TOTAL,
        "gradient_numeric_bounds": {"absolute_input_maximum": 10**12,
            "input_denominator_maximum": MAX_DENOMINATOR,
            "decimal_source_characters": 64, "absolute_decimal_exponent_maximum": 18},
        "gradient_norm": "infinity",
        "required_evidence_claims": list(acceptance.REQUIRED_CHECKS),
        "policy": POLICY, "pure": True, "execution_authority": False,
        "production_models_changed": False, "paid_services_used": False,
    }


def analyze(payload):
    request = validate_request(payload)
    operation = request["operation"]
    result, verified = {"learning_candidate_gate": _gate,
                        "bounded_gradient_update": _gradient}[operation](request["data"])
    scope = ("Conditional eligibility arithmetic on supplied counts and evidence claims; the model and claims are not verified."
             if operation == "learning_candidate_gate" else
             "Finite clipped projected gradient arithmetic only; no improvement, correct gradient, or successful training is established.")
    report = {
        "schema": SCHEMA, "status": "bounded_calculation_report", "operation": operation,
        "state": "verified" if verified else "computed", "applied": False,
        "request_sha256": base.digest(request), "protocol_sha256": base.digest(protocol()),
        "source_refs": request["source_refs"], "assumptions": request["assumptions"],
        "input_origin": request["data"]["input_origin"],
        "measurement_notes": request["data"]["measurement_notes"], "result": result,
        "independent_evidence": {"scope": "Independent arithmetic checks of supplied finite inputs only.",
            "computational_check_passed": verified,
            "input_provenance_independently_verified": False,
            "evidence_claims_independently_verified": False},
        "states": {"proposed": True, "computed": True, "solved": verified,
                   "applied": False, "verified": verified},
        "solved_scope": scope if verified else "Arithmetic verification failed.",
        "verification_scope": scope if verified else "No independently verified result claimed.",
        "verified_scope": "Explicit computational subclaims only" if verified else "Not verified",
        "applied_correctly": False, "external_change_applied": False,
        "physical_outcome_established": False, "wish_achievement_established": False,
        "execution_authority": False, "automatic_external_submission": False,
        "production_models_changed": False,
        "limitations": [
            "References, checksums, labels, and evidence flags do not establish truth or permissions.",
            "A calculator result is not an observed model evaluation or live publication approval.",
            "A clipped projected gradient can increase loss; an independently tested acceptance gate is still required.",
            "This uses infinity-norm clipping; it is not the illustrative Euclidean/L2 clipping rule.",
            "No biological brain equivalence, general intelligence, universal solution, or indefinite safety is established.",
            "Applied-correctly requires observing the intended result in its target environment.",
        ],
    }
    if len(base.canonical(report)) > MAX_BYTES:
        raise ValueError("Learning calculation report exceeds 64 KiB")
    return report


def examples():
    source = {"source_id": "learning_equations_fixture", "source_sha256": "0"*64,
              "passage": "Synthetic bounded-learning arithmetic; placeholder hashes are not source attestation.",
              "excerpt_sha256": "0"*64}
    def wrap(operation, data):
        return {"operation": operation, "source_refs": [dict(source)],
                "assumptions": ["Synthetic exact inputs; source/evidence claims are not observed host evidence."],
                "data": {**data, "input_origin": "synthetic_model",
                         "measurement_notes": "Offline known-answer fixture; no actual model or weight update."}}
    return [
        wrap("learning_candidate_gate", {"total": 100, "old_correct": 60,
            "new_correct": 85, "minimum_gain": 1, "maximum_errors": 20,
            "checks": {key: True for key in acceptance.REQUIRED_CHECKS}}),
        wrap("learning_candidate_gate", {"total": 100, "old_correct": 60,
            "new_correct": 85, "minimum_gain": 1, "maximum_errors": 20,
            "checks": {key: (None if key == "authority" else True)
                       for key in acceptance.REQUIRED_CHECKS}}),
        wrap("bounded_gradient_update", {"parameters": [1, -1], "gradient": [3, 4],
            "learning_rate": "0.1", "gradient_clip": 2, "box_bound": 1}),
    ]
