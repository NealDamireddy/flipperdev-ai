"""CPU-only preparation and staged scoring for the scaffolded v2 experiment.

The v1 implementation and artifacts remain untouched. A harness-owned manifest
is an experimental control, never a model manifest-generation success. No cloud
SDK, inference, deployment or training is invoked by this module.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import tree_sitter_c as tsc
from tree_sitter import Language, Parser

from flipperdev.config import load_firmware_pin
from flipperdev.data_pipeline.fam_parser import FlipperAppType, parse_fam_source
from flipperdev.evaluation.four_pillars import MODEL, OUTPUT_RULE, digest, file_digest, read_jsonl, write_json
from flipperdev.evaluation.held_out_benchmark import SdkSymbolOracle
from flipperdev.harness.resource_diagnostics import analyze_workspace_resources
from flipperdev.harness.sandbox_tools import run_isolated_ufbt_build

VERSION = "four_pillars_scaffolded_v2"
PROFILE_FIELDS = {"appid", "name", "apptype", "entry_point", "stack_size", "fap_category", "requires"}
IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")
C_PARSER = Parser(Language(tsc.language()))
OUTPUT_CONTRACT = """This is a scaffolded C-knowledge evaluation. The harness owns application.fam.
Any task-text request to return application.fam is satisfied by the supplied scaffold.
Return only one complete file, exactly in this form, with a closed code fence:
### `main.c`
```c
// Your complete C source
```
Do not return a manifest, other files, or explanatory prose. Do not invoke tools.
Define the supplied entry point as a non-static int32_t function with one void* parameter.
Preserve the task's behavior and assertions. The supplied manifest is fixed; retrieved
firmware manifests, icons, plugins, library declarations and assets cannot replace it.
"""


def stage(status: str, **details: Any) -> dict[str, Any]:
    return {"status": status, **details}


def inspect_manifest(source: str) -> tuple[dict[str, Any], Any | None]:
    """Distinguish FAM language validity from this experiment's narrow profile."""
    try:
        apps = parse_fam_source(source, "application.fam")
    except ValueError as exc:
        return {"manifest_syntax": stage("fail", error=str(exc)),
                "manifest_profile": stage("blocked", reason="FAM parsing failed")}, None
    errors = []
    app = apps[0] if len(apps) == 1 else None
    if app is None or app.apptype != FlipperAppType.EXTERNAL:
        errors.append("Exactly one FlipperAppType.EXTERNAL App is required")
    if app:
        extra = sorted(set(app.explicit_fields) - PROFILE_FIELDS)
        if extra:
            errors.append(f"Fields outside scaffold profile: {extra}")
        if not app.entry_point or not IDENTIFIER.fullmatch(app.entry_point):
            errors.append("entry_point must be a C identifier")
        if not 1 <= app.stack_size <= 16384:
            errors.append("stack_size must be between 1 and 16384 bytes")
    return {"manifest_syntax": stage("pass", source="harness"),
            "manifest_profile": stage("fail" if errors else "pass", errors=errors, source="harness")}, app


def make_scaffold(request: dict[str, Any]) -> dict[str, str]:
    """Use only frozen model-visible input, never evaluator answers or labels."""
    task = request["task_id"]
    if not re.fullmatch(r"[a-z0-9_]+", task):
        raise ValueError("Unsafe task ID")
    prompt = request["messages"][1]["content"]
    initial = re.search(r"Initial file `application\.fam`:\n```\n(.*?)\n```", prompt, re.S)
    if initial:
        manifest = initial[1]
        origin = "preserved_initial_manifest"
    else:
        manifest = (f'App(\n    appid="eval_{task}",\n    name="Baseline",\n'
                    '    apptype=FlipperAppType.EXTERNAL,\n'
                    '    entry_point="baseline_app",\n    stack_size=4096,\n)\n')
        origin = "task_independent_template"
    stages, app = inspect_manifest(manifest)
    if any(s["status"] != "pass" for s in stages.values()):
        raise ValueError(f"Invalid scaffold: {stages}")
    return {"application.fam": manifest, "entry_point": app.entry_point,
            "sha256": hashlib.sha256(manifest.encode()).hexdigest(), "origin": origin}


def make_request(original: dict[str, Any], scaffold: dict[str, str]) -> dict[str, Any]:
    request = json.loads(json.dumps(original))
    system = request["messages"][0]["content"]
    if system.count(OUTPUT_RULE) != 1:
        raise ValueError("Unrecognized v1 output contract")
    request["messages"][0]["content"] = system.replace(OUTPUT_RULE, OUTPUT_CONTRACT) + (
        f"\nFixed entry point: {scaffold['entry_point']}\n"
        f"Harness-owned application.fam (reference only):\n```python\n{scaffold['application.fam']}\n```"
    )
    request["experiment_version"] = VERSION
    request["scaffold"] = scaffold
    request.pop("request_sha256")
    request["request_sha256"] = digest(request)
    return request


def extract_files(text: str) -> tuple[dict[str, str], dict[str, Any]]:
    """Recover closed, unambiguous named blocks while scoring the strict wrapper.

    Duplicate files are never selected. Unclosed blocks are never repaired. Paths
    and extra files are reported, never written. Filename-labelled fences are
    recoverable diagnostics, but do not pass the requested heading format.
    """
    if len(text.encode()) > 200_000:
        return {}, stage("fail", errors=["Response exceeds 200000 bytes"])
    found: dict[str, list[str]] = {}
    errors = []
    block = None
    heading = None
    fence_count = 0
    for line in text.splitlines(keepends=True):
        clean = line.rstrip("\r\n")
        if block is not None:
            if re.fullmatch(r"```[ \t]*", clean):
                name, body, standard = block
                if name in {"main.c", "application.fam"}:
                    found.setdefault(name, []).append("".join(body))
                else:
                    errors.append(f"Unexpected or unnamed code block: {name!r}")
                if not standard:
                    errors.append("File block lacks the requested heading and language")
                block = None
                heading = None
            else:
                block[1].append(line)
            continue
        h = re.fullmatch(r"#{1,6}\s+`?([A-Za-z0-9_./-]+)`?\s*", clean)
        if h:
            heading = h[1]
            if heading != "main.c":
                errors.append(f"Unexpected output filename: {heading}")
            continue
        f = re.fullmatch(r"```([^`\s]*)[ \t]*", clean)
        if f:
            fence_count += 1
            name = heading or (f[1] if f[1] in {"main.c", "application.fam"} else None)
            standard = heading == "main.c" and f[1] == "c"
            block = [name, [], standard]
            continue
        if clean.strip():
            errors.append("Unexpected text outside the requested file block")
            heading = None
    if block is not None:
        errors.append("Unclosed code fence")
    files = {}
    for name, bodies in found.items():
        if len(bodies) != 1:
            errors.append(f"Duplicate output filename: {name}")
        elif len(bodies[0].encode()) > 100_000:
            errors.append(f"File exceeds 100000 bytes: {name}")
        else:
            files[name] = bodies[0]
    if set(files) != {"main.c"} or fence_count != 1:
        errors.append("Expected exactly one complete main.c block")
    return files, stage("fail" if errors else "pass", errors=sorted(set(errors)),
                        recovered_files=sorted(files))


def inspect_entry_point(source: str, expected: str) -> dict[str, Any]:
    tree = C_PARSER.parse(source.encode())
    matches = []
    for node in tree.root_node.named_children:
        if node.type != "function_definition":
            continue
        dec = node.child_by_field_name("declarator")
        if not dec or dec.type != "function_declarator":
            continue
        name = dec.child_by_field_name("declarator")
        if not name or name.text.decode() != expected:
            continue
        typ = node.child_by_field_name("type")
        params = dec.child_by_field_name("parameters")
        parameters = params.named_children if params else []
        valid = bool(typ and typ.text == b"int32_t" and len(parameters) == 1
                     and parameters[0].type == "parameter_declaration")
        if valid:
            parameter = parameters[0]
            ptype = parameter.child_by_field_name("type")
            pdec = parameter.child_by_field_name("declarator")
            valid = bool(ptype and ptype.text == b"void" and pdec and pdec.type == "pointer_declarator"
                         and pdec.child_by_field_name("declarator")
                         and pdec.child_by_field_name("declarator").type == "identifier")
        valid = valid and not any(c.type == "storage_class_specifier" and c.text == b"static"
                                  for c in node.named_children)
        matches.append(valid)
    return stage("pass" if matches == [True] else "fail", expected=expected,
                 definition_count=len(matches), required_signature=f"int32_t {expected}(void* context)")


def evaluate_response(response: dict[str, Any], scaffold: dict[str, str], workspace: Path,
                      oracle: SdkSymbolOracle) -> dict[str, Any]:
    files, extraction = extract_files(response["assistant_text"])
    stages, app = inspect_manifest(scaffold["application.fam"])
    stages["response_format"] = extraction
    stages["generation_complete"] = stage(
        "pass" if response.get("finish_reason") == "stop" else "fail",
        finish_reason=response.get("finish_reason"))
    result: dict[str, Any] = {"request_id": response["request_id"], "stages": stages,
                              "manifest_owner": "harness", "behavioral_correctness": "not_executed"}
    if "application.fam" in files:
        diagnostic, _ = inspect_manifest(files["application.fam"])
        for s in diagnostic.values():
            s["source"] = "unrequested_model_manifest"
        result["unrequested_manifest_diagnostic"] = diagnostic
    source = files.get("main.c")
    if source is None:
        for key in ("c_syntax", "entry_point", "assets", "compilation", "api_names", "resources"):
            stages[key] = stage("blocked", reason="No complete, unambiguous main.c")
    else:
        stages["c_syntax"] = stage("fail" if C_PARSER.parse(source.encode()).root_node.has_error else "pass")
        stages["entry_point"] = inspect_entry_point(source, app.entry_point) if app and app.entry_point else stage("blocked")
        # The validated profile forbids asset-bearing fields and supplies only C.
        stages["assets"] = stage("pass", referenced_assets=[]) if stages["manifest_profile"]["status"] == "pass" else stage("blocked")
        audit = oracle.audit_c_code_api_calls(source)
        stages["api_names"] = stage("fail" if audit["unavailable_api_count"] else "pass", audit=audit,
            limitation="Prefix-filtered function-name audit; not proof of complete API or signature validity.")
        if all(stages[k]["status"] == "pass" for k in ("manifest_syntax", "manifest_profile", "assets")):
            workspace.mkdir(parents=True, exist_ok=False)
            (workspace / "application.fam").write_text(scaffold["application.fam"])
            (workspace / "main.c").write_text(source)
            result["file_sha256"] = {name: file_digest(workspace / name) for name in ("application.fam", "main.c")}
            build = run_isolated_ufbt_build(workspace)
            stages["compilation"] = stage("pass" if build["success"] and build["warning_count"] == 0 else "fail", build=build)
            resources = analyze_workspace_resources(workspace).model_dump(mode="json")
            stages["resources"] = stage("pass" if resources["passed_under_assumptions"] else "fail", analysis=resources)
        else:
            stages["compilation"] = stage("blocked", reason="Unsafe or incompatible harness manifest")
            stages["resources"] = stage("blocked", reason="No validated workspace")
    result["build_and_static_checks_passed"] = all(s["status"] == "pass" for s in stages.values())
    result["diagnostic_build_success"] = bool(stages["compilation"].get("build", {}).get("success"))
    return result


def prepare(source_run: Path, out: Path) -> dict[str, Any]:
    source_run, out = source_run.resolve(), out.resolve()
    if out == source_run or source_run in out.parents:
        raise ValueError("The v2 run must be outside the original baseline")
    parent = json.loads((source_run / "baseline.json").read_text())
    original = read_jsonl(source_run / "requests.jsonl")
    if parent["version"] != "four_pillars_diagnostic_v1" or digest(original) != parent["requests_sha256"]:
        raise ValueError("Source is not an intact frozen v1 baseline")
    if parent["firmware"] != load_firmware_pin().model_dump(mode="json"):
        raise ValueError("Firmware pin changed since v1; isolate that change in another experiment")
    from tools.run_current_checkpoint_baseline import validate_requests
    validate_requests(original, parent["requests_sha256"])
    parent_files = {str(f.relative_to(source_run)): file_digest(f) for f in source_run.rglob("*") if f.is_file()}
    scaffolds = {r["task_id"]: make_scaffold(r) for r in original if r["arm"] == "no_rag"}
    requests = [make_request(r, scaffolds[r["task_id"]]) for r in original]
    validate_requests(requests, digest(requests))
    out.mkdir(parents=True, exist_ok=False)
    checks = []
    oracle = SdkSymbolOracle()
    for task, scaffold in scaffolds.items():
        case = out / "scaffolds" / task
        case.mkdir(parents=True)
        write_json(case / "scaffold.json", scaffold)
        source = (f'#include <furi.h>\nint32_t {scaffold["entry_point"]}(void* context) {{\n'
                  '    UNUSED(context);\n    return 0;\n}\n')
        result = evaluate_response({"request_id": f"{task}:local_fixture", "finish_reason": "stop",
            "assistant_text": f"### `main.c`\n```c\n{source}```\n"}, scaffold, case / "smoke_workspace", oracle)
        checks.append({"task_id": task, "fixture_only_not_model_output": True, **result})
    if not all(c["build_and_static_checks_passed"] for c in checks):
        write_json(out / "local_checks.json", {"passed": False, "scaffold_builds": checks})
        raise ValueError("Scaffold preflight failed; inspect local_checks.json before inference")
    (out / "requests.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in requests))
    runtime = source_run / "attempt_01/runtime.json"
    report = {"version": VERSION, "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "model_resource": MODEL, "requests_sha256": digest(requests), "generation": parent["generation"],
        "parent_run": str(source_run), "parent_requests_sha256": parent["requests_sha256"],
        "parent_files_sha256": parent_files, "manifest_owner": "harness",
        "design": "Paired single-shot C generation under identical validated manifests; original task text and RAG context unchanged.",
        "model_execution_status": "not_started", "model_generations_executed": 0,
        "checkpoint_manifest_sha256": json.loads(runtime.read_text())["checkpoint_manifest_sha256"] if runtime.exists() else None,
        "firmware": parent["firmware"], "limitations": [
            "Scaffolded results are not full-app manifest-generation results and must not replace v1 scores.",
            "Behavior is not executed; compiler and static passes do not prove functional correctness.",
            "Retrieval and context defects are unchanged to isolate the manifest intervention.",
            "The eight tasks are now exposed diagnostic regression cases, not a pristine holdout."],
        "scaffolds": scaffolds}
    write_json(out / "baseline.json", report)
    original_unchanged = parent_files == {str(f.relative_to(source_run)): file_digest(f)
                                        for f in source_run.rglob("*") if f.is_file()}
    write_json(out / "local_checks.json", {"passed": original_unchanged, "scaffold_builds": checks,
        "paired_prompts_verified": True, "retrieved_context_unchanged": True,
        "original_baseline_unchanged": original_unchanged,
        "model_generations_executed": 0, "paid_resources_created": False})
    if not original_unchanged:
        raise ValueError("Source evidence changed during preparation; do not launch inference")
    return report


def score_responses(run: Path, responses_path: Path) -> dict[str, Any]:
    manifest = json.loads((run / "baseline.json").read_text())
    if manifest.get("version") != VERSION:
        raise ValueError("Staged scorer only writes to scaffolded v2 runs; v1 is immutable")
    requests = read_jsonl(run / "requests.jsonl")
    if digest(requests) != manifest["requests_sha256"]:
        raise ValueError("Frozen requests changed")
    from tools.run_current_checkpoint_baseline import validate_requests
    validate_requests(requests, manifest["requests_sha256"])
    expected = {r["request_id"]: r for r in requests}
    responses = read_jsonl(responses_path)
    seen = set()
    for response in responses:
        rid = response["request_id"]
        if rid not in expected or rid in seen:
            raise ValueError("Unknown or duplicate response")
        request = expected[rid]
        if response.get("request_sha256") != request["request_sha256"] or response.get("model_resource") != MODEL:
            raise ValueError("Wrong request or model identity")
        if manifest.get("checkpoint_manifest_sha256") and response.get("checkpoint_manifest_sha256") != manifest["checkpoint_manifest_sha256"]:
            raise ValueError("Wrong checkpoint manifest")
        if not isinstance(response.get("assistant_text"), str):
            raise ValueError("Missing assistant text")
        if request["scaffold"] != manifest["scaffolds"][request["task_id"]]:
            raise ValueError("Scaffold differs from frozen run")
        seen.add(rid)
    results = []
    oracle = SdkSymbolOracle()
    for response in responses:
        request = expected[response["request_id"]]
        dest = run / "staged_generations" / digest({"response": response, "scaffold": request["scaffold"], "version": VERSION})
        dest.mkdir(parents=True, exist_ok=True)
        cache = dest / "verification.json"
        if cache.exists():
            result = json.loads(cache.read_text())
        else:
            result = evaluate_response(response, request["scaffold"], dest / "workspace", oracle)
            write_json(cache, result)
        results.append({**result, "task_id": request["task_id"], "arm": request["arm"]})
    summary = {"version": VERSION, "complete": seen == set(expected), "received_generations": len(results),
               "expected_generations": len(requests), "pending_request_ids": sorted(set(expected) - seen),
               "manifest_owner": "harness", "behavioral_correctness": "not_executed", "results": results}
    for arm in ("no_rag", "with_rag"):
        selected = [r for r in results if r["arm"] == arm]
        keys = sorted({k for r in selected for k in r["stages"]})
        summary[arm] = {"received": len(selected), "build_and_static_passes": sum(r["build_and_static_checks_passed"] for r in selected),
            "diagnostic_build_successes": sum(r["diagnostic_build_success"] for r in selected),
            "stages": {k: {status: sum(r["stages"][k]["status"] == status for r in selected)
                              for status in ("pass", "fail", "blocked")} for k in keys}}
    write_json(run / "staged_scorecard.json", summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare")
    prep.add_argument("--source-run", type=Path, required=True)
    prep.add_argument("--out", type=Path, required=True)
    score = sub.add_parser("score")
    score.add_argument("--run", type=Path, required=True)
    score.add_argument("--responses", type=Path, required=True)
    args = parser.parse_args()
    result = prepare(args.source_run, args.out) if args.command == "prepare" else score_responses(args.run, args.responses)
    print(json.dumps({k: v for k, v in result.items() if k in ("version", "model_execution_status", "complete", "received_generations", "no_rag", "with_rag")}, indent=2))


if __name__ == "__main__":
    main()
