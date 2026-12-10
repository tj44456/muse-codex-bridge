"""Pure bounded checkpoint scheduling. Importing this module performs no I/O."""
import math

SCHEMA = 'execution-kiosk.disposable-checkpoint/v1'
SOURCE = 'shared-verification-20261202:user-request:pause-resume'


def checkpoint_budget(cost_per_unit_ms, checkpoint_cost_ms,
                      expected_interrupt_interval_ms, max_lost_units):
    """Young's approximate interval, bounded by the requested loss allowance.

    Constant unit/checkpoint cost, a caller-supplied mean interruption interval,
    and uniform interruption within an interval are assumptions. This simple
    model excludes restart costs and correlated failures; it does not schedule
    a real job or promise a globally optimal interval.
    """
    values = (cost_per_unit_ms, checkpoint_cost_ms, expected_interrupt_interval_ms)
    if any(type(x) not in (int, float) or not math.isfinite(x)
           or not 0 < x <= 1_000_000_000 for x in values):
        raise ValueError('Checkpoint costs and interruption interval must be finite, positive, and <= 1e9 ms')
    if type(max_lost_units) is not int or not 1 <= max_lost_units <= 1_000_000:
        raise ValueError('max_lost_units must be an integer in 1..1000000')
    interval = math.sqrt(2 * checkpoint_cost_ms * expected_interrupt_interval_ms)
    # Compare before division so tiny positive finite costs cannot overflow
    # while calculating an already-capped unit count.
    units = (max_lost_units if interval >= cost_per_unit_ms * max_lost_units
             else max(1, math.floor(interval / cost_per_unit_ms)))
    modeled_interval = units * cost_per_unit_ms
    overhead = checkpoint_cost_ms / modeled_interval
    if not all(math.isfinite(x) and x > 0 for x in (interval, modeled_interval, overhead)):
        raise ValueError('Checkpoint assumptions cannot be represented by this bounded finite numeric model')
    return {'schema': SCHEMA, 'operation': 'checkpoint_schedule', 'status': 'computed',
        'source': SOURCE, 'checkpoint_after_units': units,
        'model_interval_ms': modeled_interval, 'young_interval_ms': interval,
        'expected_lost_units_model': units / 2,
        'modeled_checkpoint_overhead_fraction': overhead,
        'inputs': {'cost_per_unit_ms': cost_per_unit_ms, 'checkpoint_cost_ms': checkpoint_cost_ms,
                  'expected_interrupt_interval_ms': expected_interrupt_interval_ms,
                  'max_lost_units': max_lost_units},
        'assumptions': ['Constant unit and checkpoint costs; caller-supplied interruption interval.',
            'Uniform interruption within an interval; restart cost excluded. Young interval is an approximation, not a universal optimum.',
            'Loss bound concerns uncommitted work, not real-world side effects.'],
        'missing_measurements': ['Actual target unit cost, checkpoint cost, interruption distribution, and restart cost.'],
        'costs_measured_here': False, 'hardware_speed_claim': False,
        'execution_authority': False, 'applied_correctly': False}
