import hashlib
import json
import pathlib

DATA = pathlib.Path(__file__).resolve().parents[3]
progress = json.loads((DATA / "progress.json").read_text(encoding="utf-8"))
selected = DATA / progress["export"] / "train.jsonl"
parent_id = "b032_train_pretty_hex_layout"
parent = next(
    (json.loads(line) for line in selected.read_text(encoding="utf-8").splitlines()
     if json.loads(line).get("candidate_id") == parent_id),
    None,
)
if parent is None or not parent.get("accepted"):
    raise RuntimeError("selected accepted parent missing")

MAIN_C = r'''#include <furi.h>
#include <core/string.h>
#include <inttypes.h>
#include <lib/toolbox/pretty_format.h>
#include <stdint.h>
#include <string.h>

static bool append_indexed_dump(
    FuriString* output,
    const uint8_t* data,
    size_t data_size,
    size_t bytes_per_line) {
    if(output == NULL || bytes_per_line == 0U || bytes_per_line > 16U ||
       (data == NULL && data_size != 0U)) {
        return false;
    }
    FuriString* staged = furi_string_alloc();
    size_t offset = 0U;
    while(offset < data_size) {
        size_t row_size = bytes_per_line;
        if(row_size > data_size - offset) {
            row_size = data_size - offset;
        }
        furi_string_cat_printf(staged, "%04" PRIXPTR ": ", (uintptr_t)offset);
        pretty_format_bytes_hex_canonical(staged, bytes_per_line, NULL, data + offset, row_size);
        furi_string_push_back(staged, '\n');
        offset += row_size;
    }
    furi_string_cat(output, staged);
    furi_string_free(staged);
    return true;
}

static size_t count_ascii_char(const char* text, char target) {
    size_t count = 0U;
    const char* cursor = text;
    while((cursor = strchr(cursor, target)) != NULL) {
        count++;
        cursor++;
    }
    return count;
}

int32_t b032_train_pretty_hex_layout_app(void* p) {
    UNUSED(p);
    const uint8_t record[] = {0x41U, 0x00U, 0x7EU, 0x7FU};
    FuriString* out = furi_string_alloc_set_str("pre");
    pretty_format_bytes_hex_canonical(out, 2U, "R:", record, sizeof(record));
    furi_check(furi_string_equal_str(out, "preR:41 00 |A .\nR:7E 7F |~ ."));

    uint8_t data[300];
    for(size_t i = 0U; i < sizeof(data); i++) {
        data[i] = (uint8_t)i;
    }
    FuriString* dump = furi_string_alloc_set_str("capture\n");
    furi_check(append_indexed_dump(dump, data, sizeof(data), 16U));
    const char* rendered = furi_string_get_cstr(dump);
    furi_check(strncmp(rendered, "capture\n0000: 00 01 02 03", 25U) == 0);
    furi_check(strstr(rendered, "0010: 10 11 12 13 14 15") != NULL);
    furi_check(strstr(rendered, "0120: 20 21 22 23 24 25 26 27 28 29 2A 2B") != NULL);
    furi_check(strstr(rendered, "|  !") != NULL);
    furi_check(count_ascii_char(rendered, '\n') == 20U);
    furi_check(strstr(rendered, "Data is too big") == NULL);

    FuriString* prior = furi_string_alloc_set_str(rendered);
    furi_check(append_indexed_dump(dump, NULL, 0U, 16U));
    furi_check(furi_string_equal(dump, prior));
    furi_check(!append_indexed_dump(dump, data, sizeof(data), 0U));
    furi_check(furi_string_equal(dump, prior));
    furi_check(!append_indexed_dump(dump, data, sizeof(data), 17U));
    furi_check(furi_string_equal(dump, prior));
    furi_string_free(prior);
    furi_string_free(dump);
    furi_string_free(out);
    return 0;
}
'''

candidate_id = "b052_train_extend_pretty_dump_large_buffer_pages"
base_files = {
    "application.fam": parent["exact_answer_files"]["application.fam"],
    "main.c": parent["exact_answer_files"]["main.c"],
}
seed = {
    "candidate_id": candidate_id,
    "bucket": "B",
    "task_category": parent["task_category"],
    "task_family": parent["task_family"],
    "origin_type": parent["origin_type"],
    "source_repo": parent["source_repo"],
    "repo_key": parent["repo_key"],
    "source_paths": parent["source_paths"],
    "git_commit": parent["git_commit"],
    "git_blob_shas": parent["git_blob_shas"],
    "sha256_hashes": parent["sha256_hashes"],
    "license": parent["license"],
    "pin_version": parent["pin_version"],
    "developer_prompt": "Extend the accepted canonical hex-layout app with a bounded indexed dump builder for buffers larger than the formatter's 256-byte single-call cap. Preserve the original `pre` append example exactly. The new helper must validate arguments before mutating output, stage the whole addition, and append only on success. Render at most 16 bytes per formatter call, prefix each row with its absolute byte offset, and support arbitrary final partial rows. Verify a 300-byte fixture containing values 0..299 produces 19 rows at offsets 0x0000 through 0x0120, preserves an existing `capture\\n` prefix, renders the last 12 bytes with the formatter's padding/ASCII view, and contains no truncation notice. Empty input must append nothing; zero or over-16 row width must fail without changing the existing output. Do not claim performance improvements. Keep the parent app ID, split, family, and source bindings; return complete files.",
    "architectural_explanation": "The parent exercises one canonical pretty-format call. The extension creates a staged multi-row dump by repeatedly passing bounded slices to the pinned formatter, prepending absolute row offsets, and committing the staged string only after validation. The 300-byte fixed fixture crosses the formatter's 256-byte cap and checks all row starts, the partial final row, existing output, and invalid-call rollback.",
    "exact_answer_files": {
        "application.fam": base_files["application.fam"],
        "main.c": MAIN_C,
    },
    "initial_broken_files": {},
}
row = {
    "task_kind": "feature_extension",
    "parent_candidate_id": parent_id,
    "transformation_description": "Preserve the exact accepted one-call PrettyFormat check and add a transactional large-buffer builder that pages the input into bounded rows, labels each row with an absolute byte offset, and handles the final partial row without invoking the formatter's 256-byte truncation path.",
    "base_files": base_files,
    "generator": {
        "model": "gpt-6-luna",
        "effort": "medium",
        "method": "native_agent_authored",
        "session_id": "01a1894c-a0f5-72f0-a65a-ce26afdba55a",
    },
    "scenario": "Indexed multi-page canonical hex dump",
    "seed": seed,
    "split": "train",
}
out = DATA / "batches/batch_052/train_candidates.jsonl"
out.write_text(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
print(out)
print(hashlib.sha256(out.read_bytes()).hexdigest())
