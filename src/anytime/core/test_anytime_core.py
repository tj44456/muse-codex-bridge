import copy
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import anytime_core as core


class AnytimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "job.json"

    def run_saved(self, budget, **kwargs):
        return core.run_brightness(budget, checkpoint_path=self.path, **kwargs)

    def altered(self, change):
        state = core.evaluate_brightness(3)["checkpoint_state"]
        change(state["body"])
        state["sha256"] = core.digest(state["body"])
        return state

    def test_known_three_and_nine_checkpoints(self):
        expected = {
            3: ("1/2", "3/20", "3/40", "3/40"),
            9: ("383/640", "129/1280", "51/512", "3/2560"),
        }
        rows = {}
        for budget, values in expected.items():
            result = core.evaluate_brightness(budget)
            rows[budget] = result
            self.assertEqual(tuple(result[k] for k in ("best_gain", "best_error", "lower_bound", "certified_gap")), values)
            self.assertLessEqual(Fraction(result["lower_bound"]), Fraction(1, 10))
            self.assertGreaterEqual(Fraction(result["best_error"]), Fraction(1, 10))
        self.assertEqual(Fraction(rows[3]["certified_gap"]) / Fraction(rows[9]["certified_gap"]), 64)

    def test_independent_affine_envelope_optimum(self):
        result = core.independent_optimum()
        self.assertEqual((result["gain"], result["error"]), ("3/5", "1/10"))
        self.assertTrue(result["all_affine_slopes_at_most_lipschitz"])
        # Independent interval proof: at g<3/5 first error >1/10;
        # at g>3/5 second error >1/10. Verify representative rational points.
        for i in range(101):
            self.assertGreaterEqual(core.brightness_error(Fraction(i, 100)), Fraction(1, 10))

    def test_exact_tie_breaking_and_no_gain_step(self):
        previous = core.evaluate_brightness(3)
        current = core.evaluate_brightness(4, input_state=previous["checkpoint_state"])
        self.assertEqual(current["evaluated"][-1]["gain"], "17/40")
        self.assertEqual(current["new_evaluations"], 1)
        self.assertFalse(current["strict_best_error_improvement_this_call"])
        self.assertFalse(current["strict_gap_improvement_this_call"])

    def test_pure_state_resume_equals_uninterrupted(self):
        initial = core.evaluate_brightness(3)
        resumed = core.evaluate_brightness(9, input_state=initial["checkpoint_state"])
        continuous = core.evaluate_brightness(9)
        self.assertEqual(resumed["checkpoint_state"], continuous["checkpoint_state"])
        self.assertEqual(resumed["new_evaluations"], 6)

    def test_pure_entry_never_opens_a_file(self):
        with mock.patch("builtins.open", side_effect=AssertionError("file access")), mock.patch.object(Path, "open", side_effect=AssertionError("file access")):
            state = core.evaluate_brightness(3)["checkpoint_state"]
            result = core.evaluate_brightness(9, input_state=state)
            self.assertEqual(result["evaluation_count"], 9)

    def test_pure_entry_does_not_use_wall_clock(self):
        expected = core.evaluate_brightness(9)
        with mock.patch.object(core.time, "monotonic", side_effect=AssertionError("nondeterministic clock use")):
            self.assertEqual(core.evaluate_brightness(9), expected)

    def test_separate_process_checkpoint_restart(self):
        script = Path(core.__file__)
        command = [sys.executable, str(script), "run", "--evaluations", "3", "--checkpoint", str(self.path)]
        first = subprocess.run(command, capture_output=True, text=True, timeout=20, check=True)
        self.assertEqual(json.loads(first.stdout)["evaluation_count"], 3)
        command[4] = "9"
        second = subprocess.run(command, capture_output=True, text=True, timeout=20, check=True)
        result = json.loads(second.stdout)
        self.assertEqual(result["checkpoint_state"], core.evaluate_brightness(9)["checkpoint_state"])

    def test_duplicate_resume_has_no_new_work_or_file_write(self):
        first = self.run_saved(9)
        original = self.path.read_bytes()
        timestamp = self.path.stat().st_mtime_ns
        repeated = self.run_saved(9)
        self.assertEqual(repeated["new_evaluations"], 0)
        self.assertEqual(repeated["observation_count"], 0)
        self.assertEqual(repeated["checkpoint_state"], first["checkpoint_state"])
        self.assertFalse(repeated["strict_gap_improvement_this_call"])
        self.assertFalse(repeated["strict_best_error_improvement_this_call"])
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(self.path.stat().st_mtime_ns, timestamp)

    def test_smaller_replayed_budget_never_rewinds(self):
        self.run_saved(9)
        result = self.run_saved(3)
        self.assertEqual(result["evaluation_count"], 9)
        self.assertEqual(result["new_evaluations"], 0)
        self.assertEqual(result["stop_reason"], "target_already_exceeded_no_rewind")

    def test_stale_expected_revision_preserves_newer_work(self):
        self.run_saved(3, expected_revision=0)
        self.run_saved(9, expected_revision=3)
        original = self.path.read_bytes()
        with self.assertRaises(core.CheckpointConflict):
            self.run_saved(10, expected_revision=3)
        self.assertEqual(self.path.read_bytes(), original)

    def test_mismatched_job_is_rejected_unchanged(self):
        self.run_saved(3, job_key="first")
        original = self.path.read_bytes()
        with self.assertRaises(core.CheckpointConflict):
            self.run_saved(9, job_key="different")
        self.assertEqual(self.path.read_bytes(), original)

    def test_corrupt_file_is_not_overwritten(self):
        self.path.write_bytes(b'{"body": broken')
        with self.assertRaises(core.CalculationError):
            self.run_saved(9)
        self.assertEqual(self.path.read_bytes(), b'{"body": broken')

    def test_wrong_input_rejected_even_with_new_hash(self):
        state = self.altered(lambda body: body["input"].__setitem__("lipschitz", "2/1"))
        # Ensure the injected input did not mutate the module constant.
        with self.assertRaises(core.CheckpointConflict):
            core.evaluate_brightness(9, input_state=state)

    def test_wrong_score_rejected_even_with_new_hash(self):
        state = self.altered(lambda body: body["evaluated"][2].__setitem__("error", "1/100"))
        with self.assertRaises(core.CalculationError):
            core.evaluate_brightness(9, input_state=state)

    def test_wrong_gain_or_order_rejected_even_with_new_hash(self):
        state = self.altered(lambda body: body["evaluated"].reverse())
        with self.assertRaises(core.CalculationError):
            core.validate_state(state)

    def test_duplicate_evaluation_cannot_inflate_evidence(self):
        def inject(body):
            body["evaluated"].append(body["evaluated"][-1].copy())
            body["evaluation_count"] = body["revision"] = 4
        with self.assertRaises(core.CalculationError):
            core.evaluate_brightness(9, input_state=self.altered(inject))

    def test_noncanonical_fraction_rejected(self):
        state = self.altered(lambda body: body["evaluated"][2].__setitem__("gain", "2/4"))
        with self.assertRaises(core.CalculationError):
            core.validate_state(state)

    def test_extra_fields_and_bool_counts_rejected(self):
        for modifier in (lambda b: b.__setitem__("device_command", "anything"), lambda b: b.__setitem__("revision", True)):
            with self.subTest(modifier=modifier), self.assertRaises(core.CalculationError):
                core.validate_state(self.altered(modifier))

    def test_size_limit_and_duplicate_json_keys(self):
        self.path.write_bytes(b" " * (core.MAX_CHECKPOINT_BYTES + 1))
        with self.assertRaises(core.CalculationError):
            core.inspect_checkpoint(self.path)
        self.path.write_bytes(b'{"body":{},"body":{},"sha256":"x"}')
        with self.assertRaises(core.CalculationError):
            core.inspect_checkpoint(self.path)

    def test_atomic_commit_failure_retains_last_good_checkpoint(self):
        self.run_saved(3)
        original = self.path.read_bytes()
        with mock.patch.object(core.os, "replace", side_effect=OSError("simulated commit failure")):
            with self.assertRaises(OSError):
                self.run_saved(9)
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(core.inspect_checkpoint(self.path)["evaluation_count"], 3)
        self.assertFalse(list(self.path.parent.glob("*.pending-*.tmp")))
        self.assertEqual(self.run_saved(9)["evaluation_count"], 9)

    def test_checkpoint_saved_after_each_step(self):
        self.run_saved(3)
        original_save = core._atomic_save
        def fail_after_four(path, body, previous):
            if body["evaluation_count"] == 5:
                raise OSError("simulated power loss before fifth commit")
            return original_save(path, body, previous)
        with mock.patch.object(core, "_atomic_save", side_effect=fail_after_four):
            with self.assertRaises(OSError):
                self.run_saved(9)
        self.assertEqual(core.inspect_checkpoint(self.path)["evaluation_count"], 4)
        result = self.run_saved(9)
        self.assertEqual(result["new_evaluations"], 5)
        self.assertEqual(result["checkpoint_state"], core.evaluate_brightness(9)["checkpoint_state"])

    def test_busy_lock_refuses_without_mutation(self):
        self.run_saved(3)
        original = self.path.read_bytes()
        with core._lock(self.path):
            proc = subprocess.run([sys.executable, str(Path(core.__file__)), "run", "--evaluations", "9", "--checkpoint", str(self.path)], capture_output=True, text=True, timeout=20)
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(json.loads(proc.stdout)["error_type"], "CheckpointBusy")
        self.assertEqual(self.path.read_bytes(), original)

    def test_process_death_releases_os_lock_without_deleting_lock_file(self):
        self.run_saved(3)
        code = "import os,sys; from pathlib import Path; import anytime_core as c;\nwith c._lock(Path(sys.argv[1])): os._exit(7)"
        proc = subprocess.run([sys.executable, "-c", code, str(self.path)], cwd=str(Path(core.__file__).parent), capture_output=True, timeout=20)
        self.assertEqual(proc.returncode, 7)
        self.assertTrue(self.path.with_name(self.path.name + ".lock").exists())
        self.assertEqual(self.run_saved(9)["evaluation_count"], 9)

    def test_uncoordinated_external_change_is_not_overwritten(self):
        self.run_saved(3)
        previous = self.path.read_bytes()
        self.path.write_bytes(b"externally changed")
        with self.assertRaises(core.CheckpointConflict):
            core._atomic_save(self.path, core.evaluate_brightness(9)["checkpoint_state"]["body"], previous)
        self.assertEqual(self.path.read_bytes(), b"externally changed")

    def test_bounded_slice_can_continue_to_large_total(self):
        result = core.evaluate_brightness(40, max_new_evaluations=8)
        self.assertEqual(result["evaluation_count"], 8)
        self.assertEqual(result["stop_reason"], "slice_evaluation_budget")
        while result["evaluation_count"] < 40:
            result = core.evaluate_brightness(40, max_new_evaluations=8, input_state=result["checkpoint_state"])
            self.assertLessEqual(result["new_evaluations"], 8)
        self.assertLess(Fraction(result["certified_gap"]), Fraction(3, 2560))

    def test_tolerance_stops_on_certified_gap(self):
        result = core.evaluate_brightness(9, tolerance="0.075")
        self.assertEqual(result["evaluation_count"], 3)
        self.assertEqual(result["stop_reason"], "certified_tolerance")

    def test_time_budget_yields_without_uncommitted_step(self):
        self.run_saved(3)
        with mock.patch.object(core.time, "monotonic", side_effect=[0, 99]):
            result = self.run_saved(9)
        self.assertEqual(result["new_evaluations"], 0)
        self.assertEqual(result["stop_reason"], "slice_time_budget")

    def test_resource_and_type_rejections(self):
        bad = [{"max_evaluations": 129}, {"max_evaluations": True}, {"max_evaluations": 1},
               {"max_evaluations": 9, "max_new_evaluations": 100}, {"max_evaluations": 9, "tolerance": 0.1},
               {"max_evaluations": 9, "tolerance": "nan"}, {"max_evaluations": 9, "time_budget_seconds": float("nan")},
               {"max_evaluations": 9, "time_budget_seconds": 99}, {"max_evaluations": 9, "job_key": "../other"}]
        for request in bad:
            with self.subTest(request=request), self.assertRaises(core.CalculationError):
                core.run_brightness(**request)

    def test_inspection_does_not_claim_new_work_or_application(self):
        self.run_saved(9)
        original = self.path.read_bytes()
        report = core.inspect_checkpoint(self.path)
        self.assertEqual(report["new_evaluations"], 0)
        self.assertEqual(report["observation_count"], 0)
        self.assertEqual(report["application_status"], "not_applied_to_a_device")
        self.assertEqual(self.path.read_bytes(), original)


if __name__ == "__main__":
    unittest.main(verbosity=2)
