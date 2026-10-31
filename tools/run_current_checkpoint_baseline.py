"""Run the frozen 16-request baseline inside a separately approved GPU job.

This program does not create a job, endpoint, GPU, IAM grant, or billing account.
It loads the exported merged checkpoint, never trains, and saves a receipt after
each generation. Importing it requires no cloud SDK, vLLM, or CUDA.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import time
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import urlsplit

MODEL_RESOURCE = "projects/858144719257/locations/us-west1/models/3003016944107388928@1"
CHECKPOINT_URI = "gs://flipperdev-qwen38-tuning-e1d3332f/oom-diagnostic-full381-1ep/output/postprocess/node-0/checkpoints/final"


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def validate_requests(requests: list[dict[str, Any]], expected_digest: str) -> list[dict[str, Any]]:
    if digest(requests) != expected_digest:
        raise ValueError("Requests do not match the frozen baseline digest")
    if len(requests) != 16:
        raise ValueError("Expected exactly 16 frozen requests")
    seen: set[str] = set()
    tasks: dict[str, dict[str, dict[str, Any]]] = {}
    for request in requests:
        rid = request["request_id"]
        if rid in seen or request["model_resource"] != MODEL_RESOURCE:
            raise ValueError("Duplicate request ID or wrong checkpoint identity")
        seen.add(rid)
        unsigned = {k: v for k, v in request.items() if k != "request_sha256"}
        if digest(unsigned) != request["request_sha256"]:
            raise ValueError("Request receipt hash is inconsistent")
        arm = request["arm"]
        if arm not in ("no_rag", "with_rag"):
            raise ValueError("Unknown comparison arm")
        task = tasks.setdefault(request["task_id"], {})
        if arm in task:
            raise ValueError("Duplicate task arm")
        task[arm] = request
        config = request["generation_config"]
        if config["temperature"] != 0 or config["max_output_tokens"] != 4096:
            raise ValueError("Frozen generation settings changed")
        if any(m["role"] not in ("system", "user") for m in request["messages"]):
            raise ValueError("Unexpected assistant/tool messages in baseline input")
    if len(tasks) != 8:
        raise ValueError("Expected eight paired tasks")
    versions = {r.get("experiment_version", "four_pillars_diagnostic_v1") for r in requests}
    if len(versions) != 1 or not versions <= {"four_pillars_diagnostic_v1", "four_pillars_scaffolded_v2"}:
        raise ValueError("Unknown or mixed experiment versions")
    for arms in tasks.values():
        if set(arms) != {"no_rag", "with_rag"}:
            raise ValueError("Missing paired comparison arm")
        plain, rag = arms["no_rag"]["messages"], arms["with_rag"]["messages"]
        if len(plain) != 2 or len(rag) != 3 or rag[:2] != plain:
            raise ValueError("Prompts differ beyond appended RAG context")
        if versions == {"four_pillars_scaffolded_v2"}:
            scaffold = arms["no_rag"].get("scaffold")
            if not scaffold or scaffold != arms["with_rag"].get("scaffold"):
                raise ValueError("Scaffolds differ between arms")
            source = scaffold.get("application.fam")
            if (not isinstance(source, str) or
                    hashlib.sha256(source.encode()).hexdigest() != scaffold.get("sha256")):
                raise ValueError("Scaffold digest is inconsistent")
            if source not in plain[0]["content"]:
                raise ValueError("Scaffold is not supplied in the shared prompt")
    # Fixed interleaving removes a systematic first-arm warmup/order advantage.
    ordered = []
    for index, (_, arms) in enumerate(sorted(tasks.items())):
        order = ("no_rag", "with_rag") if index % 2 == 0 else ("with_rag", "no_rag")
        ordered.extend(arms[arm] for arm in order)
    return ordered


def split_gcs(uri: str) -> tuple[str, str]:
    parsed = urlsplit(uri)
    if parsed.scheme != "gs" or not parsed.netloc or parsed.query or parsed.fragment:
        raise ValueError("Expected a gs://bucket/path URI")
    return parsed.netloc, parsed.path.lstrip("/")


def checkpoint_objects(blobs: list[Any], prefix: str) -> list[Any]:
    """Only root checkpoint files; omit adapters, logs, and training state."""
    allowed_names = {"config.json", "generation_config.json", "tokenizer.json", "tokenizer_config.json",
        "special_tokens_map.json", "chat_template.jinja", "vocab.json", "merges.txt",
        "model.safetensors.index.json", "preprocessor_config.json", "processor_config.json",
        "video_preprocessor_config.json"}
    chosen = []
    for blob in blobs:
        relative = blob.name.removeprefix(prefix + "/")
        if "/" in relative or relative in (".", "..") or not relative:
            continue
        if relative in allowed_names or (relative.startswith("model-") and relative.endswith(".safetensors")):
            chosen.append(blob)
    names = {PurePosixPath(b.name).name for b in chosen}
    required = {"config.json", "tokenizer_config.json", "tokenizer.json", "model.safetensors.index.json"}
    if not required <= names:
        raise ValueError("Checkpoint is missing configuration, tokenizer, or weight index")
    return sorted(chosen, key=lambda b: b.name)


def run(args: argparse.Namespace) -> None:
    from google.cloud import storage
    client = storage.Client()
    bucket, key = split_gcs(args.requests_uri)
    raw = client.bucket(bucket).blob(key).download_as_text()
    requests = validate_requests([json.loads(line) for line in raw.splitlines() if line.strip()], args.requests_sha256)
    bucket, prefix = split_gcs(CHECKPOINT_URI)
    blobs = checkpoint_objects(list(client.list_blobs(bucket, prefix=prefix + "/")), prefix)
    checkpoint_manifest = [{"name": b.name, "generation": str(b.generation), "size": b.size, "crc32c": b.crc32c} for b in blobs]
    local = Path(args.work_dir)
    model_dir = local / "checkpoint"
    model_dir.mkdir(parents=True, exist_ok=True)
    for blob in blobs:
        dest = model_dir / PurePosixPath(blob.name).name
        # Pin every download to the observed object generation, and verify CRC.
        blob.download_to_filename(str(dest), if_generation_match=int(blob.generation), checksum="crc32c")
    index = json.loads((model_dir / "model.safetensors.index.json").read_text())
    if not set(index["weight_map"].values()) <= {p.name for p in model_dir.glob("*.safetensors")}:
        raise ValueError("Weight index references missing shards")
    config = json.loads((model_dir / "config.json").read_text())
    if config.get("architectures") != ["Qwen3_5ForConditionalGeneration"]:
        raise ValueError("Checkpoint architecture changed; inspect before running")
    from vllm import LLM, SamplingParams
    sampling = SamplingParams(temperature=0.0, max_tokens=4096, seed=0)
    llm = LLM(model=str(model_dir), dtype="bfloat16", max_model_len=8192,
              max_num_seqs=1, gpu_memory_utilization=0.85, enforce_eager=True,
              enable_prefix_caching=False, trust_remote_code=False,
              limit_mm_per_prompt={"image": 0, "video": 0})
    output_bucket, output_prefix = split_gcs(args.output_uri)
    output = client.bucket(output_bucket)
    metadata = {"model_resource": MODEL_RESOURCE, "checkpoint_uri": CHECKPOINT_URI,
                "checkpoint_objects": checkpoint_manifest, "checkpoint_manifest_sha256": digest(checkpoint_manifest),
                "requests_sha256": args.requests_sha256, "training_performed": False,
                "quantization": None, "dtype": "bfloat16", "enable_thinking": False,
                "inference_order": [r["request_id"] for r in requests],
                "runtime": {p: importlib.metadata.version(p) for p in ("vllm", "torch", "transformers")}}
    if "experiment_version" in requests[0]:
        metadata["experiment_version"] = requests[0]["experiment_version"]
        metadata["manifest_owner"] = "harness"
    output.blob(output_prefix + "/runtime.json").upload_from_string(json.dumps(metadata, indent=2), content_type="application/json")
    receipts = []
    for request in requests:
        started = time.perf_counter()
        # The checkpoint's own tokenizer template is applied by vLLM chat().
        result = llm.chat(request["messages"], sampling_params=sampling,
                          chat_template_kwargs={"enable_thinking": False}, use_tqdm=False)[0]
        completion = result.outputs[0]
        receipt = {"request_id": request["request_id"], "model_resource": MODEL_RESOURCE,
                   "request_sha256": request["request_sha256"], "assistant_text": completion.text,
                   "finish_reason": completion.finish_reason,
                   "usage": {"prompt_tokens": len(result.prompt_token_ids), "completion_tokens": len(completion.token_ids)},
                   "elapsed_seconds": time.perf_counter() - started,
                   "checkpoint_manifest_sha256": metadata["checkpoint_manifest_sha256"]}
        receipts.append(receipt)
        output.blob(output_prefix + "/responses.jsonl").upload_from_string(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in receipts), content_type="application/x-ndjson")
        print(json.dumps({"request_id": request["request_id"], "finish_reason": completion.finish_reason,
                          "completed_requests": len(receipts)}), flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--requests-uri", required=True)
    ap.add_argument("--requests-sha256", required=True)
    ap.add_argument("--output-uri", required=True)
    ap.add_argument("--work-dir", default="/tmp/flipperdev-baseline")
    run(ap.parse_args())


if __name__ == "__main__":
    main()
