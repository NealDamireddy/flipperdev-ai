from __future__ import annotations

import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
import uuid
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))
import aggregate_luna_dataset as aggregate
import audit_luna_selected_evidence as audit


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical(value: Any) -> bytes:
    return aggregate._canonical_json(value)


class SelectedEvidenceAuditTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.dataset = self.root / "data/luna_dataset_1800"
        self.batch = self.dataset / "batches/batch_fixture"
        self.run_dir = self.batch / "run"
        self.release = self.run_dir / "release"
        self.export = self.dataset / "export"
        (self.batch / "review/evidence").mkdir(parents=True)
        self.release.mkdir(parents=True)
        self.export.mkdir(parents=True)

        self.generators: dict[str, dict[str, str]] = {}
        self.release_rows: dict[str, dict[str, Any]] = {}
        self.receipts: dict[str, dict[str, Any]] = {}
        for index, (candidate_id, split) in enumerate(
            (("fixture_train", "train"), ("fixture_test", "test")), 1
        ):
            generator = {
                "model": "gpt-6-luna",
                "effort": "medium",
                "method": "native_agent_authored",
                "session_id": str(uuid.UUID(int=1000 + index)),
            }
            answer_files = {"application.fam": f"App(appid=\"{candidate_id}\")\n", "main.c": f"int {candidate_id}(void) {{ return {index}; }}\n"}
            answer_hash = _hash(_canonical(answer_files))
            evidence_path = f"review/evidence/{candidate_id}.json"
            evidence_content = _canonical({"candidate_id": candidate_id, "evidence": "fixture"}) + b"\n"
            evidence_file = self.batch / evidence_path
            evidence_file.write_bytes(evidence_content)
            receipt = {
                "candidate_id": candidate_id,
                "answer_sha256": answer_hash,
                "evidence_path": evidence_path,
                "evidence_sha256": _hash(evidence_content),
                "reviewer": f"codex-luna-session:{uuid.UUID(int=2000 + index)}",
                "verdict": "accepted",
                "reasons": ["fixture review"],
            }
            row = {
                "candidate_id": candidate_id,
                "accepted": True,
                "split": split,
                "task_family": f"fixture_{split}",
                "developer_prompt": f"Original prompt for {candidate_id}",
                "exact_answer_files": answer_files,
                "answer_sha256": answer_hash,
                "review_sha256": _hash(_canonical(receipt)),
            }
            self.generators[candidate_id] = generator
            self.release_rows[candidate_id] = row
            self.receipts[candidate_id] = receipt

        self.release_manifest = {
            "schema_version": 1,
            "candidate_ids": sorted(self.release_rows),
            "generator_versions": {
                candidate_id: {"original": generator}
                for candidate_id, generator in self.generators.items()
            },
            "review_hashes": {
                candidate_id: row["review_sha256"]
                for candidate_id, row in self.release_rows.items()
            },
            "files_sha256": {},
        }
        self.checkpoint_path = self.run_dir / "checkpoint.json"
        self.checkpoint_path.write_text(json.dumps({"reviews": self.receipts}))
        self.progress_path = self.dataset / "progress.json"
        self.progress: dict[str, Any] = {
            "current_selected_releases": ["batches/batch_fixture/run/release"],
            "selected_release_manifests": [{
                "path": "batches/batch_fixture/run/release",
                "manifest_sha256": "",
            }],
            "export": "export",
            "accepted": 0,
            "accepted_splits": {"train": 0, "validation": 0, "test": 0},
            "export_manifest_sha256": "",
            "quarantine": None,
        }
        self._write_reviews_file()
        self._write_release()
        self.export_rows: dict[str, dict[str, Any]] = {}
        for candidate_id, source in self.release_rows.items():
            exported = dict(source)
            exported["generator"] = self.generators[candidate_id]
            self.export_rows[candidate_id] = exported
        self._write_export()

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _write_reviews_file(self) -> None:
        rows = sorted(self.receipts.values(), key=lambda receipt: receipt["candidate_id"])
        (self.batch / "reviews.jsonl").write_bytes(b"".join(_canonical(row) + b"\n" for row in rows))

    def _write_release(self) -> None:
        for split in aggregate.SPLITS:
            split_rows = [row for row in self.release_rows.values() if row["split"] == split]
            (self.release / f"{split}.jsonl").write_bytes(
                b"".join(_canonical(row) + b"\n" for row in split_rows)
            )
        (self.release / "sources_licenses.json").write_bytes(b"{}\n")
        (self.release / "rejected.jsonl").write_bytes(b'{"candidate_id":"historical_reject"}\n')
        self.release_manifest["review_hashes"] = {
            candidate_id: _hash(_canonical(self.receipts[candidate_id]))
            for candidate_id in self.release_rows
        }
        self.release_manifest["files_sha256"] = {
            path.name: _hash(path.read_bytes())
            for path in self.release.iterdir()
            if path.is_file() and path.name != "manifest.json"
        }
        (self.release / "manifest.json").write_bytes(_canonical(self.release_manifest) + b"\n")
        self.progress["selected_release_manifests"] = [{
            "path": "batches/batch_fixture/run/release",
            "manifest_sha256": _hash((self.release / "manifest.json").read_bytes()),
        }]
        self._write_reviews_file()
        if hasattr(self, "progress_path"):
            self.progress_path.write_text(json.dumps(self.progress))

    def _write_export(self) -> None:
        for split in aggregate.SPLITS:
            rows = [row for row in self.export_rows.values() if row["split"] == split]
            (self.export / f"{split}.jsonl").write_bytes(
                b"".join(_canonical(row) + b"\n" for row in rows)
            )
        (self.export / "sources_licenses.json").write_bytes(b"{}\n")
        (self.export / "quarantined.jsonl").write_bytes(b"")
        exported_counts = {
            split: sum(row["split"] == split for row in self.export_rows.values())
            for split in aggregate.SPLITS
        }
        files = {
            path.name: _hash(path.read_bytes())
            for path in self.export.iterdir()
            if path.is_file() and path.name != "manifest.json"
        }
        output_manifest = {
            "schema_version": 1,
            "candidate_ids": sorted(self.export_rows),
            "files_sha256": files,
            "accepted_candidate_count": len(self.export_rows),
            "accepted_counts": exported_counts,
            "quarantined_candidate_count": 0,
            "quarantine_sha256": None,
        }
        (self.export / "manifest.json").write_bytes(_canonical(output_manifest) + b"\n")
        self.progress["accepted"] = len(self.export_rows)
        self.progress["accepted_splits"] = exported_counts
        self.progress["export_manifest_sha256"] = _hash((self.export / "manifest.json").read_bytes())
        self.progress_path.write_text(json.dumps(self.progress))

    def _commit_receipt_mutation(self, candidate_id: str) -> None:
        self.release_rows[candidate_id]["review_sha256"] = _hash(_canonical(self.receipts[candidate_id]))
        self.export_rows[candidate_id]["review_sha256"] = self.release_rows[candidate_id]["review_sha256"]
        self.checkpoint_path.write_text(json.dumps({"reviews": self.receipts}))
        self._write_release()
        self._write_export()

    def test_valid_selected_receipts_pass(self) -> None:
        report = audit.audit_selected(self.progress_path, self.root)
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["accepted_review_receipts_verified"], 2)
        self.assertEqual(report["review_evidence_files_verified"], 2)
        self.assertEqual(report["selected_historical_rejected_rows"], 1)

    def test_prefixed_self_review_identity_fails_and_cli_exits_nonzero(self) -> None:
        candidate_id = "fixture_train"
        generator_id = self.generators[candidate_id]["session_id"]
        self.receipts[candidate_id]["reviewer"] = f"codex-luna-session:{generator_id}"
        self._commit_receipt_mutation(candidate_id)
        with self.assertRaisesRegex(audit.AuditError, "identities are the same"):
            audit.audit_selected(self.progress_path, self.root)
        captured = io.StringIO()
        with contextlib.redirect_stdout(captured):
            exit_code = audit.main(["--progress", str(self.progress_path), "--repo-root", str(self.root)])
        self.assertEqual(exit_code, 1)
        self.assertEqual(json.loads(captured.getvalue())["status"], "failed")

    def test_modified_review_evidence_fails(self) -> None:
        evidence = self.batch / self.receipts["fixture_train"]["evidence_path"]
        evidence.write_bytes(evidence.read_bytes() + b"tampered")
        with self.assertRaisesRegex(audit.AuditError, "evidence file hash changed"):
            audit.audit_selected(self.progress_path, self.root)

    def test_exported_id_count_mismatch_fails(self) -> None:
        del self.export_rows["fixture_train"]
        self._write_export()
        with self.assertRaisesRegex(audit.AuditError, "IDs are assigned to the wrong split or missing"):
            audit.audit_selected(self.progress_path, self.root)

    def test_cross_split_swap_fails_even_when_outer_hashes_are_recomputed(self) -> None:
        train = dict(self.export_rows["fixture_train"])
        test = dict(self.export_rows["fixture_test"])
        train["split"] = "test"
        test["split"] = "train"
        self.export_rows = {"fixture_train": train, "fixture_test": test}
        self._write_export()
        with self.assertRaisesRegex(audit.AuditError, "IDs are assigned to the wrong split"):
            audit.audit_selected(self.progress_path, self.root)

    def test_same_id_changed_answer_and_prompt_fails_with_recomputed_hashes(self) -> None:
        row = dict(self.export_rows["fixture_train"])
        answer = dict(row["exact_answer_files"])
        answer["main.c"] = "int changed(void) { return 9; }\n"
        row["exact_answer_files"] = answer
        row["answer_sha256"] = _hash(_canonical(answer))
        row["developer_prompt"] = "A different prompt under the same ID"
        self.export_rows["fixture_train"] = row
        self._write_export()
        with self.assertRaisesRegex(audit.AuditError, "payload differs from selected release record"):
            audit.audit_selected(self.progress_path, self.root)


if __name__ == "__main__":
    unittest.main()
