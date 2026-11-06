from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
import pytest
from pathlib import Path

pytestmark = pytest.mark.corpus

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import luna_batch_queue as queue  # noqa: E402


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


class LunaBatchQueueTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.dataset = self.root / "data/luna_dataset_1800"
        self.dataset.mkdir(parents=True)
        self.registry = self.dataset / "family_registry.json"
        self.registry.write_text(json.dumps({"families": [{
            "family": "scale_varint_encoding", "split": "train",
            "sources": ["lib/toolbox/varint.c", "lib/toolbox/varint.h"],
        }, {
            "family": "scale_datetime_calendar_conversion", "split": "validation",
            "sources": ["lib/datetime/datetime.c", "lib/datetime/datetime.h"],
        }]}))
        self.progress = self.dataset / "progress.json"
        self.progress.write_text(json.dumps({"target": 1800, "accepted": 0, "completed_releases": []}))
        self.corpus = {}
        for line in (ROOT / "data/corpus/manifest.jsonl").read_text().splitlines():
            item = json.loads(line)
            self.corpus[item["source_path"]] = item

    def tearDown(self):
        self.temp.cleanup()

    def candidate_row(self, cid="candidate_one", text="sample", extra_sources=()):
        sources = ["lib/toolbox/varint.c", "lib/toolbox/varint.h", *extra_sources]
        return {
            "id": cid,
            "split": "train",
            "scenario": "scenario label differs from prompt",
            "generator": {
                "model": "gpt-6-luna", "effort": "medium",
                "method": "native_agent_authored", "session_id": "01a1894c-a0f5-72f0-a65a-ce26afdba55a",
            },
            "seed": {
                "candidate_id": cid, "task_family": "scale_varint_encoding",
                "origin_type": "pinned_corpus",
                "git_commit": "d3f89dfe2ef6b01839201598e9be1590cba80322",
                "source_paths": sources,
                "sha256_hashes": {p: self.corpus[p]["sha256"] for p in sources},
                "git_blob_shas": {p: self.corpus[p]["git_blob_sha"] for p in sources},
                "license": "GPL-3.0", "developer_prompt": text,
            },
        }

    def write_release(self, batch="batch_020", revision="revision1", ids=("a", "b"), rejected_ids=()):
        release = self.dataset / "batches" / batch / revision / "run/release"
        release.mkdir(parents=True)
        source = "lib/toolbox/varint.c"
        source_record = self.corpus[source]
        attribution = {source: {
            "sha256": source_record["sha256"],
            "git_blob_sha": source_record["git_blob_sha"],
            "license": "GPL-3.0",
            "license_basis": "repository_LICENSE",
        }}
        rows = []
        generator = {"model": "gpt-6-luna", "effort": "medium", "method": "native_agent_authored", "session_id": "01a1894c-a0f5-72f0-a65a-ce26afdba55a"}
        clean = {
            "provenance_verified": True, "license_verified": True,
            "family_leakage_clean": True, "truncation_clean": True,
            "api_compatibility_clean": True, "ufbt_build_ran": True,
            "ufbt_build_succeeded": True, "resource_diagnostics_passed": True,
            "initial_broken_state_verified": True, "duplicate_detected": False,
            "compiler_error_count": 0, "resource_finding_count": 0,
            "unavailable_api_calls": [], "initial_broken_error_count": 0,
        }
        generator_versions = {}
        for cid in ids:
            answer = {"application.fam": "App()\n", "main.c": f"int main(void) {{ return {len(cid)}; }}\n"}
            rows.append({
                "candidate_id": cid, "accepted": True, "split": "train",
                "task_category": "furi_hal_api_usage", "task_family": "scale_varint_encoding",
                "exact_answer_files": answer, "answer_sha256": sha(canonical(answer)),
                "initial_broken_files": {}, "verification": dict(clean),
                "review_sha256": "a" * 64, "rejection_reasons": [],
                "source_paths": [source], "sha256_hashes": {source: source_record["sha256"]},
                "git_blob_shas": {source: source_record["git_blob_sha"]}, "license": "GPL-3.0",
            })
            generator_versions[cid] = generator
        for cid in rejected_ids:
            generator_versions[cid] = generator
        files = {
            "train.jsonl": b"".join(canonical(r) + b"\n" for r in rows),
            "validation.jsonl": b"",
            "test.jsonl": b"",
            "rejected.jsonl": b"".join(canonical({"candidate_id": cid, "reasons": ["test fixture rejected"], "answer_sha256": "b" * 64}) + b"\n" for cid in rejected_ids),
            "sources_licenses.json": canonical(attribution) + b"\n",
        }
        for name, content in files.items():
            (release / name).write_bytes(content)
        manifest = {
            "schema_version": 1,
            "files_sha256": {name: sha(content) for name, content in files.items()},
            "candidate_ids": [*ids, *rejected_ids],
            "generator_versions": generator_versions,
        }
        (release / "manifest.json").write_bytes(canonical(manifest) + b"\n")
        return release

    def test_stage_refuses_changed_inputs_without_revision(self):
        source = self.dataset / "incoming.jsonl"
        source.write_text(json.dumps(self.candidate_row()) + "\n")
        batch_dir = self.dataset / "batches/batch_021"
        result = queue.stage(batch_dir, [source], self.progress, dataset_root=self.dataset,
                            registry_path=self.registry, firmware_pin=ROOT / "configs/firmware_pin.yaml",
                            legacy_exports=())
        self.assertEqual(result["candidate_count"], 1)
        assignment = json.loads((batch_dir / "assignment.json").read_text())
        self.assertEqual(assignment["families"][0]["sources"], self.candidate_row()["seed"]["source_paths"])
        self.assertEqual(assignment["families"][0]["behavior"], "sample")
        staged_before = (batch_dir / "candidates.jsonl").read_bytes()
        source.write_text(json.dumps(self.candidate_row(text="changed")) + "\n")
        with self.assertRaisesRegex(queue.QueueError, "use --revision"):
            queue.stage(batch_dir, [source], self.progress, dataset_root=self.dataset,
                        registry_path=self.registry, firmware_pin=ROOT / "configs/firmware_pin.yaml",
                        legacy_exports=())
        self.assertEqual((batch_dir / "candidates.jsonl").read_bytes(), staged_before)

    def test_publish_revision_replaces_same_batch_count(self):
        first = self.write_release(ids=("same_a", "same_b"))
        result1 = queue.publish(first, progress_path=self.progress, dataset_root=self.dataset, registry_path=self.registry)
        self.assertEqual(result1["accepted_candidate_count"], 2)
        second = self.write_release(revision="revision2", ids=("same_a", "same_b", "added_c"))
        result2 = queue.publish(second, progress_path=self.progress, dataset_root=self.dataset, registry_path=self.registry)
        self.assertEqual(result2["accepted_candidate_count"], 3)
        progress = json.loads(self.progress.read_text())
        self.assertEqual(len(progress["completed_releases"]), 1)
        self.assertIn("revision2", progress["completed_releases"][0])
        self.assertFalse(Path(result1["output"]).samefile(Path(result2["output"])))

    def test_failed_publish_leaves_progress_unchanged(self):
        release = self.write_release()
        (release / "train.jsonl").write_text("tampered\n")
        before = self.progress.read_bytes()
        with self.assertRaises(Exception):
            queue.publish(release, progress_path=self.progress, dataset_root=self.dataset, registry_path=self.registry)
        self.assertEqual(self.progress.read_bytes(), before)

    def test_identical_publish_is_idempotent(self):
        release = self.write_release(ids=("stable_a",))
        first = queue.publish(release, progress_path=self.progress, dataset_root=self.dataset, registry_path=self.registry)
        progress_after_first = self.progress.read_bytes()
        second = queue.publish(release, progress_path=self.progress, dataset_root=self.dataset, registry_path=self.registry)
        self.assertEqual(first["output"], second["output"])
        self.assertTrue(second["reused_identical_export"])
        self.assertEqual(self.progress.read_bytes(), progress_after_first)

    def test_composite_gui_source_inherits_same_split_prior_binding(self):
        gui_source = "applications/services/gui/gui.h"
        legacy = self.dataset / "legacy_gui_export"
        legacy.mkdir()
        legacy_row = {"split": "train", "task_family": "older_gui_task", "metadata": {"source_paths": [gui_source]}}
        (legacy / "train.jsonl").write_bytes(canonical(legacy_row) + b"\n")
        candidate = self.dataset / "composite.jsonl"
        row = self.candidate_row(extra_sources=[gui_source])
        candidate.write_bytes(canonical(row) + b"\n")
        batch_dir = self.dataset / "batches/batch_022"
        staged = queue.stage(batch_dir, [candidate], self.progress, dataset_root=self.dataset,
                             registry_path=self.registry, firmware_pin=ROOT / "configs/firmware_pin.yaml",
                             legacy_exports=[legacy])
        self.assertEqual(staged["candidate_count"], 1)
        assignment = json.loads((batch_dir / "assignment.json").read_text())["families"][0]
        self.assertEqual(assignment["sources"], row["seed"]["source_paths"])
        self.assertEqual(assignment["behavior"], row["seed"]["developer_prompt"])

    def test_stage_rejects_known_opposite_split_source(self):
        candidate = self.dataset / "opposite.jsonl"
        candidate.write_bytes(canonical(self.candidate_row(extra_sources=["lib/datetime/datetime.c"])) + b"\n")
        with self.assertRaisesRegex(queue.QueueError, "opposite split"):
            queue.stage(self.dataset / "batches/batch_023", [candidate], self.progress,
                        dataset_root=self.dataset, registry_path=self.registry,
                        firmware_pin=ROOT / "configs/firmware_pin.yaml", legacy_exports=())

    def test_multi_release_publication_replaces_batches_atomically_and_refreshes_counts(self):
        old_a = self.write_release(batch="batch_004", revision="old", ids=("old_004",))
        old_b = self.write_release(batch="batch_005", revision="old", ids=("old_005",))
        evidence = self.dataset / "qv7_evidence.txt"
        evidence.write_text("runtime correction evidence")
        quarantine = self.dataset / "quarantine_v7.json"
        quarantine.write_text(json.dumps({
            "schema_version": 1,
            "reviewer": "independent-reviewer",
            "entries": [{
                "candidate_id": "new_004_a", "reason": "confirmed runtime failure",
                "evidence_path": evidence.name, "evidence_sha256": sha(evidence.read_bytes()),
            }],
        }))
        self.progress.write_text(json.dumps({
            "target": 1800,
            "completed_releases": [str(old_a.relative_to(self.dataset)), str(old_b.relative_to(self.dataset))],
            "quarantine": quarantine.name,
            "candidate_count": 999,
            "quality_quarantined": 999,
            "current_release_rejected": 999,
        }))
        new_a = self.write_release(batch="batch_004", revision="revision2", ids=("new_004_a", "new_004_b"), rejected_ids=("reject_004",))
        new_b = self.write_release(batch="batch_005", revision="revision3", ids=("new_005_a", "new_005_b"))
        result = queue.publish([new_a, new_b], quarantine, self.progress,
                               dataset_root=self.dataset, registry_path=self.registry)
        progress = json.loads(self.progress.read_text())
        self.assertEqual(result["accepted_candidate_count"], 3)
        self.assertEqual(progress["completed_releases"], [
            "batches/batch_004/revision2/run/release",
            "batches/batch_005/revision3/run/release",
        ])
        self.assertEqual(progress["candidate_count"], 5)
        self.assertEqual(progress["rejected_candidate_count"], 1)
        self.assertEqual(progress["current_release_rejected"], 1)
        self.assertEqual(progress["quality_quarantined"], 1)

    def test_stage_sol_repair_requires_actual_selected_parent(self):
        release = self.write_release(ids=("candidate_one",))
        queue.publish(release, progress_path=self.progress, dataset_root=self.dataset, registry_path=self.registry)
        old = json.loads((release / "train.jsonl").read_text())
        meta = json.loads((release / "manifest.json").read_text())["generator_versions"]["candidate_one"]
        row = self.candidate_row()
        row["generator"] = {"model": "gpt-6.1-sol", "effort": "medium", "method": "native_agent_authored",
                            "session_id": "01a18b83-d511-7543-bb7b-d9251978c426",
                            "revision_of": {"candidate_id": "candidate_one", "answer_sha256": old["answer_sha256"], "generator": meta}}
        incoming = self.dataset / "repair.jsonl"
        incoming.write_text(json.dumps(row) + "\n")
        result = queue.stage(self.dataset / "batches/batch_020", [incoming], self.progress,
                             dataset_root=self.dataset, registry_path=self.registry,
                             firmware_pin=ROOT / "configs/firmware_pin.yaml", legacy_exports=(), revision="repair")
        self.assertEqual(result["candidate_count"], 1)
        row["generator"]["revision_of"]["answer_sha256"] = "0" * 64
        incoming.write_text(json.dumps(row) + "\n")
        with self.assertRaisesRegex(queue.QueueError, "parent does not match"):
            queue.stage(self.dataset / "batches/batch_020", [incoming], self.progress,
                        dataset_root=self.dataset, registry_path=self.registry,
                        firmware_pin=ROOT / "configs/firmware_pin.yaml", legacy_exports=(), revision="badrepair")


if __name__ == "__main__":
    unittest.main()
