import json, hashlib
from pathlib import Path
ROOT=Path('/Users/nealdamireddy/Documents/ChatGPT/flipper zero')
DATA=ROOT/'data/luna_dataset_1800'
OUT=DATA/'batches/batch_039'
COMMIT='d3f89dfe2ef6b01839201598e9be1590cba80322'
SESSION='01a1894c-d5ec-71e3-b62a-5a5886052e9c'
manifest={r['source_path']:r for r in map(json.loads,(ROOT/'data/corpus/manifest.jsonl').open())}

apps=[]
def fam(cid, entry):
 return f'''App(\n    appid="{cid}",\n    name="{cid} Validation",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="{entry}",\n    stack_size=4096,\n    fap_category="Examples",\n)\n'''
def add(cid,family,paths,prompt,rationale,code):
 apps.append((cid,family,paths,prompt,rationale,code))

add('b039_val_bitbuffer_01','scale_bit_buffer',['lib/toolbox/bit_buffer.h','lib/toolbox/bit_buffer.c'],
'''Build an offline receiver for a fixed nine-byte payload record that appends one parity bit after each byte. The wire fixture is {0x13,0x4D,0x71,0x0D,0x7F,0x44,0x50,0x4E,0x68,0x6B,0x01}, carrying 81 meaningful LSB-first bits. Allocate a nine-byte BitBuffer, reset it before decoding, then call bit_buffer_copy_bytes_with_parity with size_bits=81. Verify logical size=72, all nine payload bytes are {0x13,0xA6,0x5C,0xE1,0x47,0x82,0x39,0xD0,0x6B}, and parity flags are {1,0,1,1,0,0,1,0,1}, including parity index 8 in the second metadata byte. Re-emit with bit_buffer_write_bytes_with_parity into an 11-byte zeroed array; require bits_written=81 and exact fixture equality. Free the buffer.''',
'''This uses the BitBuffer parity stream boundary across nine payload bytes, where parity metadata crosses from bit 7 of one metadata byte to bit 0 of the next. The packed fixture is independently specified, and the checks verify decoded payload and parity before comparing a re-emitted stream with that fixed fixture. Reset is required because the pinned allocator does not zero its parity storage.''',
r'''#include <furi.h>
#include <lib/toolbox/bit_buffer.h>
#include <stdint.h>

int32_t b039_val_bitbuffer_01_app(void* context) {
    UNUSED(context);
    static const uint8_t wire[11] = {0x13U,0x4DU,0x71U,0x0DU,0x7FU,0x44U,0x50U,0x4EU,0x68U,0x6BU,0x01U};
    static const uint8_t payload[9] = {0x13U,0xA6U,0x5CU,0xE1U,0x47U,0x82U,0x39U,0xD0U,0x6BU};
    static const bool parity_expected[9] = {true,false,true,true,false,false,true,false,true};
    BitBuffer* buffer = bit_buffer_alloc(9U);
    furi_check(buffer);
    bit_buffer_reset(buffer);
    bit_buffer_copy_bytes_with_parity(buffer, wire, 81U);
    furi_check(bit_buffer_get_size(buffer) == 72U);
    furi_check(bit_buffer_get_size_bytes(buffer) == 9U);
    const uint8_t* parity = bit_buffer_get_parity(buffer);
    for(size_t i = 0; i < 9U; ++i) {
        furi_check(bit_buffer_get_byte(buffer, i) == payload[i]);
        const bool found = (parity[i / 8U] & (1U << (i % 8U))) != 0U;
        furi_check(found == parity_expected[i]);
    }
    uint8_t encoded[11] = {0};
    size_t bits_written = 0;
    bit_buffer_write_bytes_with_parity(buffer, encoded, sizeof(encoded), &bits_written);
    furi_check(bits_written == 81U);
    for(size_t i = 0; i < sizeof(wire); ++i) furi_check(encoded[i] == wire[i]);
    bit_buffer_free(buffer);
    return 0;
}''')

add('b039_val_bitbuffer_02','scale_bit_buffer',['lib/toolbox/bit_buffer.h','lib/toolbox/bit_buffer.c'],
'''Parse a fixed 27-bit LSB-first local event record from four padded storage bytes {0xB5,0x6A,0xC3,0x35}. It contains a three-bit record type followed by three contiguous eight-bit channel values beginning at bit offsets 3, 11, and 19. Copy exactly 27 meaningful bits into BitBuffer and verify the logical size, partial-byte state, type value 5, and values 0x56, 0x6D, and 0xB8 using bit_buffer_get_byte_from_bit. Confirm the stored bytes remain unchanged. The fourth byte is padding for the final cross-byte read, not a fourth logical data byte. Free the buffer.''',
'''This turns the overlapping-byte getter into a fixed record reader: it parses a type field and three adjacent byte fields from one unaligned logical record and distinguishes logical size from padded backing storage. The expected field values are derived directly from the independent fixed storage bytes; the final read uses the supplied padding byte as required by the source implementation.''',
r'''#include <furi.h>
#include <lib/toolbox/bit_buffer.h>
#include <stdint.h>

int32_t b039_val_bitbuffer_02_app(void* context) {
    UNUSED(context);
    static const uint8_t storage[4] = {0xB5U,0x6AU,0xC3U,0x35U};
    BitBuffer* buffer = bit_buffer_alloc(sizeof(storage));
    furi_check(buffer);
    bit_buffer_reset(buffer);
    bit_buffer_copy_bits(buffer, storage, 27U);
    furi_check(bit_buffer_get_size(buffer) == 27U);
    furi_check(bit_buffer_get_size_bytes(buffer) == 4U);
    furi_check(bit_buffer_has_partial_byte(buffer));
    furi_check((bit_buffer_get_byte_from_bit(buffer, 0U) & 0x07U) == 5U);
    furi_check(bit_buffer_get_byte_from_bit(buffer, 3U) == 0x56U);
    furi_check(bit_buffer_get_byte_from_bit(buffer, 11U) == 0x6DU);
    furi_check(bit_buffer_get_byte_from_bit(buffer, 19U) == 0xB8U);
    const uint8_t* stored = bit_buffer_get_data(buffer);
    for(size_t i = 0; i < sizeof(storage); ++i) furi_check(stored[i] == storage[i]);
    bit_buffer_free(buffer);
    return 0;
}''')

add('b039_val_bitlib_01','scale_bit_lib_field_serialization',['lib/bit_lib/bit_lib.h','lib/bit_lib/bit_lib.c'],
'''Implement a validated telemetry-frame parser. The 64-bit MSB-first fixture is {0xA0,0x24,0x68,0xAC,0xF1,0x34,0xA7,0x20}, followed by one zero padding byte required by the pinned unaligned getter. Parse a three-bit format code at bit 0, a 40-bit device serial at bit 3, a 12-bit sample at bit 43, four flags at bit 55, and five reserved bits at bit 59. Accept only format 5 and zero reserved bits; expected serial=0x0123456789, sample=0xA53, flags=9. Then set the last reserved bit in a copy and require rejection without changing a preinitialized output structure. Use the width-appropriate BitLib getters; no floating or alias-based conversions.''',
'''The schema exercises bit_lib_get_bits_64 beyond the 32-bit fields in earlier examples, while composing adjacent fields and checking reserved padding before committing decoded state. The source's unaligned helper reads a following byte even when a requested field ends at the physical frame boundary, so the fixture explicitly includes the zero pad byte. The rejected frame proves the parser leaves caller state unchanged.''',
r'''#include <furi.h>
#include <lib/bit_lib/bit_lib.h>
#include <stdint.h>

typedef struct { uint64_t serial; uint16_t sample; uint8_t flags; } Telemetry;
static bool parse_frame(const uint8_t* frame, Telemetry* output) {
    if(bit_lib_get_bits(frame, 0U, 3U) != 5U) return false;
    const uint64_t serial = bit_lib_get_bits_64(frame, 3U, 40U);
    const uint16_t sample = bit_lib_get_bits_16(frame, 43U, 12U);
    const uint8_t flags = bit_lib_get_bits(frame, 55U, 4U);
    if(bit_lib_get_bits(frame, 59U, 5U) != 0U) return false;
    output->serial = serial;
    output->sample = sample;
    output->flags = flags;
    return true;
}
int32_t b039_val_bitlib_01_app(void* context) {
    UNUSED(context);
    static const uint8_t fixture[9] = {0xA0U,0x24U,0x68U,0xACU,0xF1U,0x34U,0xA7U,0x20U,0x00U};
    Telemetry parsed = {0U,0U,0U};
    furi_check(parse_frame(fixture, &parsed));
    furi_check(parsed.serial == 0x0123456789ULL && parsed.sample == 0xA53U && parsed.flags == 9U);
    uint8_t malformed[9];
    for(size_t i = 0; i < sizeof(fixture); ++i) malformed[i] = fixture[i];
    malformed[7] |= 0x01U;
    Telemetry sentinel = {0xAABBCCDDEEFFULL, 0x1234U, 0x5AU};
    furi_check(!parse_frame(malformed, &sentinel));
    furi_check(sentinel.serial == 0xAABBCCDDEEFFULL && sentinel.sample == 0x1234U && sentinel.flags == 0x5AU);
    return 0;
}''')

add('b039_val_bitlib_02','scale_bit_lib_field_serialization',['lib/bit_lib/bit_lib.h','lib/bit_lib/bit_lib.c'],
'''Parse a local packed-decimal inventory record with two independent fields: a six-digit lot number {0x12,0x34,0x56} and a four-digit quantity {0x00,0x78}. Decode each with bit_lib_bytes_to_num_bcd and its own validity output. Commit both values only when both inputs are valid. Verify the accepted record yields lot=123456 and quantity=78. Then change one quantity nibble to 0xA, require rejection, and verify a preinitialized output record remains unchanged. Do not rely on the returned accumulator for malformed BCD input; the validity flag is authoritative.''',
'''This is a multi-field transaction rather than a single valid/invalid BCD conversion: independent validity flags gate one atomic application-level record update. The malformed path checks only the documented validity flag and verifies no partial field values escape to the caller.''',
r'''#include <furi.h>
#include <lib/bit_lib/bit_lib.h>
#include <stdint.h>

typedef struct { uint64_t lot; uint64_t quantity; } InventoryRecord;
static bool parse_inventory(const uint8_t* lot_bytes, const uint8_t* quantity_bytes, InventoryRecord* output) {
    bool lot_valid = false;
    bool quantity_valid = false;
    const uint64_t lot = bit_lib_bytes_to_num_bcd(lot_bytes, 3U, &lot_valid);
    const uint64_t quantity = bit_lib_bytes_to_num_bcd(quantity_bytes, 2U, &quantity_valid);
    if(!lot_valid || !quantity_valid) return false;
    output->lot = lot;
    output->quantity = quantity;
    return true;
}
int32_t b039_val_bitlib_02_app(void* context) {
    UNUSED(context);
    static const uint8_t lot[3] = {0x12U,0x34U,0x56U};
    static const uint8_t quantity[2] = {0x00U,0x78U};
    InventoryRecord record = {0U,0U};
    furi_check(parse_inventory(lot, quantity, &record));
    furi_check(record.lot == 123456U && record.quantity == 78U);
    const uint8_t malformed_quantity[2] = {0x0AU,0x78U};
    InventoryRecord sentinel = {7654321U, 99U};
    furi_check(!parse_inventory(lot, malformed_quantity, &sentinel));
    furi_check(sentinel.lot == 7654321U && sentinel.quantity == 99U);
    return 0;
}''')

add('b039_val_bitlib_03','scale_bit_lib_field_serialization',['lib/bit_lib/bit_lib.h','lib/bit_lib/bit_lib.c'],
'''Serialize a validated local telemetry record into a four-byte transport view using bit_lib_copy_bits. Input bytes are {0xA6,0xD3,0x5C,0xE1}; the upper four bits must be magic 0xA. Copy its channel nibble from source bit 4 to output bit 4, its sequence byte from source bit 8 to output bit 8, and its measurement byte from source bit 20 to output bit 16. Preserve the destination's existing high nibble 0x5 and low nibble 0xB, yielding exactly {0x56,0xD3,0xCE,0x0B}. If the magic is wrong, return false before changing any output byte; verify this with a corrupted header and a sentinel output. Source and destination storage must be separate.''',
'''This composes three noncontiguous source fields into a compact transport record only after validating the source marker. It checks exact output bytes and retained reserved nibbles, and exercises the no-write-on-invalid-header path. Source and destination arrays are disjoint, avoiding the unsupported overlapping-copy case.''',
r'''#include <furi.h>
#include <lib/bit_lib/bit_lib.h>
#include <stdint.h>
static bool serialize_record(const uint8_t* input, uint8_t* output) {
    if(bit_lib_get_bits(input, 0U, 4U) != 0xAU) return false;
    bit_lib_copy_bits(output, 4U, 4U, input, 4U);
    bit_lib_copy_bits(output, 8U, 8U, input, 8U);
    bit_lib_copy_bits(output, 16U, 8U, input, 20U);
    return true;
}
int32_t b039_val_bitlib_03_app(void* context) {
    UNUSED(context);
    static const uint8_t input[4] = {0xA6U,0xD3U,0x5CU,0xE1U};
    uint8_t output[4] = {0x50U,0xA5U,0x5AU,0x0BU};
    furi_check(serialize_record(input, output));
    static const uint8_t expected[4] = {0x56U,0xD3U,0xCEU,0x0BU};
    for(size_t i = 0; i < sizeof(output); ++i) furi_check(output[i] == expected[i]);
    uint8_t malformed[4] = {0x26U,0xD3U,0x5CU,0xE1U};
    uint8_t sentinel[4] = {0x12U,0x34U,0x56U,0x78U};
    furi_check(!serialize_record(malformed, sentinel));
    static const uint8_t unchanged[4] = {0x12U,0x34U,0x56U,0x78U};
    for(size_t i = 0; i < sizeof(sentinel); ++i) furi_check(sentinel[i] == unchanged[i]);
    return 0;
}''')

add('b039_val_datetime_01','scale_datetime_calendar_conversion',['lib/datetime/datetime.h','lib/datetime/datetime.c'],
'''Generate the next six UTC business-day entries starting Friday 2027-01-29 at 09:30:00. Use datetime_datetime_to_timestamp for the start and advance in exact 86400-second UTC days; use datetime_timestamp_to_datetime to classify each result with Monday=1 through Sunday=7. Skip Saturday and Sunday and verify the emitted date/weekday sequence is Jan 29/Fri, Feb 1/Mon, Feb 2/Tue, Feb 3/Wed, Feb 4/Thu, Feb 5/Fri, all at 09:30:00. This uses no local timezone or daylight-saving assumptions.''',
'''This schedules business days by filtering timestamp-derived weekday values, unlike the existing daily sequence that emits every calendar day. The independently specified fixture spans a weekend and a month boundary, so the test checks both skip control flow and source weekday numbering while retaining UTC wall-clock fields.''',
r'''#include <furi.h>
#include <lib/datetime/datetime.h>
#include <stddef.h>
#include <stdint.h>
int32_t b039_val_datetime_01_app(void* context) {
    UNUSED(context);
    DateTime start = {.hour=9U,.minute=30U,.second=0U,.day=29U,.month=1U,.year=2027U,.weekday=5U};
    uint32_t cursor = datetime_datetime_to_timestamp(&start);
    static const uint8_t expected_month[6] = {1U,2U,2U,2U,2U,2U};
    static const uint8_t expected_day[6] = {29U,1U,2U,3U,4U,5U};
    static const uint8_t expected_weekday[6] = {5U,1U,2U,3U,4U,5U};
    size_t emitted = 0;
    while(emitted < 6U) {
        DateTime candidate = {0};
        datetime_timestamp_to_datetime(cursor, &candidate);
        if(candidate.weekday >= 1U && candidate.weekday <= 5U) {
            furi_check(candidate.month == expected_month[emitted]);
            furi_check(candidate.day == expected_day[emitted]);
            furi_check(candidate.weekday == expected_weekday[emitted]);
            furi_check(candidate.hour == 9U && candidate.minute == 30U && candidate.second == 0U);
            ++emitted;
        }
        cursor += 86400U;
    }
    return 0;
}''')

add('b039_val_datetime_02','scale_datetime_calendar_conversion',['lib/datetime/datetime.h','lib/datetime/datetime.c'],
'''Create a five-month UTC renewal schedule for a rule that bills on day 31, clamping to the last actual day in shorter months. For 2028 at 17:45:00, produce January 31, February 29, March 31, April 30, and May 31. Derive each month length using datetime_is_leap_year and datetime_get_days_per_month, validate each resulting DateTime tuple with datetime_validate_datetime, convert it to a timestamp, and convert back. Compare all five fixed dates and times; do not treat datetime_validate_datetime as a full month/day-calendar check.''',
'''This applies the pinned month-length and leap-year helpers to a recurring billing policy with an explicit clamp rule. It crosses leap February and two 30-day months, then checks converted outputs against a fixed calendar oracle. Component validation is used only after the app policy has produced an in-range day.''',
r'''#include <furi.h>
#include <lib/datetime/datetime.h>
#include <stddef.h>
#include <stdint.h>
int32_t b039_val_datetime_02_app(void* context) {
    UNUSED(context);
    static const uint8_t expected_days[5] = {31U,29U,31U,30U,31U};
    const bool leap = datetime_is_leap_year(2028U);
    furi_check(leap && datetime_get_days_per_year(2028U) == 366U);
    for(uint8_t month = 1U; month <= 5U; ++month) {
        const uint8_t month_length = datetime_get_days_per_month(leap, month);
        const uint8_t due_day = month_length < 31U ? month_length : 31U;
        furi_check(due_day == expected_days[month - 1U]);
        DateTime due = {.hour=17U,.minute=45U,.second=0U,.day=due_day,.month=month,.year=2028U,.weekday=1U};
        furi_check(datetime_validate_datetime(&due));
        const uint32_t timestamp = datetime_datetime_to_timestamp(&due);
        DateTime round_trip = {0};
        datetime_timestamp_to_datetime(timestamp, &round_trip);
        furi_check(round_trip.year == 2028U && round_trip.month == month && round_trip.day == due_day);
        furi_check(round_trip.hour == 17U && round_trip.minute == 45U && round_trip.second == 0U);
    }
    return 0;
}''')

rows=[]
for cid,family,paths,prompt,rationale,code in apps:
 entry=cid+'_app'
 for p in paths:
  m=manifest[p]
  assert m['git_commit']==COMMIT and m['license']=='GPL-3.0'
 seed={'candidate_id':cid,'bucket':'B','task_category':'native_app_synthesis','task_family':family,'origin_type':'pinned_corpus','source_repo':'Momentum-Firmware','repo_key':'momentum','source_paths':paths,'git_commit':COMMIT,'git_blob_shas':{p:manifest[p]['git_blob_sha'] for p in paths},'sha256_hashes':{p:manifest[p]['sha256'] for p in paths},'license':'GPL-3.0','pin_version':1,'developer_prompt':prompt,'architectural_explanation':rationale,'exact_answer_files':{'application.fam':fam(cid,entry),cid+'.c':code},'initial_broken_files':{}}
 rows.append({'id':cid,'split':'validation','scenario':prompt.split('.')[0],'generator':{'model':'gpt-6-luna','effort':'medium','method':'native_agent_authored','session_id':SESSION},'seed':seed})
out=OUT/'candidates.jsonl'
out.write_text(''.join(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n' for r in rows))
print('rows',len(rows),'sha256',hashlib.sha256(out.read_bytes()).hexdigest())
