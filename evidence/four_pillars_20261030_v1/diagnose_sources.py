"""Supplement raw-output scoring with content-preserving file extraction.

This never changes model outputs, application source, or the strict scorecard.
Run after four_pillars.score_responses; pass a response JSONL as argv[1].
"""
import hashlib
import json
import re
import sys
from pathlib import Path

from flipperdev.evaluation.four_pillars import digest, parse_files, verify_files
from flipperdev.evaluation.held_out_benchmark import SdkSymbolOracle

root = Path(__file__).resolve().parent
responses = [json.loads(line) for line in Path(sys.argv[1]).read_text().splitlines()]
strict = {r["request_id"]: r for r in json.loads((root / "model_scorecard.json").read_text())["results"]}
oracle = SdkSymbolOracle()
records = []
for response in responses:
    raw_includes = re.findall(r"(?m)^\s*#\s*include\s+([<\"].*[>\"])", response["assistant_text"])
    fence_lines = re.findall(r"(?m)^```[^\n]*$", response["assistant_text"])
    record = {"request_id": response["request_id"], "finish_reason": response["finish_reason"],
              "strict_file_format": False, "file_payloads_recovered": False,
              "content_preserving_build_static_pass": False,
              "raw_include_count": len(raw_includes),
              "raw_duplicate_include_count": len(raw_includes) - len(set(raw_includes)),
              "unclosed_code_fence": bool(len(fence_lines) % 2)}
    try:
        files = parse_files(response["assistant_text"])
        record["strict_file_format"] = True
        record["extraction_method"] = "required_named_headings"
    except ValueError:
        # Admit only two closed, unambiguous blocks. A lone C block paired with
        # an explicitly named application.fam can only represent main.c here.
        blocks = re.findall(r"(?m)^```([^\n]*)\n(.*?)^```[ \t]*$",
                            response["assistant_text"], flags=re.DOTALL | re.MULTILINE)
        fam = [body for tag, body in blocks if tag.strip() == "application.fam"]
        c = [body for tag, body in blocks if tag.strip() in {"main.c", "c", "C"}]
        if len(blocks) != 2 or len(fam) != 1 or len(c) != 1:
            record["extraction_error"] = "No complete, unambiguous pair of named file payloads"
            records.append(record)
            continue
        files = {"application.fam": fam[0], "main.c": c[0]}
        record["extraction_method"] = "filename_fence_and_single_c_block"
    record["file_payloads_recovered"] = True
    hashes = {name: hashlib.sha256(content.encode()).hexdigest() for name, content in files.items()}
    record["unchanged_file_sha256"] = hashes
    record["api_name_audit"] = oracle.audit_c_code_api_calls(files["main.c"])
    audit = record["api_name_audit"]
    classified = set(audit["exported_sdk_calls"] + audit["private_sdk_calls"] + audit["hallucinated_sdk_calls"])
    record["call_names_not_classified_by_sdk_audit"] = sorted(set(oracle.extract_c_callees(files["main.c"])) - classified)
    includes = re.findall(r"(?m)^\s*#\s*include\s+([<\"].*[>\"])", files["main.c"])
    record["include_count"] = len(includes)
    record["duplicate_include_count"] = len(includes) - len(set(includes))
    try:
        original = strict[response["request_id"]]
        if original.get("file_sha256") == hashes:
            keys = {"manifest_valid", "build", "api_audit", "resource_analysis",
                    "build_and_static_checks_passed", "behavioral_correctness", "file_sha256"}
            verification = {k: v for k, v in original.items() if k in keys}
            record["reused_strict_verification"] = True
        else:
            destination = root / "source_diagnostics" / digest(response)[:16]
            destination.mkdir(parents=True, exist_ok=True)
            cache = destination / "verification.json"
            if cache.exists():
                verification = json.loads(cache.read_text())
            else:
                verification = verify_files(files, destination / "workspace", oracle)
                cache.write_text(json.dumps(verification, indent=2) + "\n")
        assert verification["file_sha256"] == hashes
        record["verification"] = verification
        record["content_preserving_build_static_pass"] = bool(
            verification["build_and_static_checks_passed"] and response["finish_reason"] not in {"length", "max_tokens"})
    except Exception as error:
        record["verification_error"] = str(error)
    records.append(record)

summary = {"description": "Supplemental source diagnostics; strict model_scorecard.json is unchanged.",
           "source_modifications": False, "compiler_repairs": 0, "behavioral_correctness": "not_executed",
           "limitations": ["API audit checks exported function names, not argument signatures or semantic correctness.",
                           "Unknown call names outside the SDK prefix allowlist can be unclassified; zero unavailable APIs does not prove zero hallucinations. Unclassified names can also be legitimate local helpers.",
                           "Alternate extraction accepts filename-labelled fences; this does not erase strict format failures."],
           "results": records}
for arm in ("no_rag", "with_rag"):
    selected = [r for r in records if r["request_id"].endswith(":" + arm)]
    summary[arm] = {"received": len(selected),
                    "strict_file_format": sum(r["strict_file_format"] for r in selected),
                    "file_payloads_recovered": sum(r["file_payloads_recovered"] for r in selected),
                    "content_preserving_build_static_passes": sum(r["content_preserving_build_static_pass"] for r in selected)}
(root / "source_file_diagnostics.json").write_text(json.dumps(summary, indent=2) + "\n")
print(json.dumps({arm: summary[arm] for arm in ("no_rag", "with_rag")}, indent=2))
