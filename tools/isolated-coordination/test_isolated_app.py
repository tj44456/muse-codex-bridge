"""Headless controller and withdrawn-window tests; no real work is queued."""
import copy
import importlib.util
import json
from pathlib import Path
import socket
import subprocess
import threading
import time
import unittest
from unittest.mock import Mock, patch

import isolated_app as app
import isolated_packets as packets


def task():
    return {"task_id": "TASK-010", "intent": "Calculate a supplied synthetic example.",
        "action": "calculator", "sources": [{"source_id": "fixture", "reference": "Synthetic local values", "sha256": None}],
        "acceptance_tests": ["Return a bound receipt without physical claims."],
        "calculation": {"operation": "molecule_count", "question": "Synthetic water count.",
            "volume": {"value": 1, "lower": 1, "upper": 1, "unit": "mL"},
            "density": {"value": 1, "lower": 1, "upper": 1, "unit": "g/mL"},
            "molar_mass": {"value": 18, "lower": 18, "upper": 18, "unit": "g/mol"},
            "conditions": {"entity": "H2O molecules", "purity": "Assumed pure.", "temperature": "Assumed fixed.", "pressure": "Assumed fixed."},
            "provenance": {"origin": "synthetic", "description": "Test only."}}}


def prepared(controller, participant="owner-ai-components", route="viewer-openclaw"):
    return controller.prepare(packets.canonical(task()), participant,
        **({"route": route, "engine": "local_ai", "profile": "default"} if participant == "owner-ai-components" else {}))


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.bridge = Mock()
        self.bridge.submit.return_value = {"status": "queued", "project_id": 10}
        self.bridge.inspect.return_value = {"status": "unknown", "guest_execution_observed": False}
        self.factory = Mock(return_value=self.bridge)
        self.controller = app.Controller(bridge_factory=self.factory)

    def test_import_and_selfcheck_no_process_or_network(self):
        spec = importlib.util.spec_from_file_location("isolated_app_probe", app.__file__)
        probe = importlib.util.module_from_spec(spec)
        with patch.object(socket.socket, "connect", side_effect=AssertionError("No network")), \
             patch.object(subprocess, "run", side_effect=AssertionError("No subprocess")):
            spec.loader.exec_module(probe)
            result = probe.self_check()
        self.assertTrue(result["ok"])
        self.assertFalse(result["queue_called"])
        self.assertFalse(result["external_sent"])

    def test_load_prepare_does_not_create_bridge(self):
        self.controller.load_value(task())
        self.assertIsNone(self.controller.packet)
        packet = prepared(self.controller)
        self.controller.load_value(packet)
        self.factory.assert_not_called()
        self.assertEqual(self.controller.packet, packet)

    def test_dot_cannot_queue_or_grant_connection(self):
        packet = prepared(self.controller, "dot-chatgpt")
        self.assertFalse(packet["participant"]["connection_verified"])
        with self.assertRaisesRegex(ValueError, "handoff only"):
            self.controller.action("submit")
        self.factory.assert_not_called()

    def test_noncalculator_cannot_queue(self):
        self.controller.prepare(packets.canonical(app.sample_task()), "owner-ai-components", route="viewer-omega")
        with self.assertRaises(ValueError):
            self.controller.action("submit")
        self.factory.assert_not_called()

    def test_one_explicit_submit_then_inspect_no_replay(self):
        packet = prepared(self.controller)
        self.assertEqual(self.controller.action("submit")["status"], "queued")
        self.assertEqual(self.controller.action("inspect")["status"], "unknown")
        self.bridge.submit.assert_called_once_with(packet)
        self.bridge.inspect.assert_called_once_with(packet)
        self.factory.assert_called_once_with()

    def test_unsupported_action_rejected_before_bridge(self):
        prepared(self.controller)
        for action in ("note", "execute", "restart", "approve", "send"):
            with self.subTest(action=action), self.assertRaises(ValueError):
                self.controller.action(action)
        self.factory.assert_not_called()

    def test_failure_preserves_packet_and_receipt(self):
        packet = prepared(self.controller)
        receipt = self.controller.action("submit")
        self.bridge.inspect.side_effect = TimeoutError("unknown")
        with self.assertRaises(TimeoutError):
            self.controller.action("inspect")
        self.assertEqual(self.controller.packet, packet)
        self.assertEqual(self.controller.receipt, receipt)
        self.bridge.submit.assert_called_once()

    def test_bad_preparation_and_load_preserve_packet(self):
        packet = prepared(self.controller)
        with self.assertRaises(ValueError):
            self.controller.prepare(b'{"x":1,"x":2}', "dot-chatgpt")
        corrupted = copy.deepcopy(packet)
        corrupted["policy"]["approval_granted"] = True
        with self.assertRaises(ValueError):
            self.controller.load_value(corrupted)
        self.assertEqual(self.controller.packet, packet)
        self.factory.assert_not_called()

    def test_packet_mutation_rejected_before_action(self):
        prepared(self.controller)
        self.controller.packet["execution"]["host_input_allowed"] = True
        with self.assertRaises(ValueError):
            self.controller.action("submit")
        self.factory.assert_not_called()

    def test_save_and_load_use_explicit_local_helpers(self):
        writer = Mock(return_value={"saved": True})
        reader = Mock(return_value=task())
        controller = app.Controller(bridge_factory=self.factory, reader=reader, writer=writer)
        controller.load_file("example.json")
        reader.assert_called_once_with(Path("example.json"))
        packet = prepared(controller)
        self.assertEqual(controller.save("new.json"), {"saved": True})
        writer.assert_called_once_with(Path("new.json"), packet)
        self.factory.assert_not_called()

    def test_no_packet_actions_are_rejected(self):
        for action in ("submit", "inspect"):
            with self.assertRaises(ValueError):
                self.controller.action(action)
        with self.assertRaises(ValueError):
            self.controller.save("unused.json")
        self.factory.assert_not_called()

    def test_receipt_display_excludes_private_raw_details(self):
        prepared(self.controller)
        self.bridge.inspect.return_value = {"status": "response_received", "guest_execution_observed": True,
            "receipt": {"text": "DO_NOT_DISPLAY_RAW_PRIVATE_REQUEST"},
            "guest_evidence": {"status": "observed_guest_computation", "execution_environment": "ubuntu-wsl2",
                "report": {"question": "DO_NOT_DISPLAY_RAW_PRIVATE_REPORT"}, "independent_mathematics_checked_here": False}}
        self.controller.action("inspect")
        shown = self.controller.display()
        self.assertNotIn("DO_NOT_DISPLAY_RAW", shown)
        self.assertIn("ubuntu-wsl2", shown)
        self.assertIn('"independent_mathematics_checked_here": false', shown)

    def test_malformed_receipt_rejected_without_replacing_previous(self):
        prepared(self.controller)
        prior = self.controller.action("submit")
        for bad in (["not an object"], {"status": float("nan")}):
            self.bridge.inspect.return_value = bad
            with self.assertRaises(ValueError):
                self.controller.action("inspect")
            self.assertEqual(self.controller.receipt, prior)

    def test_large_deep_raw_receipt_not_copied_or_traversed(self):
        prepared(self.controller)
        deep = {"private": "PRIVATE_RAW_SOURCE" * 100000}
        for _ in range(2000):
            deep = {"nested": deep}
        raw = {"status": "response_received", "project_id": 20,
            "receipt": deep, "private_non_json_object": object(),
            "guest_execution_observed": True,
            "guest_evidence": {"status": "observed_guest_computation", "report": deep,
                "execution_environment": "ubuntu-wsl2", "language_model_used": False}}
        self.bridge.inspect.return_value = raw
        summary = self.controller.action("inspect")
        self.assertEqual(summary, {"status": "response_received", "project_id": 20,
            "guest_execution_observed": True, "guest_evidence": {
                "status": "observed_guest_computation", "execution_environment": "ubuntu-wsl2", "language_model_used": False}})
        self.assertEqual(self.controller.receipt, summary)
        self.assertNotIn("PRIVATE_RAW_SOURCE", self.controller.display())
        self.assertIs(raw["receipt"], deep)

    def test_selected_receipt_fields_require_bounded_scalars(self):
        prepared(self.controller)
        prior = self.controller.action("submit")
        for bad in ({}, {"status": {"private": "hidden"}}, {"status": "x" * 513},
                    {"status": "queued", "project_id": True},
                    {"status": "queued", "guest_execution_observed": "true"},
                    {"status": "done", "guest_evidence": []},
                    {"status": "done", "guest_evidence": {"status": "observed", "language_model_used": 0}}):
            with self.subTest(bad=bad):
                self.bridge.inspect.return_value = bad
                with self.assertRaises(ValueError):
                    self.controller.action("inspect")
                self.assertEqual(self.controller.receipt, prior)


class WithdrawnWindowTests(unittest.TestCase):
    """Real widget construction, hidden throughout; no desktop focus or live job."""
    def setUp(self):
        import tkinter as tk
        self.root = tk.Tk()
        self.root.withdraw()
        self.bridge = Mock()
        self.bridge.submit.return_value = {"status": "queued"}
        self.bridge.inspect.return_value = {"status": "not_submitted"}
        self.factory = Mock(return_value=self.bridge)
        self.controller = app.Controller(bridge_factory=self.factory)
        self.window = app.Window(self.root, self.controller)
        self.root.update()

    def tearDown(self):
        if self.root.winfo_exists():
            self.window.busy = False
            self.window.close()

    def test_open_and_select_never_submit(self):
        self.assertEqual(self.root.state(), "withdrawn")
        self.window.participant.set("owner-ai-components")
        self.window.route.set("viewer-omega")
        self.root.update()
        self.factory.assert_not_called()
        self.assertEqual(str(self.window.buttons["Queue guest calculation"]["state"]), "disabled")

    def test_dot_preparation_stays_local(self):
        self.window.prepare()
        self.assertIsNotNone(self.controller.packet)
        self.assertEqual(str(self.window.buttons["Queue guest calculation"]["state"]), "disabled")
        self.factory.assert_not_called()

    def test_dirty_selection_disables_existing_packet(self):
        self.window.prepare()
        self.window.participant.set("owner-ai-components")
        self.assertTrue(self.window.dirty)
        self.assertEqual(str(self.window.buttons["Inspect receipt"]["state"]), "disabled")
        self.window.action("inspect")
        self.factory.assert_not_called()

    def test_async_action_blocks_close_preserves_reply_and_no_retries(self):
        started, release = threading.Event(), threading.Event()
        def submit(_):
            started.set()
            if not release.wait(4):
                raise TimeoutError("Test release failed")
            return {"status": "queued", "project_id": 42}
        self.bridge.submit.side_effect = submit
        prepared(self.controller)
        self.window.participant.set("owner-ai-components")
        self.window.dirty = False
        self.window.action("submit")
        try:
            self.assertTrue(started.wait(2))
            self.assertFalse(self.window.close())
            self.assertTrue(self.root.winfo_exists())
            self.window.action("submit")
            self.bridge.submit.assert_called_once()
            self.assertEqual(str(self.window.editor["state"]), "disabled")
        finally:
            release.set()
        deadline = time.monotonic() + 3
        while self.window.busy and time.monotonic() < deadline:
            self.root.update()
            time.sleep(0.02)
        self.assertFalse(self.window.busy)
        self.assertEqual(self.controller.receipt["project_id"], 42)
        self.bridge.submit.assert_called_once()


if __name__ == "__main__":
    unittest.main()
