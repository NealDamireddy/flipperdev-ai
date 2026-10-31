"""CPU-only checks of the frozen inference runner; no cloud or model calls."""
import copy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools.run_current_checkpoint_baseline import checkpoint_objects, digest, validate_requests


def requests_fixture():
    from tools.run_current_checkpoint_baseline import MODEL_RESOURCE
    requests = []
    for i in range(8):
        for arm in ("no_rag", "with_rag"):
            messages = [{"role": "system", "content": "rules"}, {"role": "user", "content": f"task{i}"}]
            if arm == "with_rag": messages.append({"role": "user", "content": "source evidence"})
            r = {"request_id": f"t{i}:{arm}", "task_id": f"t{i}", "arm": arm,
                 "model_resource": MODEL_RESOURCE, "messages": messages,
                 "generation_config": {"temperature": 0.0, "max_output_tokens": 4096}}
            r["request_sha256"] = digest(r)
            requests.append(r)
    return requests


def test_validates_and_interleaves_frozen_paired_requests():
    requests = requests_fixture()
    ordered = validate_requests(requests, digest(requests))
    assert len(ordered) == 16
    assert [r["arm"] for r in ordered[:4]] == ["no_rag", "with_rag", "with_rag", "no_rag"]
    assert {r["request_id"] for r in ordered} == {r["request_id"] for r in requests}


@pytest.mark.parametrize("mutation", ["model", "digest", "arm", "prompt", "role", "budget"])
def test_rejects_inconsistent_experiments(mutation):
    requests = requests_fixture()
    r = requests[1]
    if mutation == "model": r["model_resource"] = "wrong-checkpoint"
    if mutation == "digest": r["request_sha256"] = "wrong"
    if mutation == "arm": r["arm"] = "no_rag"
    if mutation == "prompt": r["messages"][1]["content"] = "different task"
    if mutation == "role": r["messages"].append({"role": "assistant", "content": "gold answer"})
    if mutation == "budget": r["generation_config"]["max_output_tokens"] = 8192
    if mutation != "digest": r["request_sha256"] = digest({k: v for k, v in r.items() if k != "request_sha256"})
    with pytest.raises(ValueError): validate_requests(requests, digest(requests))


def test_checkpoint_selection_omits_adapter_logs_and_training_state():
    names = ["config.json", "tokenizer_config.json", "tokenizer.json", "model.safetensors.index.json",
             "model-00001-of-00018.safetensors", "adapter/adapter_model.safetensors",
             "runs/events.out", "training_args.bin", "../untrusted.py"]
    blobs = [SimpleNamespace(name="prefix/" + name) for name in names]
    selected = checkpoint_objects(blobs, "prefix")
    assert len(selected) == 5
    assert all("adapter/" not in b.name and "runs/" not in b.name for b in selected)
    with pytest.raises(ValueError): checkpoint_objects([], "prefix")
