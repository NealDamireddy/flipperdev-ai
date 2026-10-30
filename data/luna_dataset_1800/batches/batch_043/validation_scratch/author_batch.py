import json,hashlib
from pathlib import Path
ROOT=Path('/Users/nealdamireddy/Documents/ChatGPT/flipper zero');DATA=ROOT/'data/luna_dataset_1800';OUT=DATA/'batches/batch_043';COMMIT='d3f89dfe2ef6b01839201598e9be1590cba80322';SESSION='01a1894c-d5ec-71e3-b62a-5a5886052e9c'
manifest={r['source_path']:r for r in map(json.loads,(ROOT/'data/corpus/manifest.jsonl').open())}
def fam(cid):return f'''App(\n    appid="{cid}",\n    name="{cid} Validation",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="{cid}_app",\n    stack_size=4096,\n    fap_category="Examples",\n)\n'''
apps=[]
def add(cid,family,paths,prompt,rationale,code):apps.append((cid,family,paths,prompt,rationale,code))
add('b043_val_bitbuffer_01','scale_bit_buffer',['lib/toolbox/bit_buffer.h','lib/toolbox/bit_buffer.c'],
'''Read a ten-byte local payload carrying one LSB-first parity bit after each data byte, then extract bytes 7 and 8 without losing their parity association. The 90-bit packed input is {0x81,0x05,0x90,0xBE,0x93,0x13,0xDE,0x56,0x69,0x6C,0x23,0x03}; payload bytes 7 and 8 are 0xD2 and 0x6C, with parity flags 0 and 1. Decode into a reset ten-byte BitBuffer. Build a reset two-byte segment, set its logical size to two bytes, and copy the selected payload/parity values with bit_buffer_set_byte_with_parity. Export it with parity and verify bits_written=18 and exact bytes {0xD2,0xD8,0x02}. This range crosses from source parity metadata byte 0 bit 7 to metadata byte 1 bit 0; the extracted pair must be normalized into destination parity bits 0 and 1. Free both buffers.''',
'''This is parity-preserving segment extraction across the BitBuffer parity metadata array boundary. It checks the original data/parity association, then deliberately remaps source indices 7 and 8 to destination indices 0 and 1 before serializing an independent 18-bit expected fixture. It differs from whole-buffer parity round trips by exercising segment selection and metadata reindexing.''',
r'''#include <furi.h>
#include <lib/toolbox/bit_buffer.h>
#include <stdint.h>
int32_t b043_val_bitbuffer_01_app(void* context) {
    UNUSED(context);
    static const uint8_t wire[12] = {0x81U,0x05U,0x90U,0xBEU,0x93U,0x13U,0xDEU,0x56U,0x69U,0x6CU,0x23U,0x03U};
    BitBuffer* source = bit_buffer_alloc(10U);
    BitBuffer* segment = bit_buffer_alloc(2U);
    furi_check(source && segment);
    bit_buffer_reset(source);
    bit_buffer_copy_bytes_with_parity(source, wire, 90U);
    furi_check(bit_buffer_get_size(source) == 80U);
    const uint8_t* source_data = bit_buffer_get_data(source);
    const uint8_t* source_parity = bit_buffer_get_parity(source);
    furi_check(source_data[7] == 0xD2U && source_data[8] == 0x6CU);
    const bool parity7 = (source_parity[0] & 0x80U) != 0U;
    const bool parity8 = (source_parity[1] & 0x01U) != 0U;
    furi_check(!parity7 && parity8);

    bit_buffer_reset(segment);
    bit_buffer_set_size_bytes(segment, 2U);
    bit_buffer_set_byte_with_parity(segment, 0U, source_data[7], parity7);
    bit_buffer_set_byte_with_parity(segment, 1U, source_data[8], parity8);
    uint8_t output[3] = {0U,0U,0U};
    size_t bits_written = 0U;
    bit_buffer_write_bytes_with_parity(segment, output, sizeof(output), &bits_written);
    static const uint8_t expected[3] = {0xD2U,0xD8U,0x02U};
    furi_check(bits_written == 18U);
    for(size_t i = 0; i < sizeof(expected); ++i) furi_check(output[i] == expected[i]);
    bit_buffer_free(segment);
    bit_buffer_free(source);
    return 0;
}''')
add('b043_val_datetime_01','scale_datetime_calendar_conversion',['lib/datetime/datetime.h','lib/datetime/datetime.c'],
'''Implement a bounded inclusive daily UTC timestamp-range reader. The range is [UINT32_MAX-86400, UINT32_MAX], exactly two timestamps one UTC day apart. Convert each timestamp to DateTime and verify the entries are 2106-02-06 06:28:15 Saturday and 2106-02-07 06:28:15 Sunday, with Monday=1 through Sunday=7. Stop when the inclusive end is reached before attempting another day increment. Guard any addition with UINT32_MAX-cursor >= 86400. Also try an end one second before the second daily boundary: reject the unaligned range and leave both the destination entries and output count unchanged. These timestamps are within uint32 conversion range but outside datetime_validate_datetime’s supported year range, so do not treat that validator as a conversion limit.''',
'''This checks an end-inclusive timestamp range at the exact uint32 maximum: it must emit the final representable date and stop before a one-past addition can wrap to zero. A one-second-short endpoint is rejected without partially publishing staged records. The fixture also documents the source boundary that timestamp conversion represents year 2106 although component validation caps dates at 2099.''',
r'''#include <furi.h>
#include <lib/datetime/datetime.h>
#include <stddef.h>
#include <stdint.h>
static bool collect_daily_range(uint32_t first, uint32_t last, DateTime* output, size_t capacity, size_t* count) {
    if(first > last || capacity < 2U) return false;
    DateTime staged[2] = {0};
    size_t used = 0U;
    uint32_t cursor = first;
    for(;;) {
        if(used >= 2U) return false;
        datetime_timestamp_to_datetime(cursor, &staged[used]);
        ++used;
        if(cursor == last) break;
        if(UINT32_MAX - cursor < 86400U) return false;
        const uint32_t next = cursor + 86400U;
        if(next > last) return false;
        cursor = next;
    }
    for(size_t i = 0; i < used; ++i) output[i] = staged[i];
    *count = used;
    return true;
}
int32_t b043_val_datetime_01_app(void* context) {
    UNUSED(context);
    const uint32_t last = UINT32_MAX;
    const uint32_t first = last - 86400U;
    DateTime days[2] = {0};
    size_t count = 0U;
    furi_check(collect_daily_range(first, last, days, 2U, &count));
    furi_check(count == 2U);
    furi_check(days[0].year == 2106U && days[0].month == 2U && days[0].day == 6U && days[0].weekday == 6U);
    furi_check(days[1].year == 2106U && days[1].month == 2U && days[1].day == 7U && days[1].weekday == 7U);
    furi_check(days[0].hour == 6U && days[0].minute == 28U && days[0].second == 15U);
    furi_check(days[1].hour == 6U && days[1].minute == 28U && days[1].second == 15U);

    DateTime untouched[2] = {
        {.hour=1U,.minute=2U,.second=3U,.day=4U,.month=5U,.year=2006U,.weekday=6U},
        {.hour=7U,.minute=8U,.second=9U,.day=10U,.month=11U,.year=2012U,.weekday=2U},
    };
    const DateTime before[2] = {untouched[0], untouched[1]};
    size_t sentinel_count = 77U;
    furi_check(!collect_daily_range(first, last - 1U, untouched, 2U, &sentinel_count));
    furi_check(sentinel_count == 77U);
    for(size_t i = 0; i < 2U; ++i) {
        furi_check(untouched[i].year == before[i].year && untouched[i].month == before[i].month && untouched[i].day == before[i].day);
        furi_check(untouched[i].hour == before[i].hour && untouched[i].minute == before[i].minute && untouched[i].second == before[i].second && untouched[i].weekday == before[i].weekday);
    }
    return 0;
}''')
rows=[]
for cid,family,paths,prompt,rationale,code in apps:
 for q in paths: assert manifest[q]['git_commit']==COMMIT and manifest[q]['license']=='GPL-3.0'
 seed={'candidate_id':cid,'bucket':'B','task_category':'native_app_synthesis','task_family':family,'origin_type':'pinned_corpus','source_repo':'Momentum-Firmware','repo_key':'momentum','source_paths':paths,'git_commit':COMMIT,'git_blob_shas':{q:manifest[q]['git_blob_sha'] for q in paths},'sha256_hashes':{q:manifest[q]['sha256'] for q in paths},'license':'GPL-3.0','pin_version':1,'developer_prompt':prompt,'architectural_explanation':rationale,'exact_answer_files':{'application.fam':fam(cid),cid+'.c':code},'initial_broken_files':{}}
 rows.append({'id':cid,'split':'validation','scenario':prompt.split('.')[0],'generator':{'model':'gpt-6-luna','effort':'medium','method':'native_agent_authored','session_id':SESSION},'seed':seed})
p=OUT/'candidates.jsonl';p.write_text(''.join(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n' for r in rows));print('rows',len(rows),'sha256',hashlib.sha256(p.read_bytes()).hexdigest())
