import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
BATCH = ROOT / 'data/luna_dataset_1800/batches/batch_019'
SPECS = json.loads((BATCH / 'train_specs.json').read_text())
RAW_CANDIDATE_FILES = [ROOT / 'data/luna_dataset_1800/batches/batch_001/train_candidates.jsonl', ROOT / 'data/luna_dataset_1800/batches/batch_002/train_candidates.jsonl']
NATIVE_ID = '01a1894c-d5ec-71e3-b62a-5a5886052e9c'

codes = {
'b019_train_config_transaction_01': '''#include <furi.h>
#include <lib/toolbox/args.h>
#include <lib/toolbox/strint.h>
#include <inttypes.h>
#include <string.h>

typedef struct {
    int32_t values[3];
    FuriString* published;
} Config;

static bool parse_uint32_exact(const FuriString* token, uint32_t* value, StrintParseError* error) {
    char* end = NULL;
    *error = strint_to_uint32(furi_string_get_cstr(token), &end, value, 10U);
    return (*error == StrintParseNoError) && end && (*end == '\\0');
}

static bool parse_int32_exact(const FuriString* token, int32_t* value, StrintParseError* error) {
    char* end = NULL;
    *error = strint_to_int32(furi_string_get_cstr(token), &end, value, 10U);
    return (*error == StrintParseNoError) && end && (*end == '\\0');
}

static FuriString* render_config(const int32_t values[3]) {
    FuriString* rendered = furi_string_alloc();
    furi_check(rendered);
    furi_string_cat_printf(
        rendered,
        "0=%" PRId32 ";1=%" PRId32 ";2=%" PRId32,
        values[0],
        values[1],
        values[2]);
    return rendered;
}

static bool apply_batch(Config* config, const char* command, StrintParseError* failure) {
    furi_check(config && command && failure);
    *failure = StrintParseNoError;
    int32_t staged[3];
    memcpy(staged, config->values, sizeof(staged));
    FuriString* args = furi_string_alloc_set_str(command);
    FuriString* operation = furi_string_alloc();
    FuriString* slot_token = furi_string_alloc();
    FuriString* value_token = furi_string_alloc();
    furi_check(args && operation && slot_token && value_token);

    bool valid = true;
    uint32_t assignments = 0U;
    while(furi_string_size(args) > 0U) {
        if(!args_read_string_and_trim(args, operation) ||
           !furi_string_equal_str(operation, "SET") ||
           !args_read_string_and_trim(args, slot_token) ||
           !args_read_string_and_trim(args, value_token)) {
            valid = false;
            break;
        }
        uint32_t slot = 0U;
        int32_t value = 0;
        if(!parse_uint32_exact(slot_token, &slot, failure) || slot > 2U) {
            valid = false;
            break;
        }
        if(!parse_int32_exact(value_token, &value, failure)) {
            valid = false;
            break;
        }
        if(++assignments > 4U) {
            valid = false;
            break;
        }
        staged[slot] = value;
    }
    if(assignments == 0U) valid = false;

    if(valid) {
        FuriString* rendered = render_config(staged);
        memcpy(config->values, staged, sizeof(staged));
        furi_string_swap(config->published, rendered);
        furi_string_free(rendered);
    }
    furi_string_free(value_token);
    furi_string_free(slot_token);
    furi_string_free(operation);
    furi_string_free(args);
    return valid;
}

int32_t b019_train_config_transaction_01_main(void* context) {
    UNUSED(context);
    Config config = {.values = {11, -2, 7}, .published = NULL};
    config.published = render_config(config.values);
    StrintParseError failure = StrintParseNoError;
    furi_check(apply_batch(&config, "SET 1 25 SET 2 -3 SET 1 31", &failure));
    furi_check(failure == StrintParseNoError);
    furi_check(config.values[0] == 11 && config.values[1] == 31 && config.values[2] == -3);
    furi_check(furi_string_equal_str(config.published, "0=11;1=31;2=-3"));

    furi_check(!apply_batch(&config, "SET 0 9 SET 2 2147483648", &failure));
    furi_check(failure == StrintParseOverflowError);
    furi_check(config.values[0] == 11 && config.values[1] == 31 && config.values[2] == -3);
    furi_check(furi_string_equal_str(config.published, "0=11;1=31;2=-3"));
    furi_string_free(config.published);
    return 0;
}
''',
'b019_train_journal_parser_01': '''#include <furi.h>
#include <lib/toolbox/varint.h>
#include <lib/toolbox/crc32_calc.h>
#include <string.h>

typedef struct {
    uint32_t committed_known;
    uint32_t skipped_unknown;
    uint32_t rejected_crc;
    uint32_t last_sequence;
    uint8_t last_type;
    uint8_t last_payload[8];
    uint32_t last_payload_size;
    size_t cursor;
} ParseResult;

static bool read_terminated_varint(
    const uint8_t* bytes,
    size_t size,
    size_t* cursor,
    uint32_t* value) {
    if(*cursor >= size) return false;
    size_t width = 0U;
    bool terminated = false;
    while(width < 5U && (*cursor + width) < size) {
        uint8_t byte = bytes[*cursor + width];
        width++;
        if((byte & 0x80U) == 0U) {
            terminated = true;
            break;
        }
    }
    if(!terminated) return false;
    size_t consumed = varint_uint32_unpack(value, &bytes[*cursor], width);
    if(consumed != width) return false;
    *cursor += consumed;
    return true;
}

static bool parse_records(const uint8_t* bytes, size_t size, ParseResult* result) {
    furi_check(bytes && result);
    memset(result, 0, sizeof(*result));
    size_t cursor = 0U;
    uint32_t records = 0U;
    while(cursor < size && records < 3U) {
        size_t frame_start = cursor;
        uint8_t type = bytes[cursor++];
        uint32_t sequence = 0U;
        uint32_t payload_size = 0U;
        if(!read_terminated_varint(bytes, size, &cursor, &sequence)) return false;
        if(!read_terminated_varint(bytes, size, &cursor, &payload_size)) return false;
        if(payload_size > 8U || payload_size > (size - cursor)) return false;
        size_t checksum_input_size = (cursor - frame_start) + (size_t)payload_size;
        if((size - cursor - (size_t)payload_size) < 4U) return false;
        const uint8_t* payload = &bytes[cursor];
        cursor += (size_t)payload_size;
        uint32_t stored_crc = (uint32_t)bytes[cursor] |
                              ((uint32_t)bytes[cursor + 1U] << 8U) |
                              ((uint32_t)bytes[cursor + 2U] << 16U) |
                              ((uint32_t)bytes[cursor + 3U] << 24U);
        uint32_t actual_crc = crc32_calc_buffer(0U, &bytes[frame_start], checksum_input_size);
        cursor += 4U;
        records++;
        if(stored_crc != actual_crc) {
            result->rejected_crc++;
            continue;
        }
        if(type != 0x31U) {
            result->skipped_unknown++;
            continue;
        }
        if(payload_size != 3U) return false;
        result->committed_known++;
        result->last_type = type;
        result->last_sequence = sequence;
        result->last_payload_size = payload_size;
        memcpy(result->last_payload, payload, payload_size);
    }
    result->cursor = cursor;
    return cursor == size && records == 3U;
}

int32_t b019_train_journal_parser_01_main(void* context) {
    UNUSED(context);
    const uint8_t stream[] = {
        0x31U, 0xACU, 0x02U, 0x03U, 0x41U, 0x42U, 0x43U, 0xD9U, 0x86U, 0x11U, 0xC9U,
        0xE0U, 0x02U, 0x02U, 0x10U, 0x20U, 0xBEU, 0x1EU, 0xD7U, 0x36U,
        0x31U, 0xACU, 0x02U, 0x03U, 0x41U, 0x42U, 0x43U, 0xD9U, 0x86U, 0x11U, 0xC8U,
    };
    ParseResult result;
    furi_check(parse_records(stream, sizeof(stream), &result));
    furi_check(result.committed_known == 1U && result.skipped_unknown == 1U);
    furi_check(result.rejected_crc == 1U && result.cursor == 31U);
    furi_check(result.last_type == 0x31U && result.last_sequence == 300U);
    furi_check(result.last_payload_size == 3U);
    furi_check(result.last_payload[0] == 0x41U && result.last_payload[1] == 0x42U && result.last_payload[2] == 0x43U);
    return 0;
}
''',
'b019_train_export_allocator_01': '''#include <furi.h>
#include <lib/toolbox/path.h>
#include <string.h>

#define REQUEST_LIMIT 4U
#define SUFFIX_LIMIT 32U

static bool name_is_used(
    const FuriString* candidate,
    const char* const reserved[],
    size_t reserved_count,
    FuriString* const chosen[],
    size_t chosen_count) {
    for(size_t i = 0U; i < reserved_count; ++i) {
        if(furi_string_equal_str(candidate, reserved[i])) return true;
    }
    for(size_t i = 0U; i < chosen_count; ++i) {
        if(furi_string_equal(candidate, chosen[i])) return true;
    }
    return false;
}

static bool plan_batch(
    const char* const requests[],
    size_t request_count,
    const char* destination,
    const char* const reserved[],
    size_t reserved_count,
    FuriString* published) {
    if(!requests || !destination || !published || request_count == 0U || request_count > REQUEST_LIMIT) {
        return false;
    }
    FuriString* staged = furi_string_alloc();
    FuriString* path_text = furi_string_alloc();
    FuriString* base = furi_string_alloc();
    FuriString* extension = furi_string_alloc();
    FuriString* candidate = furi_string_alloc();
    FuriString* output_path = furi_string_alloc();
    FuriString* chosen[REQUEST_LIMIT] = {0};
    furi_check(staged && path_text && base && extension && candidate && output_path);
    bool valid = true;

    for(size_t i = 0U; i < request_count; ++i) {
        if(!path_contains_only_ascii(requests[i])) {
            valid = false;
            break;
        }
        furi_string_set_str(path_text, requests[i]);
        path_extract_filename_no_ext(requests[i], base);
        path_extract_ext_str(path_text, extension);
        if(furi_string_size(base) == 0U || furi_string_size(extension) < 2U) {
            valid = false;
            break;
        }

        bool selected = false;
        for(uint32_t suffix = 0U; suffix <= SUFFIX_LIMIT; ++suffix) {
            furi_string_set(candidate, base);
            if(suffix > 0U) furi_string_cat_printf(candidate, "~%" PRIu32, suffix);
            furi_string_cat(candidate, extension);
            if(!name_is_used(candidate, reserved, reserved_count, chosen, i)) {
                selected = true;
                break;
            }
        }
        if(!selected) {
            valid = false;
            break;
        }

        chosen[i] = furi_string_alloc_set(candidate);
        furi_check(chosen[i]);
        path_concat(destination, furi_string_get_cstr(candidate), output_path);
        if(i > 0U) furi_string_cat_str(staged, "\\n");
        furi_string_cat(staged, output_path);
    }

    if(valid) furi_string_swap(published, staged);
    for(size_t i = 0U; i < request_count; ++i) {
        if(chosen[i]) furi_string_free(chosen[i]);
    }
    furi_string_free(output_path);
    furi_string_free(candidate);
    furi_string_free(extension);
    furi_string_free(base);
    furi_string_free(path_text);
    furi_string_free(staged);
    return valid;
}

int32_t b019_train_export_allocator_01_main(void* context) {
    UNUSED(context);
    const char* const reserved[] = {"release.v2.txt", "release.v2~1.txt", "archive.tar.gz"};
    const char* const requests[] = {
        "incoming/release.v2.txt",
        "incoming/release.v2.txt",
        "incoming/archive.tar.gz",
    };
    const char* const invalid_requests[] = {"incoming/next.txt", "incoming/caf\\xC3\\xA9.txt"};
    FuriString* published = furi_string_alloc_set_str("previous-result");
    furi_check(published);
    furi_check(plan_batch(requests, 3U, "/memory/export/", reserved, 3U, published));
    furi_check(furi_string_equal_str(
        published,
        "/memory/export/release.v2~2.txt\\n/memory/export/release.v2~3.txt\\n/memory/export/archive.tar~1.gz"));
    furi_check(!plan_batch(invalid_requests, 2U, "/memory/export/", reserved, 3U, published));
    furi_check(furi_string_equal_str(
        published,
        "/memory/export/release.v2~2.txt\\n/memory/export/release.v2~3.txt\\n/memory/export/archive.tar~1.gz"));
    furi_string_free(published);
    return 0;
}
'''
}

# Patch source literals that need PRIu32 include for export-name suffix formatting.
codes['b019_train_export_allocator_01'] = codes['b019_train_export_allocator_01'].replace('#include <string.h>\n', '#include <string.h>\n#include <inttypes.h>\n')

base_rows = {}
for raw_file in RAW_CANDIDATE_FILES:
    for line in raw_file.read_text().splitlines():
        raw_row = json.loads(line)
        base_rows[raw_row['seed']['candidate_id']] = raw_row['seed']
primary_families = {
    'b019_train_config_transaction_01': 'v2_furi_string_builder',
    'b019_train_journal_parser_01': 'scale_varint_encoding',
    'b019_train_export_allocator_01': 'scale_path_helpers',
}
spec_to_id = {
    'b019_train_spec_01': 'b019_train_config_transaction_01',
    'b019_train_spec_02': 'b019_train_journal_parser_01',
    'b019_train_spec_03': 'b019_train_export_allocator_01',
}
rows=[]
for spec in SPECS['task_specs']:
    cid=spec_to_id[spec['candidate_id']]
    fam=primary_families[cid]
    base_id = {'v2_furi_string_builder':'b001_train_str_01','scale_varint_encoding':'b001_train_var_01','scale_path_helpers':'b002_train_path_01'}[fam]
    seed=copy.deepcopy(base_rows[base_id])
    seed['candidate_id']=cid
    seed['bucket']='B'
    seed['task_category']='furi_hal_api_usage'
    seed['task_family']=fam
    seed['origin_type']='pinned_corpus'
    seed['source_repo']='Momentum-Firmware'
    seed['repo_key']='momentum'
    seed['git_commit']='d3f89dfe2ef6b01839201598e9be1590cba80322'
    # Include all participating public implementation/header sources, all from the fixed train registry families.
    paths=[]
    for path in spec['source_paths']:
        if path not in paths: paths.append(path)
    for dep in spec.get('supporting_dependencies',[]):
        for path in dep['source_paths']:
            if path not in paths: paths.append(path)
    seed['source_paths']=paths
    bindings=SPECS['source_bindings']
    seed['git_blob_shas']={path:bindings[path]['git_blob_sha'] for path in paths}
    seed['sha256_hashes']={path:bindings[path]['sha256'] for path in paths}
    seed['license']='GPL-3.0'
    seed['pin_version']=1
    seed['developer_prompt']=spec['task_prompt_draft']+' Return complete main.c and application.fam.'
    seed['architectural_explanation']=spec['substantive_behavior_delta']
    seed['exact_answer_files']={
        'main.c': codes[cid],
        'application.fam': f'App(\n    appid="{cid}",\n    name="{spec["title"]}",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="{cid}_main",\n)\n',
    }
    seed['initial_broken_files']={}
    rows.append({
        'id':cid,
        'seed':seed,
        'split':'train',
        'generator':{'model':'gpt-6-luna','effort':'medium','method':'native_agent_authored','session_id':NATIVE_ID},
        'scenario':spec['candidate_id'],
    })
BATCH.joinpath('train_candidates.jsonl').write_text(''.join(json.dumps(row,ensure_ascii=False,separators=(',',':'))+'\n' for row in rows))
