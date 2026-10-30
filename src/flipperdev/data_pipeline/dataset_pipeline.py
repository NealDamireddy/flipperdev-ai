"""Resumable, split-isolated synthetic dataset pipeline (v1)."""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import urllib.request
from pathlib import Path, PureWindowsPath
from typing import Any
from urllib.parse import urlparse

from flipperdev.config import PROJECT_ROOT
from flipperdev.data_pipeline.pilot_dry_run import (
    DEFAULT_MANIFEST_PATH, RawCandidateSeed, load_corpus_manifest_index,
    verify_and_build_candidate_record, APPROVED_LICENSES, stitch_chatml_messages,
)
from flipperdev.evaluation.held_out_benchmark import SdkSymbolOracle, HELD_OUT_TASK_FAMILIES
from flipperdev.harness.sandbox_tools import run_isolated_ufbt_build
from flipperdev.verification.ufbt_env import DEFAULT_UFBT_STATE_DIR, is_sdk_deployed

SPLITS = {"train", "validation", "test"}
class PipelineError(RuntimeError):
    """Invalid, changed, or incomplete pipeline state."""

def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def _canon(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()

def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix="." + path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def _json(path: Path, value: Any) -> None:
    _write(path, _canon(value) + b"\n")

def _read(path: Path) -> Any:
    try: return json.loads(path.read_text(encoding="utf-8"))
    except Exception as e: raise PipelineError(f"Invalid JSON {path}: {e}") from e

def _resolve(base: Path, value: str) -> Path:
    p = Path(value)
    return (p if p.is_absolute() else base / p).resolve()

def _safe_rel(value: str) -> str:
    p = Path(value)
    if not isinstance(value, str) or not value or "\x00" in value or value in {".", "./"} or p.is_absolute() or PureWindowsPath(value).is_absolute() or PureWindowsPath(value).drive or ".." in p.parts or "\\" in value:
        raise PipelineError(f"Unsafe relative path: {value!r}")
    return p.as_posix()

def _validate_answer_paths(run_dir: Path, cid: str, files: dict[str, Any]) -> None:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", cid):
        raise PipelineError(f"Unsafe candidate ID: {cid!r}")
    root = run_dir / "evidence" / cid / "workspace"
    root.mkdir(parents=True, exist_ok=True)
    resolved_root = root.resolve()
    for value in files:
        rel = _safe_rel(value)
        target = root / rel
        # Reject existing symlink parents that would redirect a later materialization.
        resolved = target.resolve(strict=False)
        try: resolved.relative_to(resolved_root)
        except ValueError as e: raise PipelineError(f"Answer path escapes candidate workspace: {value}") from e

def _answer_hash(files: dict[str, str]) -> str:
    return _sha(_canon(files))

def _code_digest(files: dict[str, str]) -> str:
    # Match the historical exporter digest for cross-export leakage checks.
    from flipperdev.data_pipeline.synthetic_dataset import _answer_digest
    return _answer_digest(files)

def _normalized_answer_digest(files: dict[str, str]) -> str:
    from flipperdev.data_pipeline.pilot_dry_run import _compute_deduplication_hash
    return _compute_deduplication_hash(files)

def _prompt(task: dict[str, Any], seed: dict[str, Any], source_context: dict[str, str]) -> str:
    return ("Implement the assigned Flipper task using only the supplied pinned source context. "
            "Return one JSON object with architectural_explanation and exact_answer_files mapping relative file paths to complete file contents. "
            "Do not invent provenance or license metadata.\nTASK: " + json.dumps(task, sort_keys=True, ensure_ascii=False) +
            "\nPINNED SOURCE FILES: " + json.dumps(source_context, sort_keys=True, ensure_ascii=False))

def _ollama_model_digest(base_url: str, model: str) -> str:
    parsed = urlparse(base_url)
    if parsed.scheme != "http" or parsed.hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise PipelineError("Ollama base_url must be an http localhost URL")
    req = urllib.request.Request(base_url.rstrip("/") + "/api/tags")
    with urllib.request.urlopen(req, timeout=30) as res: tags = json.loads(res.read())
    model_entry = next((m for m in tags.get("models", []) if m.get("name") == model or m.get("model") == model), None)
    digest = model_entry.get("digest") if model_entry else None
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
        raise PipelineError(f"Configured Ollama model ID not found with a content digest: {model}")
    return digest.lower()

def _live_generate(cfg: dict[str, Any], task: dict[str, Any], seed: dict[str, Any], raw_path: Path) -> tuple[dict[str, str], dict[str, Any], bytes]:
    url = str(cfg.get("base_url", "")); parsed = urlparse(url)
    if parsed.scheme != "http" or parsed.hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise PipelineError("Ollama base_url must be an http localhost URL")
    if cfg.get("temperature") != 0 or cfg.get("max_output_tokens") != 8192:
        raise PipelineError("Ollama requires temperature 0 and max_output_tokens 8192")
    manifest = load_corpus_manifest_index(DEFAULT_MANIFEST_PATH)
    source_context = {}
    for sp in seed["source_paths"]:
        if sp not in manifest: raise PipelineError(f"Live source missing from pinned manifest: {sp}")
        path = PROJECT_ROOT / "Momentum-Firmware" / _safe_rel(sp)
        content = path.read_bytes()
        if _sha(content) != manifest[sp]["sha256"]: raise PipelineError(f"Pinned source hash mismatch: {sp}")
        source_context[sp] = content.decode("utf-8")
    prompt = _prompt(task, seed, source_context)
    _write(raw_path.with_suffix(".prompt.txt"), prompt.encode("utf-8"))
    digest = _ollama_model_digest(url, cfg["model"])
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
        raise PipelineError(f"Configured Ollama model ID not found with a content digest: {cfg['model']}")
    requested_digest = cfg.get("model_digest")
    if not isinstance(requested_digest, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", requested_digest):
        raise PipelineError("Ollama config requires model_digest as a 64-character SHA-256")
    if digest.lower() != requested_digest.lower(): raise PipelineError("Ollama model digest does not match configured model_digest")
    metadata_path = raw_path.with_suffix(".metadata.json")
    metadata = {"model": cfg["model"], "model_digest": digest.lower(),
                "prompt_sha256": _sha(prompt.encode()), "temperature": 0, "max_output_tokens": 8192}
    if metadata_path.is_file() and _read(metadata_path) != metadata:
        raise PipelineError("Cached raw response metadata differs from current Ollama model/prompt")
    if not metadata_path.exists(): _json(metadata_path, metadata)
    if raw_path.is_file(): raw = raw_path.read_bytes()
    else:
        body = {"model": cfg["model"], "prompt": prompt, "stream": False,
                "options": {"temperature": 0, "num_predict": 8192}}
        req = urllib.request.Request(url.rstrip("/") + "/api/generate", data=_canon(body),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=180) as res: raw = res.read()
        _write(raw_path, raw)
    envelope = json.loads(raw)
    response = envelope.get("response", "")
    try:
        parsed_response = json.loads(response)
        files = parsed_response["exact_answer_files"]
    except Exception as e: raise PipelineError(f"Model did not return exact_answer_files JSON: {e}") from e
    if not isinstance(files, dict) or not files or any(not isinstance(v, str) for v in files.values()):
        raise PipelineError("Generated exact_answer_files must be a nonempty string mapping")
    if envelope.get("model") != cfg["model"]:
        raise PipelineError("Ollama response model does not match configured exact model ID")
    return {**files}, {"model": cfg["model"], "model_digest": digest.lower(),
                   "raw_metadata_sha256": _sha(metadata_path.read_bytes()), "base_url": url, "temperature": 0,
                   "max_output_tokens": 8192, "prompt_sha256": _sha(prompt.encode()), "response_sha256": _sha(raw),
                   "architectural_explanation": parsed_response.get("architectural_explanation", "")}, raw

def verify_candidate(seed: dict[str, Any], *, evidence_dir: Path) -> dict[str, Any]:
    """Injectable gate seam; default invokes existing compile/provenance/resource gates."""
    evidence_dir.mkdir(parents=True, exist_ok=True)
    manifest = load_corpus_manifest_index(DEFAULT_MANIFEST_PATH)
    from flipperdev.config import load_firmware_pin
    pin = load_firmware_pin()
    if pin.momentum.sdk is None or not is_sdk_deployed(DEFAULT_UFBT_STATE_DIR, pin.momentum.sdk):
        raise PipelineError("Pinned SDK is not deployed and verified in the configured uFBT state")
    sdk_state = _read(DEFAULT_UFBT_STATE_DIR / "current" / "ufbt_state.json")
    sdk_archive = Path(sdk_state.get("file_path", ""))
    if not sdk_archive.is_file() or _sha(sdk_archive.read_bytes()) != pin.momentum.sdk.sha256:
        raise PipelineError("Deployed SDK archive does not match the pinned SHA-256")
    record = verify_and_build_candidate_record(RawCandidateSeed.model_validate(seed), manifest,
                                                SdkSymbolOracle(), set())
    normalized = record.model_dump(mode="json")
    rejection_reasons = list(normalized.get("rejection_reasons", []))
    fresh_build = None
    files = seed.get("exact_answer_files", {})
    if "application.fam" in files and any(name.endswith((".c", ".h")) for name in files):
        workspace = evidence_dir / "workspace"
        workspace.mkdir(parents=True, exist_ok=True)
        root = workspace.resolve()
        for name, content in files.items():
            rel = _safe_rel(name); target = (workspace / rel).resolve(strict=False)
            try: target.relative_to(root)
            except ValueError as e: raise PipelineError(f"Unsafe answer path during materialization: {name}") from e
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        source_hashes = {name: _sha((workspace / name).read_bytes()) for name in sorted(files)}
        fresh_build = run_isolated_ufbt_build(workspace, state_dir=DEFAULT_UFBT_STATE_DIR)
        _write(evidence_dir / "fresh_build.stdout.log", str(fresh_build.get("compiler_output_tail", "")).encode())
        _json(evidence_dir / "fresh_build.json", {k: v for k, v in fresh_build.items() if k != "compiler_output_tail"})
        if not fresh_build.get("success"):
            rejection_reasons.append("FRESH_RETAINED_BUILD_FAILED")
        norm_ver = normalized.setdefault("verification", {})
        norm_ver["ufbt_build_ran"] = True
        norm_ver["ufbt_build_succeeded"] = bool(fresh_build.get("success"))
        norm_ver["fap_artifacts"] = fresh_build.get("fap_artifacts", [])
        normalized["rejection_reasons"] = rejection_reasons
        normalized["accepted"] = bool(normalized.get("accepted")) and bool(fresh_build.get("success"))
    else:
        source_hashes = {name: _sha(content.encode("utf-8")) for name, content in sorted(files.items())}
    # Keep machine/session-specific build paths and timing out of deterministic release data.
    verification = normalized.get("verification", {})
    for key in ("duration_seconds", "elapsed_seconds", "workspace", "build_dir", "log_path"):
        verification.pop(key, None)
    evidence = {"candidate_id": seed["candidate_id"], "source_hashes": source_hashes,
                "sdk_archive_sha256": pin.momentum.sdk.sha256,
                "fresh_build": fresh_build, "record": normalized}
    _json(evidence_dir / "verification_evidence.json", evidence)
    return {"accepted": bool(normalized.get("accepted")),
            "rejection_reasons": normalized.get("rejection_reasons", []),
            "record": normalized, "evidence": evidence}

def _evidence_hash(path: Path) -> str:
    return _sha(path.read_bytes())

def _directory_hashes(root: Path) -> dict[str, str]:
    if not root.is_dir(): return {}
    return {p.relative_to(root).as_posix(): _sha(p.read_bytes()) for p in sorted(root.rglob("*")) if p.is_file()}

def _prior_leaks(split: str, family: str, seed: dict[str, Any], prior: list[dict[str, Any]]) -> bool:
    seed_files = seed.get("exact_answer_files", {})
    seed_sources = set(seed.get("source_paths", []))
    seed_instruction = _normalized(seed.get("developer_prompt", ""))
    for old in prior:
        meta = old.get("metadata", {})
        if split == old.get("split"): continue
        old_sources = set(old.get("source_paths", meta.get("source_paths", [])))
        old_family = old.get("task_family", meta.get("task_family"))
        old_files = old.get("exact_answer_files", meta.get("exact_answer_files", {}))
        old_hash = old.get("answer_sha256", old.get("code_hash", meta.get("code_hash")))
        answer_match = (_normalized_answer_digest(seed_files) == _normalized_answer_digest(old_files)) if old_files else old_hash in {_answer_hash(seed_files), _code_digest(seed_files)}
        instructions = [_normalized(m.get("content", "")) for m in old.get("messages", []) if m.get("role") == "user"]
        if family == old_family or seed_sources & old_sources or answer_match or seed_instruction in instructions: return True
    return False

def _release_record(record: dict[str, Any]) -> dict[str, Any]:
    """Remove build-output identity that can vary across valid fresh SDK builds."""
    result = json.loads(_canon(record))
    verification = result.get("verification")
    if isinstance(verification, dict) and "fap_artifacts" in verification:
        verification.pop("fap_artifacts", None)
        verification["build_artifacts_retained_in_run_evidence"] = True
    return result

def _snapshot_inputs(config: dict[str, Any], cp: Path, config_path: Path, base: Path,
                     assignment_path: Path, pin_path: Path, manifest_path: Path,
                     candidates_path: Path | None) -> dict[str, str]:
    paths = {"config": config_path, "assignment": assignment_path, "firmware_pin": pin_path,
             "source_manifest": manifest_path}
    if candidates_path: paths["replay_candidates"] = candidates_path
    paths["pipeline_code"] = Path(__file__).resolve()
    paths["verifier_code"] = Path(__file__).with_name("pilot_dry_run.py").resolve()
    paths["build_code"] = (PROJECT_ROOT / "src/flipperdev/harness/sandbox_tools.py").resolve()
    pinned_license = PROJECT_ROOT / "Momentum-Firmware/LICENSE"
    if pinned_license.is_file(): paths["upstream_license"] = pinned_license
    assignment = _read(assignment_path)
    assigned = sorted({str(s) for row in assignment.get("families", []) for s in row.get("sources", [])})
    for sp in assigned:
        sp = _safe_rel(sp)
        source = PROJECT_ROOT / "Momentum-Firmware" / sp
        if not source.is_file(): raise PipelineError(f"Assigned pinned source missing: {sp}")
        paths["source:" + sp] = source
    for directory in config.get("prior_exports", []):
        root = _resolve(base, directory)
        if not root.is_dir(): raise PipelineError(f"Prior export directory missing: {root}")
        for p in sorted(root.rglob("*.jsonl")):
            paths[f"prior:{len(paths)}:{p.relative_to(root).as_posix()}"] = p
    for k, p in paths.items():
        if not p.is_file(): raise PipelineError(f"Frozen input missing: {k}: {p}")
    return {k: _sha(p.read_bytes()) for k, p in sorted(paths.items())}

def _normalized(text: str) -> str:
    return re.sub(r"\s+", " ", text.casefold()).strip()

def _leak_text(seed: dict[str, Any]) -> str:
    files = seed.get("exact_answer_files", {})
    broken = seed.get("initial_broken_files", {})
    return "\n".join([str(seed.get("developer_prompt", "")), str(seed.get("architectural_explanation", "")),
                       *[str(x) for x in files.values()], *[str(x) for x in broken.values()]])

def _check_reserved(seed: dict[str, Any], family: str) -> None:
    text = _leak_text(seed)
    if family in HELD_OUT_TASK_FAMILIES: raise PipelineError(f"Reserved held-out family contamination: {family}")
    for meta in HELD_OUT_TASK_FAMILIES.values():
        for path in meta.get("reserved_paths", []):
            if any(p == path or p.startswith(path.rstrip("/") + "/") for p in seed.get("source_paths", [])):
                raise PipelineError(f"Reserved held-out source path contamination: {path}")
        for symbol in meta.get("reserved_symbols", []):
            if re.search(r"\b" + re.escape(symbol) + r"\b", text):
                raise PipelineError(f"Reserved held-out identifier contamination: {symbol}")

def _review_rows(path: Path | None) -> dict[str, dict[str, Any]]:
    if path is None or not path.exists(): return {}
    result = {}
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip(): continue
        try: row = json.loads(line)
        except Exception as e: raise PipelineError(f"Bad review row {n}: {e}") from e
        cid = row.get("candidate_id")
        if not cid or cid in result: raise PipelineError(f"Missing/duplicate review candidate_id at line {n}")
        result[cid] = row
    return result

def run_pipeline(config_path: Path, run_dir: Path, *, stop_after: str | None = None) -> dict:
    config_path = Path(config_path).resolve(); run_dir = Path(run_dir).resolve()
    if stop_after not in {None, "generated", "verified"}: raise PipelineError("stop_after must be generated or verified")
    cfg = _read(config_path)
    if cfg.get("schema_version") != 1: raise PipelineError("config schema_version must be 1")
    base = config_path.parent
    ap = _resolve(base, cfg["assignment"]); pinp = _resolve(base, cfg["firmware_pin"])
    from flipperdev.config import load_firmware_pin as _load_pin
    if _load_pin(pinp) != _load_pin():
        raise PipelineError("Configured firmware pin differs from the pin used by the existing verifier")
    mp = _resolve(base, cfg.get("source_manifest", DEFAULT_MANIFEST_PATH.as_posix()))
    if mp != DEFAULT_MANIFEST_PATH.resolve():
        raise PipelineError("source_manifest override is unsupported; verifier uses the pinned default manifest")
    gen = cfg["generation"]
    replay = gen.get("mode") == "replay"
    candidates = _resolve(base, gen["candidates"]) if replay else None
    review_path = _resolve(base, cfg["reviews"]) if cfg.get("reviews") else None
    assignment = _read(ap); tasks = assignment.get("families")
    if not isinstance(tasks, list) or not tasks: raise PipelineError("assignment.families must be nonempty")
    ids = set(); families = {}
    for task in tasks:
        cid, fam, split = task.get("candidate_id"), task.get("family"), task.get("split")
        if (not isinstance(cid, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", cid) or cid in ids
                or not isinstance(fam, str) or not fam.strip() or split not in SPLITS
                or not isinstance(task.get("behavior"), str) or not task["behavior"].strip()
                or not isinstance(task.get("sources"), list) or not task["sources"]
                or any(not isinstance(s, str) or not s for s in task["sources"])):
            raise PipelineError(f"Invalid/duplicate assignment row: {task}")
        ids.add(cid); families[cid] = task
        for s in task["sources"]: _safe_rel(str(s))
    run_dir.mkdir(parents=True, exist_ok=True)
    with (run_dir / ".pipeline.lock").open("a+b") as lock:
        try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as e: raise PipelineError("Another writer owns this run directory") from e
        cp = run_dir / "checkpoint.json"
        input_hashes = _snapshot_inputs(cfg, cp, config_path, base, ap, pinp, mp, candidates)
        state = _read(cp) if cp.exists() else {"schema_version": 1, "inputs": input_hashes, "candidates": {}, "reviews": {}}
        if state.get("inputs") != input_hashes: raise PipelineError("Frozen inputs changed; start a new run directory")
        manifest = load_corpus_manifest_index(mp)
        from flipperdev.config import load_firmware_pin
        pinned = load_firmware_pin(pinp)
        for task in tasks:
            for sp in task["sources"]:
                if sp not in manifest: raise PipelineError(f"Assigned source absent from pinned manifest: {sp}")
                source_file = PROJECT_ROOT / "Momentum-Firmware" / _safe_rel(sp)
                record = manifest[sp]
                if (record.get("source_repo") != "Momentum-Firmware" or record.get("repo_key") != "momentum"
                        or record.get("git_commit") != pinned.momentum.git_commit
                        or record.get("pin_version") != pinned.pin_version
                        or record.get("license") not in APPROVED_LICENSES):
                    raise PipelineError(f"Assigned source provenance/license differs from pin: {sp}")
                if not source_file.is_file() or _sha(source_file.read_bytes()) != record["sha256"]:
                    raise PipelineError(f"Assigned source does not match pinned manifest: {sp}")
        replay_rows = {}
        if replay:
            for n, line in enumerate(candidates.read_text(encoding="utf-8").splitlines(), 1):
                if line.strip():
                    row = json.loads(line); cid = row.get("seed", {}).get("candidate_id")
                    if not cid or cid in replay_rows: raise PipelineError(f"Invalid/duplicate replay candidate at line {n}")
                    replay_rows[cid] = row
            if set(replay_rows) != ids: raise PipelineError("Replay rows must exactly match assigned candidate IDs")
        reserved = set(HELD_OUT_TASK_FAMILIES)
        prior = []
        for directory in cfg.get("prior_exports", []):
            d = _resolve(base, directory)
            for f in d.glob("*.jsonl"):
                for line in f.read_text(encoding="utf-8").splitlines():
                    if line.strip(): prior.append(json.loads(line))
        # Fail closed on source-family and reserved identifier/path contamination.
        assigned_source = {}
        assigned_family = {}
        for t in tasks:
            assigned_family.setdefault(t["family"], set()).add(t["split"])
            for source in t["sources"]:
                assigned_source.setdefault(source, set()).add(t["split"])
        if any(len(splits) > 1 for splits in assigned_source.values()): raise PipelineError("Source path crosses assigned splits")
        if any(len(splits) > 1 for splits in assigned_family.values()): raise PipelineError("Source family crosses assigned splits")
        for cid, task in families.items():
            for old in prior:
                old_split = old.get("split")
                old_sources = old.get("source_paths", old.get("metadata", {}).get("source_paths", []))
                old_family = old.get("task_family", old.get("metadata", {}).get("task_family"))
                if task["split"] != old_split and (task["family"] == old_family or set(task["sources"]) & set(old_sources)):
                    raise PipelineError(f"Prior export family/source leakage: {cid}")
        for cid, t in families.items():
            if t["family"] in reserved or any(str(x).casefold() in str(t).casefold() for x in reserved):
                raise PipelineError(f"Reserved held-out family contamination: {cid}")
            _check_reserved({"source_paths": t["sources"], "developer_prompt": t["behavior"],
                             "exact_answer_files": {}, "initial_broken_files": {}}, t["family"])
        if replay:
            preflight = []
            for cid, task in sorted(families.items()):
                seed = replay_rows[cid].get("seed", {})
                if seed.get("candidate_id") != cid or seed.get("task_family") != task["family"] or set(seed.get("source_paths", [])) != set(task["sources"]):
                    raise PipelineError(f"Replay identity/family/sources differ from assignment for {cid}")
                _check_reserved(seed, task["family"])
                preflight.append((cid, task["split"], task["family"], seed, _leak_text(seed)))
                if _prior_leaks(task["split"], task["family"], seed, prior):
                    raise PipelineError(f"Prior export leakage: {cid}")
            for i, a in enumerate(preflight):
                for b in preflight[i + 1:]:
                    if a[1] != b[1] and (a[2] == b[2] or set(a[3].get("source_paths", [])) & set(b[3].get("source_paths", [])) or _normalized_answer_digest(a[3].get("exact_answer_files", {})) == _normalized_answer_digest(b[3].get("exact_answer_files", {})) or _normalized(a[3].get("developer_prompt", "")) == _normalized(b[3].get("developer_prompt", ""))):
                        raise PipelineError(f"Cross-split leakage: {a[0]} / {b[0]}")
        for cid, task in sorted(families.items()):
            rowstate = state["candidates"].setdefault(cid, {})
            if gen.get("mode") == "ollama" and rowstate.get("generated"):
                current_digest = _ollama_model_digest(str(gen.get("base_url", "")), str(gen.get("model", "")))
                stored_digest = rowstate["generated"].get("generator", {}).get("model_digest")
                if current_digest != str(gen.get("model_digest", "")).lower() or current_digest != stored_digest:
                    raise PipelineError("Ollama model digest changed since generation")
            if not rowstate.get("generated"):
                if replay:
                    rr = replay_rows[cid]; seed = rr.get("seed"); split = rr.get("split")
                    if split != task["split"]: raise PipelineError(f"Split mismatch for {cid}")
                    if not isinstance(seed, dict): raise PipelineError(f"Replay seed missing for {cid}")
                    if seed.get("candidate_id") != cid or seed.get("task_family") != task["family"]:
                        raise PipelineError(f"Replay identity/family differs from assignment for {cid}")
                    if set(seed.get("source_paths", [])) != set(task["sources"]):
                        raise PipelineError(f"Replay sources differ from assignment for {cid}")
                    generator_meta = {"original": rr.get("generator", {}), "pipeline_stage": "replay"}
                    raw = _canon(rr)
                elif gen.get("mode") == "ollama":
                    from flipperdev.config import load_firmware_pin
                    pin = load_firmware_pin(pinp)
                    source_rows = [manifest[sp] for sp in task["sources"] if sp in manifest]
                    if len(source_rows) != len(task["sources"]): raise PipelineError(f"Live source missing from manifest: {cid}")
                    licenses = {str(r["license"]) for r in source_rows}
                    if len(licenses) != 1: raise PipelineError(f"Mixed source licenses cannot form one seed: {cid}")
                    seed = {"candidate_id": cid, "bucket": str(task.get("bucket", "B")),
                            "task_category": str(task.get("task_category", "furi_hal_api_usage")),
                            "task_family": task["family"], "origin_type": "pinned_corpus",
                            "source_repo": "Momentum-Firmware", "repo_key": "momentum",
                            "source_paths": task["sources"], "git_commit": pin.momentum.git_commit,
                            "git_blob_shas": {sp: manifest[sp]["git_blob_sha"] for sp in task["sources"]},
                            "sha256_hashes": {sp: manifest[sp]["sha256"] for sp in task["sources"]},
                            "license": next(iter(licenses)), "pin_version": pin.pin_version,
                            "developer_prompt": task["behavior"], "architectural_explanation": "",
                            "exact_answer_files": {}}
                    files, generator_meta, raw = _live_generate(gen, task, seed, run_dir / "raw" / f"{cid}.json")
                    seed.update({"architectural_explanation": generator_meta.pop("architectural_explanation", ""),
                                 "exact_answer_files": files})
                else: raise PipelineError("generation.mode must be replay or ollama")
                _write(run_dir / "raw" / f"{cid}.json", raw)
                if replay: seed = dict(seed)
                files = seed.get("exact_answer_files")
                if not isinstance(files, dict) or not files: raise PipelineError(f"No answer files for {cid}")
                for path in files: _safe_rel(path)
                parsed = _canon(seed)
                _write(run_dir / "generated" / f"{cid}.json", parsed)
                rowstate["generated"] = {"raw_sha256": _sha(raw), "parsed_sha256": _sha(parsed), "generator": generator_meta}
                _json(cp, state)
            else:
                p = run_dir / "generated" / f"{cid}.json"
                if not p.is_file() or _sha(p.read_bytes()) != rowstate["generated"]["parsed_sha256"]:
                    raise PipelineError(f"Generated checkpoint corrupted: {cid}")
                raw_file = run_dir / "raw" / f"{cid}.json"
                if not raw_file.is_file() or _sha(raw_file.read_bytes()) != rowstate["generated"]["raw_sha256"]:
                    raise PipelineError(f"Raw generation checkpoint corrupted: {cid}")
                prompt_hash = rowstate["generated"].get("generator", {}).get("prompt_sha256")
                if prompt_hash:
                    prompt_file = raw_file.with_suffix(".prompt.txt")
                    if not prompt_file.is_file() or _sha(prompt_file.read_bytes()) != prompt_hash:
                        raise PipelineError(f"Generation prompt snapshot corrupted: {cid}")
                metadata_hash = rowstate["generated"].get("generator", {}).get("raw_metadata_sha256")
                if metadata_hash:
                    metadata_file = raw_file.with_suffix(".metadata.json")
                    if not metadata_file.is_file() or _sha(metadata_file.read_bytes()) != metadata_hash:
                        raise PipelineError(f"Raw generation metadata corrupted: {cid}")
            seed = _read(run_dir / "generated" / f"{cid}.json")
            if seed.get("candidate_id") != cid or seed.get("task_family") != task["family"] or set(seed.get("source_paths", [])) != set(task["sources"]):
                raise PipelineError(f"Generated identity/family/sources differ from assignment for {cid}")
            _validate_answer_paths(run_dir, cid, seed.get("exact_answer_files", {}))
            _validate_answer_paths(run_dir, cid, seed.get("initial_broken_files", {}))
            _check_reserved(seed, task["family"])
            if _prior_leaks(task["split"], task["family"], seed, prior):
                raise PipelineError(f"Prior export leakage: {cid}")
            if stop_after == "generated": continue
            if not rowstate.get("verified"):
                result = verify_candidate(seed, evidence_dir=run_dir / "evidence" / cid)
                record = result.get("record", result)
                evidence = result.get("evidence")
                if evidence is not None: _json(run_dir / "evidence" / cid / "verification_evidence.json", evidence)
                rec_bytes = _canon(record) + b"\n"
                _write(run_dir / "verified" / f"{cid}.json", rec_bytes)
                rowstate["verified"] = {"sha256": _sha(rec_bytes), "accepted": bool(result.get("accepted", record.get("accepted"))),
                                         "rejection_reasons": result.get("rejection_reasons", record.get("rejection_reasons", [])),
                                         "evidence_files": _directory_hashes(run_dir / "evidence" / cid)}
                _json(cp, state)
            else:
                p = run_dir / "verified" / f"{cid}.json"
                if not p.is_file() or _sha(p.read_bytes()) != rowstate["verified"]["sha256"]:
                    raise PipelineError(f"Verification checkpoint corrupted: {cid}")
                if _directory_hashes(run_dir / "evidence" / cid) != rowstate["verified"].get("evidence_files", {}):
                    raise PipelineError(f"Verification evidence corrupted: {cid}")
        if stop_after == "generated": return {"status": "generated", "generated": len(ids), "verified": 0}
        # Cross-split family/source/answer/instruction checks include prior releases.
        all_rows = []
        for cid, task in sorted(families.items()):
            seed = _read(run_dir / "generated" / f"{cid}.json")
            text = _leak_text(seed)
            if task["family"] in reserved or any(r in text for r in reserved): raise PipelineError(f"Held-out identifier leakage: {cid}")
            for p in seed.get("source_paths", []):
                _safe_rel(p)
                if p not in manifest: raise PipelineError(f"Source absent from pinned manifest: {p}")
            all_rows.append((cid, task["split"], task["family"], seed, text))
        for i, a in enumerate(all_rows):
            for b in all_rows[i+1:]:
                same_answer = _normalized_answer_digest(a[3]["exact_answer_files"]) == _normalized_answer_digest(b[3]["exact_answer_files"])
                same_instruction = _normalized(a[3].get("developer_prompt", "")) == _normalized(b[3].get("developer_prompt", ""))
                if a[1] != b[1] and (a[2] == b[2] or set(a[3].get("source_paths", [])) & set(b[3].get("source_paths", [])) or same_answer or same_instruction):
                    raise PipelineError(f"Cross-split leakage: {a[0]} / {b[0]}")
        for cid, split, family, seed, text in all_rows:
            if _prior_leaks(split, family, seed, prior):
                raise PipelineError(f"Prior export leakage: {cid}")
        if stop_after == "verified": return {"status": "verified", "generated": len(ids), "verified": len(ids)}
        # Review intake can only append immutable review decisions.
        reviews = _review_rows(review_path)
        for cid, old in state.get("reviews", {}).items():
            if reviews.get(cid) != old: raise PipelineError(f"Applied review changed for {cid}; use a new run")
            old_evidence = _resolve(review_path.parent, str(old.get("evidence_path", ""))) if review_path else None
            if old_evidence is None or not old_evidence.is_file() or _evidence_hash(old_evidence) != old.get("evidence_sha256"):
                raise PipelineError(f"Applied review evidence changed or missing: {cid}")
        pending = {k: v for k, v in reviews.items() if k not in state.get("reviews", {})}
        for cid, review in pending.items():
            if cid not in families: raise PipelineError(f"Review for unassigned candidate {cid}")
            seed = _read(run_dir / "generated" / f"{cid}.json"); answer_sha = _answer_hash(seed["exact_answer_files"])
            if review.get("answer_sha256") != answer_sha: raise PipelineError(f"Review answer hash mismatch: {cid}")
            reviewer = str(review.get("reviewer", "")).strip(); reasons = review.get("reasons")
            if not reviewer or review.get("verdict") not in {"accepted", "rejected"} or not isinstance(reasons, list): raise PipelineError(f"Invalid review: {cid}")
            ev = _resolve(review_path.parent, str(review.get("evidence_path", "")))
            try: ev.relative_to(review_path.parent.resolve())
            except ValueError:
                try: ev.relative_to(PROJECT_ROOT.resolve())
                except ValueError as e: raise PipelineError("Review evidence must remain within the review directory or project root") from e
            if not ev.is_file() or _evidence_hash(ev) != review.get("evidence_sha256"): raise PipelineError(f"Review evidence hash invalid: {cid}")
            if review["verdict"] == "accepted":
                generator = state["candidates"][cid]["generated"].get("generator", {})
                generator_session = generator.get("session_id") or generator.get("original", {}).get("session_id")
                binding = {sp: manifest[sp]["sha256"] for sp in seed.get("source_paths", []) if sp in manifest}
                if not reviewer or reviewer == generator_session or review.get("source_binding") != binding:
                    raise PipelineError(f"Accepted review must be independent and source-bound: {cid}")
                if not state["candidates"][cid]["verified"]["accepted"]: raise PipelineError(f"Automated failure cannot be accepted: {cid}")
            state.setdefault("reviews", {})[cid] = review
        _json(cp, state)
        if set(state.get("reviews", {})) != ids:
            return {"status": "awaiting_review", "generated": len(ids), "verified": len(ids),
                    "reviewed": len(state.get("reviews", {})), "accepted": 0, "rejected": 0}
        # Re-validate every immutable review on every resume.
        for cid, review in state["reviews"].items():
            seed = _read(run_dir / "generated" / f"{cid}.json")
            if review.get("answer_sha256") != _answer_hash(seed["exact_answer_files"]): raise PipelineError(f"Stored review stale: {cid}")
        rejected = [cid for cid, r in state["reviews"].items() if r["verdict"] == "rejected"]
        accepted = [cid for cid, r in state["reviews"].items() if r["verdict"] == "accepted"]
        if len(accepted) + len(rejected) != len(ids): raise PipelineError("All candidates require independent review dispositions")
        return _publish(run_dir, all_rows, state, input_hashes, manifest)

def _publish(run_dir: Path, rows: list, state: dict, inputs: dict, manifest: dict) -> dict:
    stage = run_dir / ".release-staging"
    if stage.exists(): shutil.rmtree(stage)
    stage.mkdir()
    split_rows = {s: [] for s in SPLITS}; attribution = {}
    rejected_records = []
    for cid, split, family, seed, _ in rows:
        rec = _read(run_dir / "verified" / f"{cid}.json")
        review = state["reviews"][cid]
        if review["verdict"] == "rejected":
            rejected_records.append({"candidate_id": cid, "split": split, "task_family": family,
                                     "answer_sha256": _answer_hash(seed["exact_answer_files"]),
                                     "reasons": review["reasons"], "review_sha256": _sha(_canon(review))})
            continue
        out = _release_record(rec); out.update({"candidate_id": cid, "split": split, "task_family": family,
                                    "exact_answer_files": seed["exact_answer_files"],
                                    "source_paths": sorted(seed["source_paths"]),
                                    "messages": stitch_chatml_messages(seed["developer_prompt"], seed["architectural_explanation"], seed["exact_answer_files"], seed.get("initial_broken_files") or None),
                                    "answer_sha256": _answer_hash(seed["exact_answer_files"]),
                                    "review_sha256": _sha(_canon(state["reviews"][cid]))})
        split_rows[split].append(out)
        for sp in seed["source_paths"]:
            source = manifest[sp]
            attribution[sp] = {"sha256": source["sha256"], "git_blob_sha": source["git_blob_sha"],
                               "git_commit": source["git_commit"], "source_repo": source["source_repo"],
                               "license": source["license"], "license_basis": source.get("license_basis", ""),
                               "copyright_notice": source.get("copyright_notice")}
    license_file = PROJECT_ROOT / "Momentum-Firmware/LICENSE"
    if license_file.is_file():
        license_bytes = license_file.read_bytes()
        _write(stage / "licenses" / "Momentum-Firmware-LICENSE", license_bytes)
        attribution["LICENSE"] = {"sha256": _sha(license_bytes), "license": "GPL-3.0",
                                  "source_repo": "Momentum-Firmware", "git_commit": next(iter(manifest.values())).get("git_commit") if manifest else ""}
    for split, data in split_rows.items():
        _write(stage / f"{split}.jsonl", b"".join(_canon(r) + b"\n" for r in sorted(data, key=lambda x: x["candidate_id"])))
    _write(stage / "rejected.jsonl", b"".join(_canon(r) + b"\n" for r in sorted(rejected_records, key=lambda x: x["candidate_id"])))
    _json(stage / "sources_licenses.json", attribution)
    files = _directory_hashes(stage)
    _json(stage / "manifest.json", {"schema_version": 1, "inputs": inputs, "candidate_ids": sorted(r[0] for r in rows),
                                    "generator_versions": {cid: state["candidates"][cid]["generated"]["generator"] for cid, *_ in rows},
                                    "verification_hashes": {cid: _sha(_canon(_release_record(_read(run_dir / "verified" / f"{cid}.json")))) for cid, *_ in rows},
                                    "review_hashes": {cid: _sha(_canon(state["reviews"][cid])) for cid, *_ in rows},
                                    "files_sha256": files})
    release = run_dir / "release"
    if release.exists():
        old = _directory_hashes(release)
        new = _directory_hashes(stage)
        if old != new: raise PipelineError("Existing release differs from deterministic rebuild")
        shutil.rmtree(stage)
    else: os.replace(stage, release)
    return {"status": "complete", "generated": len(rows), "verified": len(rows), "reviewed": len(rows),
            "accepted": len(rows) - len(rejected_records), "rejected": len(rejected_records), "release": str(release)}

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--config", type=Path, required=True); p.add_argument("--run-dir", type=Path, required=True)
    p.add_argument("--stop-after", choices=["generated", "verified"]); a = p.parse_args()
    try: print(json.dumps(run_pipeline(a.config, a.run_dir, stop_after=a.stop_after), sort_keys=True)); return 0
    except PipelineError as e: print(f"PipelineError: {e}", file=sys.stderr); return 2

if __name__ == "__main__": raise SystemExit(main())
