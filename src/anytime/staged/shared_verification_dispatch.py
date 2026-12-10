"""Pure additive dispatch. Old requests keep their original method and protocol."""
from __future__ import annotations

import shared_verification as previous
import supplement_calculations as supplement
import quantum_calculations as quantum
import learning_calculations as learning
import anytime_calculations as anytime

OPERATIONS = tuple(previous.OPERATIONS) + tuple(supplement.OPERATIONS) + tuple(quantum.OPERATIONS) + tuple(learning.OPERATIONS) + tuple(anytime.OPERATIONS)


def operations():
    return OPERATIONS


def selected(request):
    if type(request) is not dict:
        raise ValueError('Use a closed calculation request')
    operation = request.get('operation')
    if operation in previous.OPERATIONS:
        return previous
    if operation in supplement.OPERATIONS:
        return supplement
    if operation in quantum.OPERATIONS:
        return quantum
    if operation in learning.OPERATIONS:
        return learning
    if operation in anytime.OPERATIONS:
        return anytime
    raise ValueError('Use a fixed calculation operation from the installed catalog')


def validate_request(request):
    return selected(request).validate_request(request)


def analyze(request):
    return selected(request).analyze(request)


def protocol(request=None):
    if request is not None:
        return selected(request).protocol()
    return {'schema': 'execution-kiosk.shared-verification-catalog/v5',
            'version': 5, 'operations': list(OPERATIONS),
            'previous_protocol': previous.protocol(),
            'supplement_protocol': supplement.protocol(),
            'quantum_protocol': quantum.protocol(), 'quantum_operations': list(quantum.OPERATIONS),
            'learning_protocol': learning.protocol(), 'learning_operations': list(learning.OPERATIONS),
            'anytime_protocol': anytime.protocol(), 'anytime_operations': list(anytime.OPERATIONS),
            'scope': 'Sixteen closed finite calculations; each old receipt keeps its unchanged nested protocol.',
            'execution_authority': False, 'external_change_applied': False,
            'automatic_external_submission': False}


def examples():
    return previous.examples() + supplement.examples() + quantum.examples() + learning.examples() + anytime.examples()
