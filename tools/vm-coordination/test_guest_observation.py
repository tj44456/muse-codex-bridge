"""Isolated telemetry checks: no VM, queue, network, inference or configuration calls."""
import json
import subprocess
import unittest
from unittest.mock import Mock, patch

import guest_observation as guest


def reply(raw, code=0):
    return subprocess.CompletedProcess([], code, raw, b'')


def sample(**changes):
    value = {'total_kib': 32 * 1024 * 1024, 'available_kib': 24 * 1024 * 1024, 'logical_cpus': 8}
    value.update(changes)
    return json.dumps(value).encode()


class GuestObservationTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(subprocess, 'Popen', side_effect=AssertionError('No real subprocess')))

    def observe(self, raw=None, listing=None, **kwargs):
        runner = Mock(side_effect=[reply(listing if listing is not None else (guest.DISTRO + '\r\n').encode()),
                                   reply(raw if raw is not None else sample())])
        answer = guest.observe(runner=runner, clock=lambda: 1000, **kwargs)
        return answer, runner

    def test_valid_snapshot_exact_schema(self):
        value, runner = self.observe()
        self.assertEqual(value['status'], 'observed')
        self.assertEqual(value['snapshot'], {'total_mib': 32768, 'available_mib': 24576,
            'logical_cpus': 8, 'sampled_at': 1000, 'source': 'linux_proc_meminfo'})
        self.assertFalse(value['explicit_start_requested'])
        self.assertIn('Concurrent shutdown', value['caveat'])
        self.assertEqual([c.args[0] for c in runner.call_args_list], [guest.LIST_COMMAND, guest.PROBE_COMMAND])
        self.assertTrue(all(c.kwargs == {'timeout': 8, 'maximum': 8192} for c in runner.call_args_list))

    def test_stopped_never_probes(self):
        for text in ('', 'Other-Ubuntu\r\n', 'ExecutionKiosk-Ubuntu-copy\r\n'):
            with self.subTest(text=text):
                value, runner = self.observe(listing=text.encode())
                self.assertEqual(value['status'], 'not_running')
                self.assertIsNone(value['snapshot'])
                self.assertEqual(runner.call_count, 1)

    def test_utf16_running_list(self):
        for encoding in ('utf-16', 'utf-16-le', 'utf-8'):
            with self.subTest(encoding=encoding):
                value, _ = self.observe(listing=(guest.DISTRO + '\r\n').encode(encoding))
                self.assertEqual(value['status'], 'observed')

    def test_unreadable_failed_and_timeout_list(self):
        for item in (OSError('unreadable'), subprocess.TimeoutExpired([], 8), reply(b'', 1)):
            runner = Mock(side_effect=[item])
            value = guest.observe(runner=runner, clock=lambda: 1000)
            self.assertEqual(value['status'], 'unavailable')
            self.assertFalse(value['running_observed'])
            self.assertEqual(runner.call_count, 1)

    def test_failed_probe_is_not_retried(self):
        for item in (OSError('gone'), subprocess.TimeoutExpired([], 8), reply(b'', 1)):
            runner = Mock(side_effect=[reply(guest.DISTRO.encode()), item])
            value = guest.observe(runner=runner, clock=lambda: 1000)
            self.assertEqual(value['status'], 'unavailable')
            self.assertTrue(value['running_observed'])
            self.assertIsNone(value['snapshot'])
            self.assertEqual(runner.call_count, 2)

    def test_malformed_and_oversized_json(self):
        for raw in (b'{', b'{}', b'[]', b'\xff', b'NaN', b' '*8193,
                    b'{"total_kib":1,"total_kib":2,"available_kib":1,"logical_cpus":1}',
                    sample(extra=1), sample(total_kib=True), sample(available_kib=1.5)):
            with self.subTest(raw=raw[:80]):
                value, _ = self.observe(raw=raw)
                self.assertEqual(value['status'], 'unavailable')
                self.assertIsNone(value['snapshot'])

    def test_negative_excess_memory_and_cpu_rejected(self):
        for changes in ({'total_kib': -1}, {'available_kib': -1},
                        {'available_kib': 33*1024*1024}, {'total_kib': 4095*1024},
                        {'total_kib': guest.MAX_MEMORY_MIB*1024+1},
                        {'logical_cpus': 0}, {'logical_cpus': 4097}, {'logical_cpus': True}):
            with self.subTest(changes=changes):
                value, _ = self.observe(raw=sample(**changes))
                self.assertEqual(value['status'], 'unavailable')

    def test_malformed_ambiguous_and_large_list_never_probes(self):
        for raw in (b'x'*8193, b'\x00', (guest.DISTRO+'\n'+guest.DISTRO).encode(), b'Header\tError'):
            with self.subTest(raw=raw[:80]):
                value, runner = self.observe(listing=raw)
                self.assertEqual(value['status'], 'unavailable')
                self.assertEqual(runner.call_count, 1)

    def test_repeated_observation_has_only_fixed_reads_no_queue_calls(self):
        runner = Mock(side_effect=[reply(guest.DISTRO.encode()), reply(sample())]*3)
        for _ in range(3):
            self.assertEqual(guest.observe(runner=runner, clock=lambda:1000)['status'], 'observed')
        self.assertEqual([c.args[0] for c in runner.call_args_list], [guest.LIST_COMMAND, guest.PROBE_COMMAND]*3)

    def test_invalid_clock_and_injected_runner_contract_rejected(self):
        for clock in (float('inf'), -1, True):
            runner = Mock(side_effect=[reply(guest.DISTRO.encode()),reply(sample())])
            self.assertEqual(guest.observe(runner=runner,clock=lambda:clock)['status'], 'unavailable')
        value = guest.observe(runner=lambda *a, **k: reply('text'), clock=lambda:1000)
        self.assertEqual(value['status'], 'unavailable')

    def test_production_runner_rejects_any_other_command_before_launch(self):
        with self.assertRaises(ValueError):
            guest._run((guest.WSL, '--shutdown'), timeout=8, maximum=8192)


if __name__ == '__main__':
    unittest.main()
