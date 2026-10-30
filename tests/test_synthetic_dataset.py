import json

import pytest

from flipperdev.data_pipeline.synthetic_dataset import DatasetError, build_dataset, export_dataset


def parent(pid="p1", family="family_a", *, verified=True, files=None, paths=None):
    source_paths = paths or [f"applications/examples/{pid}/demo.c"]
    return {
        "candidate_id": pid,
        "accepted": True,
        "task_family": family,
        "source_repo": "Momentum-Firmware",
        "repo_key": "momentum",
        "source_paths": source_paths,
        "git_commit": "abc123",
        "git_blob_shas": {"demo.c": "blob"},
        "sha256_hashes": {path: f"sourcehash-{i}" for i, path in enumerate(source_paths)},
        "license": "GPL-3.0",
        "exact_answer_files": files or {"demo.c": "int demo(void) { return 1; }\n"},
        "initial_broken_files": {},
        "verification": {
            "ufbt_build_ran": verified,
            "ufbt_build_succeeded": verified,
        },
    }


def instruction(sid="s1", pid="p1", split="train", text="Write a demo app."):
    return {
        "synthetic_id": sid,
        "parent_candidate_id": pid,
        "split": split,
        "instruction": text,
        "rationale": "Use a small entry point.",
        "generator": {
            "model": "gpt-6-luna",
            "effort": "medium",
            "method": "native_agent_authored",
            "session_id": "session-1",
        },
    }


def build(rows, parents):
    return build_dataset(rows, parents, __import__("pathlib").Path("instructions.jsonl"),
                         __import__("pathlib").Path("parents.jsonl"))


def test_build_stitches_messages_and_marks_verification_inherited():
    output, manifest = build([instruction()], [parent()])
    record = output["train"][0]
    assert [m["role"] for m in record["messages"]] == ["system", "user", "assistant"]
    assert "Write a demo app." in record["messages"][1]["content"]
    assert "int demo(void) { return 1; }" in record["messages"][2]["content"]
    assert record["metadata"]["inherited_verification"]["fresh_validation"] is False
    assert manifest["counts"] == {"train": 1, "validation": 0, "test": 0}


def test_rejects_family_assigned_to_two_splits():
    with pytest.raises(DatasetError, match="crosses splits"):
        build([instruction("s1", "p1", "train"), instruction("s2", "p2", "test")],
              [parent("p1", "same"), parent("p2", "same")])


def test_rejects_identical_answers_after_filename_whitespace_and_comment_edits():
    p1 = parent("p1", files={"one.c": "int demo(void) { return 1; }\n"})
    p2 = parent("p2", "another_family", files={"renamed.c": "/* comment */\n int   demo ( void ) {\n return 1; // trailing\n }\n"})
    with pytest.raises(DatasetError, match="identical answer"):
        build([instruction("s1", "p1", "train"), instruction("s2", "p2", "validation", "A distinct prompt.")], [p1, p2])


def test_rejects_malformed_row_unknown_or_unverified_parent():
    with pytest.raises(DatasetError, match="rationale"):
        build([{**instruction(), "rationale": " "}], [parent()])
    with pytest.raises(DatasetError, match="unknown parent"):
        build([instruction(pid="missing")], [parent()])
    with pytest.raises(DatasetError, match="accepted compiled C parent"):
        build([instruction()], [parent(verified=False)])


def test_rejects_reserved_family_or_identifier():
    with pytest.raises(DatasetError, match="held-out"):
        build([instruction()], [parent(family="eval_family_storage_file_io")])
    p = parent(files={"demo.c": "int f(void) { storage_file_write(); return 0; }"})
    with pytest.raises(DatasetError, match="held-out"):
        build([instruction()], [p])


def test_rejects_identical_normalized_instruction_across_splits():
    p2 = parent("p2", "family_b", files={"other.c": "int other(void) { return 2; }"})
    with pytest.raises(DatasetError, match="normalized instruction"):
        build([instruction(text="Write   a demo app."), instruction("s2", "p2", "test", " write a demo app. ")],
              [parent(), p2])


def test_export_is_deterministic_and_refuses_nonempty_output(tmp_path):
    instructions = tmp_path / "instructions.jsonl"
    parents = tmp_path / "parents.jsonl"
    instructions.write_text(json.dumps(instruction()) + "\n", encoding="utf-8")
    parents.write_text(json.dumps(parent()) + "\n", encoding="utf-8")
    out1, out2 = tmp_path / "one", tmp_path / "two"
    export_dataset(instructions, parents, out1)
    export_dataset(instructions, parents, out2)
    assert {p.name: p.read_bytes() for p in out1.iterdir()} == {p.name: p.read_bytes() for p in out2.iterdir()}
    with pytest.raises(DatasetError, match="already exists"):
        export_dataset(instructions, parents, out1)


def test_rejects_empty_batch_answer_broken_content_and_missing_source_hash():
    with pytest.raises(DatasetError, match="must not be empty"):
        build([], [parent()])
    with pytest.raises(DatasetError, match="nonempty text"):
        build([instruction()], [parent(files={"demo.c": " "})])
    with pytest.raises(DatasetError, match="initial_broken_files"):
        build([instruction()], [{**parent(), "initial_broken_files": {"broken.c": 3}}])
    p = parent()
    p["sha256_hashes"] = {}
    with pytest.raises(DatasetError, match="sha256_hashes"):
        build([instruction()], [p])


def test_rejects_source_path_lineage_crossing_splits():
    shared = ["applications/examples/shared/demo.c"]
    p1 = parent("p1", "family_a", paths=shared)
    p2 = parent("p2", "family_b", paths=shared, files={"other.c": "int other(void) { return 2; }"})
    with pytest.raises(DatasetError, match="source path.*crosses splits"):
        build([instruction("s1", "p1", "train"), instruction("s2", "p2", "test", "Another distinct task.")],
              [p1, p2])
