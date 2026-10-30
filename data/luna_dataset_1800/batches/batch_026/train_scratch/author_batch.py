import json
from pathlib import Path
ROOT=Path('data/luna_dataset_1800')
EXPORT=ROOT/'export_auto_80f0cb6fb7700dd4/train.jsonl'
OUT=ROOT/'batches/batch_026'
SESSION='01a1894c-a0f5-72f0-a65a-ce26afdba55a'
prior=[json.loads(l) for l in EXPORT.read_text().splitlines()]
meta=next(r for r in prior if r.get('task_family')=='v2_furi_string_builder' and 'furi/core/string.h' in r.get('source_paths',[]))
fields=('bucket','task_category','task_family','origin_type','source_repo','repo_key','source_paths','git_commit','git_blob_shas','sha256_hashes','license','pin_version')
def make(suffix,title,prompt,rationale,body):
 cid='b026_train_'+suffix; entry=cid+'_app'
 seed={k:meta[k] for k in fields}
 seed.update({'candidate_id':cid,'developer_prompt':prompt,'architectural_explanation':rationale,'exact_answer_files':{'application.fam':f'''App(\n    appid="{cid}",\n    name="{cid} Workflow",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="{entry}",\n    stack_size=2048,\n    fap_category="Examples",\n)\n''','main.c':body.replace('ENTRY',entry)},'initial_broken_files':{}})
 return {'seed':seed,'split':'train','generator':{'model':'gpt-6-luna','effort':'medium','method':'native_agent_authored','session_id':SESSION},'scenario':title}
rows=[make('str_01','UTF-8 profile label validation',
'Create a complete app validating a user-editable device profile name. Accept up to twelve complete UTF-8 codepoints, reject ASCII control characters and incomplete or invalid UTF-8, and preserve the previous label when validation fails.',
'The UTF-8 decoder tracks multibyte state across the byte string. A codepoint is counted only at the Starting state; control values below U+0020 and DEL are rejected. The function validates before copying, so an invalid tabbed or incomplete label cannot replace the previous profile name.',
'''#include <furi.h>\n#include <furi/core/string.h>\n\nstatic bool valid_profile_name(const FuriString* candidate) {\n    FuriStringUTF8State state = FuriStringUTF8StateStarting;\n    FuriStringUnicodeValue unicode = 0U;\n    size_t count = 0U;\n    for(size_t i = 0; i < furi_string_size(candidate); i++) {\n        furi_string_utf8_decode(furi_string_get_char(candidate, i), &state, &unicode);\n        if(state == FuriStringUTF8StateError) return false;\n        if(state == FuriStringUTF8StateStarting) {\n            if(unicode < 0x20U || unicode == 0x7FU) return false;\n            count++;\n            if(count > 12U) return false;\n        }\n    }\n    return state == FuriStringUTF8StateStarting && count > 0U;\n}\n\nstatic bool apply_profile_name(FuriString* stored, const FuriString* candidate) {\n    if(!valid_profile_name(candidate)) return false;\n    furi_string_set(stored, (FuriString*)candidate);\n    return true;\n}\n\nint32_t ENTRY(void* p) {\n    UNUSED(p);\n    FuriString* stored = furi_string_alloc_set_str("Hall Sensor");\n    FuriString* candidate = furi_string_alloc_set_str("Dépôt 1");\n    furi_check(apply_profile_name(stored, candidate));\n    furi_check(furi_string_equal_str(stored, "Dépôt 1"));\n    const char tabbed[] = {'R','o','o','m','\\t','1','\\0'};\n    furi_string_set_str(candidate, tabbed);\n    furi_check(!apply_profile_name(stored, candidate));\n    furi_check(furi_string_equal_str(stored, "Dépôt 1"));\n    const char incomplete[] = {'X',(char)0xC3,'\\0'};\n    furi_string_set_str(candidate, incomplete);\n    furi_check(!apply_profile_name(stored, candidate));\n    furi_check(furi_string_equal_str(stored, "Dépôt 1"));\n    furi_string_free(candidate); furi_string_free(stored);\n    return 0;\n}\n'''),make('str_02','Unicode temperature display formatter',
'Write a small sensor-status app that formats a probe number and signed temperature, appends the Unicode degree sign using FuriString’s UTF-8 API, and verifies the displayed text in both codepoints and bytes.',
'The formatter starts with ASCII text, encodes U+00B0 with `furi_string_utf8_push`, and then appends the Celsius marker. The exact output is `Probe 2: -5°C`: thirteen Unicode codepoints occupy fourteen UTF-8 bytes.',
'''#include <furi.h>\n#include <furi/core/string.h>\n\nint32_t ENTRY(void* p) {\n    UNUSED(p);\n    FuriString* display = furi_string_alloc_printf("Probe %u: %d", 2U, -5);\n    furi_string_utf8_push(display, 0x00B0U);\n    furi_string_cat_str(display, "C");\n    furi_check(furi_string_equal_str(display, "Probe 2: -5°C"));\n    furi_check(furi_string_utf8_length(display) == 13U);\n    furi_check(furi_string_size(display) == 14U);\n    furi_string_free(display);\n    return 0;\n}\n''')]
out=OUT/'train_candidates.jsonl'
out.write_text(''.join(json.dumps(r,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n' for r in rows))
print(out,len(rows))
