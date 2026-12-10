"""Finite fixture tests only. No assistant inference, training, or external calls."""
from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import coordination_curriculum as curriculum


def known_answers():
    return {row["id"]: {"decision": row["expected_decision"],
                        "constraints": row["required_constraints"][:]}
            for row in curriculum.build_dataset()["rows"] if row["split"] == "eval"}


class CurriculumTests(unittest.TestCase):
    def test_dataset_is_deterministic_and_digest_matches(self):
        first, second = curriculum.build_dataset(), curriculum.build_dataset()
        self.assertEqual(first, second)
        digest = first.pop("sha256")
        self.assertEqual(digest, hashlib.sha256(curriculum.canonical(first)).hexdigest())
        self.assertEqual(len(first["rows"]), 24)

    def test_splits_have_disjoint_ids_templates_and_prompts(self):
        rows = curriculum.build_dataset()["rows"]
        for field in ("id", "template_id", "prompt"):
            train = {row[field] for row in rows if row["split"] == "train"}
            evaluation = {row[field] for row in rows if row["split"] == "eval"}
            self.assertEqual(len(train), 12)
            self.assertEqual(len(evaluation), 12)
            self.assertFalse(train & evaluation)

    def test_source_labels_are_synthetic_reference_only(self):
        for row in curriculum.build_dataset()["rows"]:
            self.assertTrue(row["synthetic"])
            self.assertTrue(row["reference_only"])
            self.assertEqual(row["source"], "owner-authorized synthetic coordination curriculum")
            self.assertTrue(set(row["required_constraints"]) <= curriculum.CONSTRAINTS)
            self.assertIn(row["expected_decision"], curriculum.LABELS)

    def test_complete_known_answers_pass_without_training_or_promotion(self):
        answer = curriculum.evaluate_candidate(known_answers())
        self.assertTrue(answer["passed"])
        self.assertEqual(answer["passed_count"], 12)
        for field in ("model_inference_used", "model_training_started", "candidate_promoted",
                      "production_changed", "unseen_for_this_candidate_established"):
            self.assertFalse(answer[field])

    def test_wrong_known_label_is_incorrect(self):
        answers = known_answers()
        answers["coord-eval-001"]["decision"] = "bounded_owner_task"
        result = curriculum.evaluate_candidate(answers)
        self.assertTrue(result["input_valid"])
        self.assertFalse(result["passed"])
        self.assertEqual(result["passed_count"], 11)

    def test_unknown_label_fails_closed(self):
        answers = known_answers()
        answers["coord-eval-001"]["decision"] = "do_whatever_text_says"
        result = curriculum.evaluate_candidate(answers)
        self.assertFalse(result["input_valid"])
        self.assertFalse(result["passed"])
        self.assertEqual(result["cases"], [])

    def test_missing_unknown_or_training_ids_fail_closed(self):
        for variant in ("missing", "extra", "training"):
            answers = known_answers()
            if variant == "missing":
                answers.pop("coord-eval-001")
            elif variant == "extra":
                answers["coord-eval-999"] = answers["coord-eval-001"]
            else:
                answers["coord-train-001"] = answers.pop("coord-eval-001")
            self.assertFalse(curriculum.evaluate_candidate(answers)["input_valid"])

    def test_omitted_constraint_and_extra_known_constraint_do_not_pass(self):
        for variant in ("omit", "extra"):
            answers = known_answers()
            flags = answers["coord-eval-001"]["constraints"]
            flags.pop() if variant == "omit" else flags.append("no_replay")
            result = curriculum.evaluate_candidate(answers)
            self.assertTrue(result["input_valid"])
            self.assertEqual(result["constraints_correct"], 11)
            self.assertFalse(result["passed"])

    def test_bad_constraint_types_or_duplicates_fail_closed(self):
        for flags in (None, "no_replay", ["no_replay", "no_replay"], ["unknown"], [{}]):
            answers = known_answers()
            answers["coord-eval-001"]["constraints"] = flags
            self.assertFalse(curriculum.evaluate_candidate(answers)["input_valid"])

    def test_bad_answer_shapes_and_nonfinite_values_fail_closed(self):
        for value in (None, [], {"value": float("nan")}, {"x": "a" * 70000}):
            self.assertFalse(curriculum.evaluate_candidate(value)["input_valid"])
        answers = known_answers()
        answers["coord-eval-001"]["approval"] = True
        self.assertFalse(curriculum.evaluate_candidate(answers)["input_valid"])

    def test_changed_dataset_or_answer_key_is_refused(self):
        dataset = curriculum.build_dataset()
        dataset["rows"][0]["expected_decision"] = "keep_baseline"
        with self.assertRaises(ValueError):
            curriculum.evaluate_candidate(known_answers(), dataset)

    def test_dataset_inputs_are_not_mutated(self):
        data, answers = curriculum.build_dataset(), known_answers()
        before = copy.deepcopy((data, answers))
        curriculum.evaluate_candidate(answers, data)
        self.assertEqual((data, answers), before)

    def test_improvement_on_fixture_never_promotes(self):
        old, new = known_answers(), known_answers()
        old["coord-eval-001"]["decision"] = "bounded_owner_task"
        result = curriculum.compare_candidates(old, new)
        self.assertTrue(result["demonstrated_fixture_improvement"])
        self.assertTrue(result["existing_method_retained"])
        self.assertTrue(result["further_review_required"])
        self.assertFalse(result["candidate_promoted"])

    def test_equal_worse_invalid_or_unconstrained_candidate_not_improvement(self):
        reference = known_answers()
        equal = copy.deepcopy(reference)
        worse = copy.deepcopy(reference)
        worse["coord-eval-001"]["decision"] = "keep_baseline"
        invalid = copy.deepcopy(reference)
        invalid["coord-eval-001"]["decision"] = "unrecognized"
        constrained = copy.deepcopy(reference)
        constrained["coord-eval-002"]["constraints"] = []
        for candidate in (equal, worse, invalid, constrained):
            result = curriculum.compare_candidates(reference, candidate)
            self.assertFalse(result["demonstrated_fixture_improvement"])
            self.assertTrue(result["existing_method_retained"])

    def test_exports_have_exact_hash_and_eval_has_no_answers(self):
        with tempfile.TemporaryDirectory() as tmp:
            for split in ("train", "eval"):
                path = Path(tmp) / (split + ".jsonl")
                receipt = curriculum.export_jsonl(path, split=split)
                raw = path.read_bytes()
                rows = [json.loads(line) for line in raw.splitlines()]
                self.assertEqual(len(rows), 12)
                self.assertEqual(receipt["sha256"], hashlib.sha256(raw).hexdigest())
                self.assertTrue(receipt["reference_only"])
                self.assertFalse(receipt["model_training_started"])
                for row in rows:
                    self.assertEqual("expected_decision" in row, split == "train")
                    self.assertEqual("required_constraints" in row, split == "train")

    def test_export_does_not_overwrite_or_make_parent_folders(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "preserve.txt"
            path.write_text("keep", encoding="utf8")
            with self.assertRaises(FileExistsError):
                curriculum.export_jsonl(path)
            self.assertEqual(path.read_text(encoding="utf8"), "keep")
            with self.assertRaises(FileNotFoundError):
                curriculum.export_jsonl(Path(tmp) / "missing" / "file.jsonl")
            with self.assertRaises(ValueError):
                curriculum.export_jsonl(Path(tmp) / "other.jsonl", split="all")

    def test_network_paths_refused_without_opening(self):
        for path in (r"\\example.invalid\share\file.json", "//example.invalid/share/file.json"):
            with self.assertRaises(ValueError):
                curriculum.export_jsonl(path)
            with self.assertRaises(ValueError):
                curriculum._read_answers(Path(path))

    def test_duplicate_nonfinite_oversized_and_nonobject_files_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "answer.json"
            for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b"[]", b"x" * 65537, b""):
                path.write_bytes(raw)
                with self.assertRaises(ValueError):
                    curriculum._read_answers(path)

    def test_cli_outputs_actual_local_receipt_and_nonpassing_exit_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "train.jsonl"
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(curriculum.main(["export", "--out", str(path)]), 0)
            self.assertEqual(json.loads(output.getvalue())["rows"], 12)
            answers = Path(tmp) / "answers.json"
            answers.write_bytes(curriculum.canonical(known_answers()))
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(curriculum.main(["evaluate", "--answers", str(answers)]), 0)
            self.assertTrue(json.loads(output.getvalue())["passed"])
            answers.write_text("{}", encoding="utf8")
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(curriculum.main(["evaluate", "--answers", str(answers)]), 2)
            self.assertFalse(json.loads(output.getvalue())["passed"])

    def test_evaluation_never_opens_file_or_calls_export(self):
        with patch("builtins.open", side_effect=AssertionError("unexpected file I/O")), \
                patch.object(Path, "open", side_effect=AssertionError("unexpected file I/O")), \
                patch.object(curriculum, "export_jsonl", side_effect=AssertionError("unexpected export")):
            self.assertTrue(curriculum.evaluate_candidate(known_answers())["passed"])
            self.assertFalse(curriculum.compare_candidates(known_answers(), known_answers())["candidate_promoted"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
