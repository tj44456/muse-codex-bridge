"""Headless controller checks. No real queue, service, browser or model calls."""
import copy
import json
from pathlib import Path
import unittest

import coordination_app as app
import coordination_packets as packets


class FakeBridge:
    def __init__(self):
        self.calls = []
        self.fail = False

    def _reply(self, action, packet):
        self.calls.append((action, packet["packet_sha256"]))
        if self.fail:
            raise RuntimeError("fixture unknown; preserve receipt")
        return {"status": "fixture_" + action, "packet_sha256": packet["packet_sha256"],
                "actual_model_response_observed": False, "maren_review_observed": False}

    def submit(self, packet):
        return self._reply("submit", packet)

    def inspect(self, packet):
        return self._reply("inspect", packet)

    def note(self, packet):
        return self._reply("note", packet)


class AppControllerTests(unittest.TestCase):
    def setUp(self):
        self.bridge = FakeBridge()
        self.factory_calls = 0
        def factory():
            self.factory_calls += 1
            return self.bridge
        self.controller = app.Controller(bridge_factory=factory)

    def prepare(self, route="viewer-openclaw", **options):
        return self.controller.prepare(packets.canonical(app.sample_task()), route, **options)

    def test_creation_and_preparation_do_not_create_bridge_or_submit(self):
        self.assertEqual(len(self.controller.routes), 9)
        packet = self.prepare()
        self.assertEqual(packet["status"], "prepared")
        self.assertEqual(self.factory_calls, 0)
        self.assertEqual(self.bridge.calls, [])
        self.assertIsNone(self.controller.receipt)

    def test_raw_task_load_is_not_preparation_or_submission(self):
        self.controller.load_value(app.sample_task())
        self.assertEqual(self.controller.task, app.sample_task())
        self.assertIsNone(self.controller.packet)
        self.assertEqual(self.factory_calls, 0)

    def test_prepared_load_verifies_and_preserves_exact_selection(self):
        packet = packets.prepare(app.sample_task(), "viewer-omega", engine="gemma_local", profile="female")
        self.controller.load_value(packet)
        self.assertEqual(self.controller.packet, packet)
        self.assertEqual(self.factory_calls, 0)

    def test_invalid_load_or_prepare_retains_previous_data(self):
        self.prepare()
        before = copy.deepcopy((self.controller.task, self.controller.packet, self.controller.receipt))
        for operation in (
            lambda: self.controller.load_value({"bad": "input"}),
            lambda: self.controller.prepare(b"{}", "viewer-openclaw"),
            lambda: self.controller.prepare(b" " * 65537, "viewer-openclaw"),
            lambda: self.controller.prepare(b'{"x":1,"x":2}', "viewer-openclaw"),
        ):
            with self.assertRaises(ValueError):
                operation()
            self.assertEqual((self.controller.task, self.controller.packet, self.controller.receipt), before)
        self.assertEqual(self.factory_calls, 0)

    def test_each_explicit_action_calls_only_its_named_method_once(self):
        packet = self.prepare()
        for action in ("submit", "inspect", "note"):
            result = self.controller.action(action)
            self.assertEqual(result["status"], "fixture_" + action)
        self.assertEqual(self.bridge.calls, [(name, packet["packet_sha256"]) for name in ("submit", "inspect", "note")])
        self.assertEqual(self.factory_calls, 1)

    def test_failed_action_retains_previous_receipt_without_retry(self):
        self.prepare()
        self.controller.action("inspect")
        before = copy.deepcopy((self.controller.packet, self.controller.receipt))
        self.bridge.fail = True
        with self.assertRaises(RuntimeError):
            self.controller.action("submit")
        self.assertEqual(len(self.bridge.calls), 2)
        self.assertEqual((self.controller.packet, self.controller.receipt), before)

    def test_unknown_action_or_missing_packet_does_not_construct_bridge(self):
        with self.assertRaises(ValueError):
            self.controller.action("submit")
        self.prepare()
        with self.assertRaises(ValueError):
            self.controller.action("external_send")
        self.assertEqual(self.factory_calls, 0)

    def test_changed_packet_is_not_sent_to_bridge(self):
        self.prepare()
        self.controller.packet["policy"]["approval_granted"] = True
        with self.assertRaises(ValueError):
            self.controller.action("submit")
        self.assertEqual(self.factory_calls, 0)

    def test_file_helpers_are_called_only_explicitly(self):
        read, written = [], []
        def reader(path):
            read.append(path)
            return app.sample_task()
        def writer(path, value):
            written.append((path, value))
            return {"saved": True}
        controller = app.Controller(reader=reader, writer=writer, bridge_factory=lambda: self.bridge)
        self.assertFalse(read or written)
        controller.load_file("local-task.json")
        self.assertEqual(read, [Path("local-task.json")])
        controller.prepare(packets.canonical(controller.task), "viewer-openclaw")
        self.assertEqual(controller.save("new-packet.json"), {"saved": True})
        self.assertEqual(written, [(Path("new-packet.json"), controller.packet)])
        self.assertEqual(self.bridge.calls, [])

    def test_save_failure_does_not_discard_prepared_packet(self):
        def reject(path, value):
            raise FileExistsError("preserved")
        self.controller.writer = reject
        packet = copy.deepcopy(self.prepare())
        with self.assertRaises(FileExistsError):
            self.controller.save("existing.json")
        self.assertEqual(self.controller.packet, packet)

    def test_full_valid_text_is_retained_without_truncation(self):
        task = app.sample_task()
        task["intent"] = "Plan locally. " + "x" * 5000
        packet = self.controller.prepare(packets.canonical(task), "viewer-openclaw")
        self.assertEqual(packet["task"]["intent"], task["intent"])
        self.assertIn(task["intent"], self.controller.display())

    def test_display_distinguishes_stages_and_actual_receipt(self):
        self.prepare()
        self.controller.action("inspect")
        text = self.controller.display()
        self.assertIn("ACTUAL LOCAL BRIDGE REPLY", text)
        self.assertIn("not completed work", text)
        self.assertIn("Maren review is unknown", text)
        self.assertIn("results/TASK-###-result.md", text)
        self.assertFalse(self.controller.receipt["actual_model_response_observed"])

    def test_all_recipient_choices_can_be_prepared_without_dispatch(self):
        for row in self.controller.routes:
            options = {"model": "Synthetic model label"} if row["id"].startswith("merlin-") else {}
            packet = self.prepare(row["id"], **options)
            self.assertEqual(packet["recipient"]["id"], row["id"])
        self.assertEqual(self.bridge.calls, [])
        self.assertEqual(self.factory_calls, 0)

    def test_self_check_is_headless_and_no_live_bridge(self):
        result = app.self_check()
        self.assertTrue(result["ok"])
        self.assertEqual(result["recipient_count"], 9)
        self.assertFalse(result["queue_called"])
        self.assertFalse(result["external_sent"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
