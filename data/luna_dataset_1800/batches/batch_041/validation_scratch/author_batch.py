import json,hashlib
from pathlib import Path
ROOT=Path('/Users/nealdamireddy/Documents/ChatGPT/flipper zero'); DATA=ROOT/'data/luna_dataset_1800'; OUT=DATA/'batches/batch_041'
COMMIT='d3f89dfe2ef6b01839201598e9be1590cba80322'; SESSION='01a1894c-d5ec-71e3-b62a-5a5886052e9c'
manifest={r['source_path']:r for r in map(json.loads,(ROOT/'data/corpus/manifest.jsonl').open())}
apps=[]
def fam(cid): return f'''App(\n    appid="{cid}",\n    name="{cid} Validation",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="{cid}_app",\n    stack_size=4096,\n    fap_category="Examples",\n)\n'''
def add(cid,family,paths,prompt,rationale,code):apps.append((cid,family,paths,prompt,rationale,code))
add('b041_val_bitbuffer_01','scale_bit_buffer',['lib/toolbox/bit_buffer.h','lib/toolbox/bit_buffer.c'],
'''Assemble a fixed record whose three-bit LSB-first marker is byte-aligned before its payload. Allocate a three-byte BitBuffer and reset it. Append marker bits true,false,true, then append the byte array {0xA6,0x3C} with bit_buffer_append_bytes. Verify capacity=3 bytes, logical size=19 bits, rounded size=3 bytes, and a partial-byte tail. The expected storage bytes are {0x05,0xA6,0x3C}: append_bytes begins at the next storage-byte boundary after the three-bit prefix, leaving the five padding bits zero from reset. Do not claim byte-array append bit-packs into the partial byte. Free the buffer.''',
'''This tests a previously uncovered mixed-width append boundary. The bit prefix is LSB-first and leaves a partial byte; the byte-array API copies at the next rounded storage-byte offset, while the logical bit count adds three plus sixteen. Reset supplies a deterministic zero pad, so the complete backing bytes and reported capacity/size have a fixed oracle.''',
r'''#include <furi.h>
#include <lib/toolbox/bit_buffer.h>
#include <stdint.h>
int32_t b041_val_bitbuffer_01_app(void* context) {
    UNUSED(context);
    BitBuffer* buffer = bit_buffer_alloc(3U);
    furi_check(buffer);
    bit_buffer_reset(buffer);
    bit_buffer_append_bit(buffer, true);
    bit_buffer_append_bit(buffer, false);
    bit_buffer_append_bit(buffer, true);
    static const uint8_t payload[2] = {0xA6U,0x3CU};
    bit_buffer_append_bytes(buffer, payload, sizeof(payload));
    furi_check(bit_buffer_get_capacity_bytes(buffer) == 3U);
    furi_check(bit_buffer_get_size(buffer) == 19U);
    furi_check(bit_buffer_get_size_bytes(buffer) == 3U);
    furi_check(bit_buffer_has_partial_byte(buffer));
    static const uint8_t expected[3] = {0x05U,0xA6U,0x3CU};
    const uint8_t* data = bit_buffer_get_data(buffer);
    for(size_t i = 0; i < sizeof(expected); ++i) furi_check(data[i] == expected[i]);
    bit_buffer_free(buffer);
    return 0;
}''')
add('b041_val_bitlib_01','scale_bit_lib_field_serialization',['lib/bit_lib/bit_lib.h','lib/bit_lib/bit_lib.c'],
'''Implement a four-slot round-robin telemetry collector for one fixed MSB-first packet. Four five-bit channel readings are packed consecutively into {0x1C,0x4B,0xA0}; the logical field values by slot are {3,17,5,26}. Start the scan cursor at slot 3, decode the reading at cursor*5 with bit_lib_get_bits_16, store each result by its slot number, and advance using bit_lib_increment_index(cursor,4). Verify the visitation order is 3,0,1,2 and the stored channel map remains {3,17,5,26}. The packet includes four zero padding bits after the 20-bit payload; do not read them as a fifth channel.''',
'''This is a ring-scan workflow rather than another field-width example. A nonzero starting slot forces wrap from the last channel to the first; the cursor macro controls scan order while extracted measurements are stored by channel identity. A fixed padded packet and explicit slot/value maps provide the oracle.''',
r'''#include <furi.h>
#include <lib/bit_lib/bit_lib.h>
#include <stdint.h>
int32_t b041_val_bitlib_01_app(void* context) {
    UNUSED(context);
    static const uint8_t packet[3] = {0x1CU,0x4BU,0xA0U};
    static const uint8_t expected_order[4] = {3U,0U,1U,2U};
    static const uint16_t expected_values[4] = {3U,17U,5U,26U};
    uint16_t readings[4] = {0U,0U,0U,0U};
    size_t cursor = 3U;
    for(size_t step = 0; step < 4U; ++step) {
        furi_check(cursor == expected_order[step]);
        readings[cursor] = bit_lib_get_bits_16(packet, cursor * 5U, 5U);
        bit_lib_increment_index(cursor, 4U);
    }
    furi_check(cursor == 3U);
    for(size_t slot = 0; slot < 4U; ++slot) furi_check(readings[slot] == expected_values[slot]);
    return 0;
}''')
add('b041_val_datetime_01','scale_datetime_calendar_conversion',['lib/datetime/datetime.h','lib/datetime/datetime.c'],
'''Build a UTC next-weekday scheduler with strict-after semantics and checked uint32 timestamp arithmetic. For the ordinary case, start Friday 2027-01-29 at 09:30:00, request the next Monday, and verify the result is Monday 2027-02-01 at 09:30:00. Then use UINT32_MAX-1000 as a representable base timestamp, determine its current weekday with datetime_timestamp_to_datetime, request the following weekday (not the same day), and require the scheduler to report that the next occurrence cannot be represented without wrapping. On overflow, leave the caller's output timestamp unchanged. Weekdays use Monday=1 through Sunday=7; timestamps are UTC seconds.''',
'''This adds a bounded recurring-weekday algorithm with a strict-next-occurrence rule and a source-width boundary. The normal fixed oracle crosses Friday/weekend/month rollover; the high-end case uses a valid uint32 timestamp that cannot represent even a one-day advance, so the implementation must reject before addition and preserve caller state. It does not assume datetime_validate_datetime covers the full timestamp conversion range.''',
r'''#include <furi.h>
#include <lib/datetime/datetime.h>
#include <stddef.h>
#include <stdint.h>
static bool next_weekday(uint32_t base, uint8_t requested_weekday, uint32_t* output) {
    if(requested_weekday < 1U || requested_weekday > 7U) return false;
    DateTime current = {0};
    datetime_timestamp_to_datetime(base, &current);
    if(current.weekday < 1U || current.weekday > 7U) return false;
    uint32_t days = (requested_weekday + 7U - current.weekday) % 7U;
    if(days == 0U) days = 7U;
    const uint32_t delta = days * 86400U;
    if(delta > UINT32_MAX - base) return false;
    *output = base + delta;
    return true;
}
int32_t b041_val_datetime_01_app(void* context) {
    UNUSED(context);
    DateTime start = {.hour=9U,.minute=30U,.second=0U,.day=29U,.month=1U,.year=2027U,.weekday=5U};
    const uint32_t start_timestamp = datetime_datetime_to_timestamp(&start);
    uint32_t next = 0U;
    furi_check(next_weekday(start_timestamp, 1U, &next));
    DateTime monday = {0};
    datetime_timestamp_to_datetime(next, &monday);
    furi_check(monday.year == 2027U && monday.month == 2U && monday.day == 1U && monday.weekday == 1U);
    furi_check(monday.hour == 9U && monday.minute == 30U && monday.second == 0U);

    const uint32_t near_limit = UINT32_MAX - 1000U;
    DateTime edge = {0};
    datetime_timestamp_to_datetime(near_limit, &edge);
    const uint8_t following_weekday = (edge.weekday == 7U) ? 1U : (uint8_t)(edge.weekday + 1U);
    uint32_t untouched = 0x12345678U;
    furi_check(!next_weekday(near_limit, following_weekday, &untouched));
    furi_check(untouched == 0x12345678U);
    return 0;
}''')
rows=[]
for cid,family,paths,prompt,rationale,code in apps:
 for path in paths:
  src=manifest[path]; assert src['git_commit']==COMMIT and src['license']=='GPL-3.0'
 seed={'candidate_id':cid,'bucket':'B','task_category':'native_app_synthesis','task_family':family,'origin_type':'pinned_corpus','source_repo':'Momentum-Firmware','repo_key':'momentum','source_paths':paths,'git_commit':COMMIT,'git_blob_shas':{p:manifest[p]['git_blob_sha'] for p in paths},'sha256_hashes':{p:manifest[p]['sha256'] for p in paths},'license':'GPL-3.0','pin_version':1,'developer_prompt':prompt,'architectural_explanation':rationale,'exact_answer_files':{'application.fam':fam(cid),cid+'.c':code},'initial_broken_files':{}}
 rows.append({'id':cid,'split':'validation','scenario':prompt.split('.')[0],'generator':{'model':'gpt-6-luna','effort':'medium','method':'native_agent_authored','session_id':SESSION},'seed':seed})
p=OUT/'candidates.jsonl';p.write_text(''.join(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n' for r in rows));print('rows',len(rows),'sha256',hashlib.sha256(p.read_bytes()).hexdigest())
