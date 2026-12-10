"""Owner-controlled reciprocal task desk. No remote listener or shell execution."""
from __future__ import annotations
import argparse
import json
from pathlib import Path

HOME = Path(r'F:\ExecutionKiosk\Integrations\MutualCoordination')


def components(home=HOME):
    from exchange_core import Board
    from exchange_routes import ExistingRoutes
    routes = ExistingRoutes()
    return Board(home, validator=routes.validate, recipient=routes.recipient), routes


def read_json(path):
    from exchange_routes import read_json_file
    return read_json_file(Path(path))


def run(args):
    if args.command == 'resources':
        from vm_view import read_vm_resources
        return read_vm_resources()
    from exchange_core import default_policy
    board, routes = components(args.home)
    if args.command == 'initialize':
        return board.initialize(default_policy())
    if args.command == 'catalog':
        return routes.catalog()
    if args.command == 'status':
        return board.status()
    if args.command in {'pause', 'resume', 'revoke'}:
        return getattr(board, args.command)()
    if args.command == 'list':
        return board.list(limit=args.limit, participant=args.participant)
    if args.command == 'detail':
        return board.detail(args.id)
    if args.command == 'prepare':
        from exchange_routes import write_new_json
        packet = routes.build_packet(read_json(args.task), args.recipient, route=args.route,
            engine=args.engine, profile=args.profile, model=args.model)
        return write_new_json(args.out, packet)
    if args.command == 'propose':
        return board.propose(args.task_id, args.key, args.sender,
            read_json(args.packet), parent_id=args.parent)
    if args.command == 'tick':
        # Admission submits only to existing local durable queues. The existing
        # workers enforce their own current controls before actual execution.
        inspection = board.inspect(routes)
        dispatch = board.tick(routes)
        return {'inspection': inspection, 'dispatch': dispatch}
    raise ValueError('Unsupported operation')


def parser():
    value = argparse.ArgumentParser(description=__doc__)
    value.add_argument('--home', type=Path, default=HOME)
    sub = value.add_subparsers(dest='command', required=True)
    for name in ('initialize', 'catalog', 'status', 'pause', 'resume', 'revoke', 'tick', 'resources'):
        sub.add_parser(name)
    listing = sub.add_parser('list')
    listing.add_argument('--participant')
    listing.add_argument('--limit', type=int, default=30)
    detail = sub.add_parser('detail'); detail.add_argument('id')
    prep = sub.add_parser('prepare')
    prep.add_argument('--task', type=Path, required=True)
    prep.add_argument('--recipient', required=True)
    prep.add_argument('--route')
    prep.add_argument('--engine'); prep.add_argument('--profile'); prep.add_argument('--model')
    prep.add_argument('--out', type=Path, required=True)
    proposal = sub.add_parser('propose')
    proposal.add_argument('--task-id', required=True)
    proposal.add_argument('--key', required=True)
    proposal.add_argument('--sender', required=True)
    proposal.add_argument('--packet', type=Path, required=True)
    proposal.add_argument('--parent')
    return value


if __name__ == '__main__':
    try:
        print(json.dumps(run(parser().parse_args()), ensure_ascii=False, indent=2, allow_nan=False))
    except Exception as error:
        print(json.dumps({'ok': False, 'error_type': type(error).__name__, 'error': str(error)}, ensure_ascii=False))
        raise SystemExit(1)
