import json
from pathlib import Path

ROOT=Path('data/luna_dataset_1800')
REGISTRY=json.load((ROOT/'family_registry.json').open())
FAMILIES={r['family']:r for r in REGISTRY['families'] if r['split']=='train'}
MANIFEST={}
for line in open('data/corpus/manifest.jsonl'):
    row=json.loads(line); MANIFEST[row['source_path']]=row
OUT=Path(__file__).parents[1]/'train_candidates.jsonl'
SESSION='01a1894c-a0f5-72f0-a65a-ce26afdba55a'
SHORT={'scale_argument_parsing':'args','scale_string_integer':'strint','scale_varint_encoding':'var','scale_message_queue':'mq','scale_path_helpers':'path','v2_furi_string_builder':'str','scale_hex_conversion':'hex','scale_crc32_calculation':'crc'}
EXTRA={'lib/toolbox/str_buffer.h','lib/toolbox/str_buffer.c'}
counts={k:0 for k in SHORT}
rows=[]

def add(family,scenario,prompt,rationale,body,companions=(),helpers=''):
    counts[family]+=1
    cid=f'b005_train_{SHORT[family]}_{counts[family]:02}'
    paths=set(FAMILIES[family]['sources']) | set(companions)
    if EXTRA & paths:
        paths |= EXTRA
    paths=sorted(paths)
    records=[MANIFEST[p] for p in paths]
    headers=sorted(p for p in paths if p.endswith('.h'))
    includes=['#include <furi.h>']+['#include <'+p+'>' for p in headers if p!='furi/core/base.h']
    c='\n'.join(includes)+'\n\n'+(helpers.rstrip()+'\n\n' if helpers else '')+f'''int32_t {cid}_app(void* p) {{
    UNUSED(p);
{body.rstrip()}
    return 0;
}}
'''
    fam=f'''App(
    appid="{cid}",
    name="{cid} Utility Check",
    apptype=FlipperAppType.EXTERNAL,
    entry_point="{cid}_app",
    stack_size=2048,
    fap_category="Examples",
)
'''
    seed={'candidate_id':cid,'bucket':'B' if any(p.startswith('furi/core/') for p in paths) else 'C','task_category':'furi_hal_api_usage','task_family':family,'origin_type':'pinned_corpus','source_repo':'Momentum-Firmware','repo_key':'momentum','source_paths':paths,'git_commit':records[0]['git_commit'],'git_blob_shas':{p:MANIFEST[p]['git_blob_sha'] for p in paths},'sha256_hashes':{p:MANIFEST[p]['sha256'] for p in paths},'license':'GPL-3.0','pin_version':records[0]['pin_version'],'developer_prompt':prompt,'architectural_explanation':rationale,'exact_answer_files':{'application.fam':fam,cid+'.c':c},'initial_broken_files':{}}
    rows.append({'seed':seed,'split':'train','generator':{'model':'gpt-6-luna','effort':'medium','method':'native_agent_authored','session_id':SESSION},'scenario':scenario})

# Strict CLI option parsing: quoted path, duration, exact option consumption, and type checks.
add('scale_argument_parsing','quoted output path with duration option','Create a complete external app that parses a quoted output path followed by a duration, then validates the path extension and converted milliseconds.','The quoted-string parser keeps spaces in the path; the duration parser consumes the next token as milliseconds. Path helpers verify the `.csv` extension after extraction.','''    FuriString* args = furi_string_alloc_set_str("\\\"/ext/daily logs/run.csv\\\" 250ms");
    FuriString* path = furi_string_alloc();
    FuriString* ext = furi_string_alloc();
    uint32_t delay_ms = 0U;
    furi_check(args_read_probably_quoted_string_and_trim(args, path));
    furi_check(path_contains_only_ascii(furi_string_get_cstr(path)));
    path_extract_ext_str(path, ext);
    furi_check(furi_string_equal_str(ext, ".csv"));
    furi_check(args_read_duration(args, &delay_ms, NULL));
    furi_check(delay_ms == 250U && furi_string_empty(args));
    furi_string_free(ext); furi_string_free(path); furi_string_free(args);''',companions=['lib/toolbox/path.h','lib/toolbox/path.c','furi/core/string.h','furi/core/string.c'])
add('scale_argument_parsing','sample command validates base-prefixed sequence and hex payload','Write an app parsing a command, a base-autodetected sequence number, and a fixed-width hex payload before preparing a compact varint header.','Fields are consumed in order. `strint_to_uint32` interprets `0x2A` with base zero, and the payload parser requires exactly two bytes before the sequence is packed.','''    FuriString* args = furi_string_alloc_set_str("SAMPLE 0x2A 07FF");
    FuriString* command = furi_string_alloc();
    FuriString* sequence_text = furi_string_alloc();
    FuriString* payload_text = furi_string_alloc();
    furi_check(args_read_string_and_trim(args, command));
    furi_check(furi_string_equal_str(command, "SAMPLE"));
    furi_check(args_read_string_and_trim(args, sequence_text));
    furi_check(args_read_string_and_trim(args, payload_text));
    furi_check(furi_string_empty(args));
    uint32_t sequence = 0U; char* end = NULL;
    furi_check(strint_to_uint32(furi_string_get_cstr(sequence_text), &end, &sequence, 0U) == StrintParseNoError);
    furi_check(*end == '\\0' && sequence == 42U);
    uint8_t payload[2] = {0U, 0U};
    furi_check(args_read_hex_bytes(payload_text, payload, sizeof(payload)));
    furi_check(payload[0] == 7U && payload[1] == 0xFFU);
    uint8_t prefix[5] = {0U};
    furi_check(varint_uint32_pack(sequence, prefix) == 1U && prefix[0] == 42U);
    furi_string_free(payload_text); furi_string_free(sequence_text);
    furi_string_free(command); furi_string_free(args);''',companions=['furi/core/string.h','furi/core/string.c','lib/toolbox/strint.h','lib/toolbox/strint.c','lib/toolbox/varint.h','lib/toolbox/varint.c'])
add('scale_argument_parsing','strict option parser rejects trailing unknown option','Create an app that accepts a count and a quoted mode value but rejects any unconsumed trailing option.','The parser checks each expected token and then requires the argument FuriString to be empty, so unknown trailing text cannot be silently accepted.','''    FuriString* args = furi_string_alloc_set_str("--count 5 --mode \\\"fast scan\\\" --mystery");
    FuriString* option = furi_string_alloc();
    FuriString* value = furi_string_alloc();
    int count = 0;
    furi_check(args_read_string_and_trim(args, option) && furi_string_equal_str(option, "--count"));
    furi_check(args_read_int_and_trim(args, &count) && count == 5);
    furi_check(args_read_string_and_trim(args, option) && furi_string_equal_str(option, "--mode"));
    furi_check(args_read_probably_quoted_string_and_trim(args, value));
    furi_check(furi_string_equal_str(value, "fast scan"));
    bool accepted = furi_string_empty(args);
    furi_check(!accepted);
    furi_string_free(value); furi_string_free(option); furi_string_free(args);''',companions=['furi/core/string.h','furi/core/string.c'])
add('scale_argument_parsing','hex validator reports the first invalid nibble offset','Build a diagnostic app that scans one input token and records the exact character offset of its first invalid hex digit.','The scanner advances byte-by-byte with the exported nibble validator and stops at the first rejected character; the reported offset is an index into the token.','''    FuriString* args = furi_string_alloc_set_str("A21G");
    FuriString* token = furi_string_alloc();
    furi_check(args_read_string_and_trim(args, token) && furi_string_empty(args));
    size_t invalid_offset = FURI_STRING_FAILURE;
    for(size_t i = 0U; i < furi_string_size(token); ++i) {
        uint8_t nibble = 0U;
        if(!hex_char_to_hex_nibble(furi_string_get_char(token, i), &nibble)) {
            invalid_offset = i;
            break;
        }
    }
    furi_check(invalid_offset == 3U);
    furi_string_free(token); furi_string_free(args);''',companions=['furi/core/string.h','furi/core/string.c','lib/toolbox/hex.h','lib/toolbox/hex.c'])
add('scale_argument_parsing','option value is range-checked before varint encoding','Create an app that reads a maximum-packet-size option, converts its decimal token, rejects a value outside the allowed protocol range, and encodes only an accepted value.','The parser validates the whole token before encoding. This case accepts 128, checks the application-level bound, and verifies the resulting two-byte unsigned varint.','''    FuriString* args = furi_string_alloc_set_str("--max-payload 128");
    FuriString* option = furi_string_alloc();
    furi_check(args_read_string_and_trim(args, option));
    furi_check(furi_string_equal_str(option, "--max-payload"));
    furi_string_free(option);
    uint32_t limit = 0U; char* end = NULL;
    furi_check(strint_to_uint32(furi_string_get_cstr(args), &end, &limit, 10U) == StrintParseNoError);
    furi_check(*end == '\\0' && limit > 0U && limit <= 256U);
    uint8_t encoded[5] = {0U};
    furi_check(varint_uint32_pack(limit, encoded) == 2U);
    furi_check(encoded[0] == 0x80U && encoded[1] == 0x01U);
    furi_string_free(args);''',companions=['furi/core/string.h','furi/core/string.c','lib/toolbox/strint.h','lib/toolbox/strint.c','lib/toolbox/varint.h','lib/toolbox/varint.c'])

# Delimited integer records: parse each field to its delimiter, aggregate only complete valid records.
add('scale_string_integer','comma-separated signed measurements produce a sum and count','Write an external utility that parses a comma-separated signed measurement record and reports its count and sum.','Each conversion returns a pointer to the first delimiter; the loop validates delimiter placement and commits one value at a time.','''    const char record[] = "12,-3,9";
    const char* cursor = record;
    int32_t total = 0; size_t count = 0U;
    while(*cursor) {
        char* end = NULL; int32_t value = 0;
        furi_check(strint_to_int32(cursor, &end, &value, 10U) == StrintParseNoError);
        furi_check(end > cursor && (*end == ',' || *end == '\\0'));
        total += value; count++;
        cursor = (*end == ',') ? end + 1 : end;
    }
    furi_check(count == 3U && total == 18);''')
add('scale_string_integer','mixed-prefix integer record aggregates explicit radices','Create an app that parses a comma-separated list containing hexadecimal, octal, and binary base-zero integers, then verifies the aggregate.','The parser’s base-zero rules apply independently at each cursor position; the returned end pointer identifies each comma boundary.','''    const char record[] = "0x2A,0755,0b11";
    const char* cursor = record; uint32_t total = 0U; size_t fields = 0U;
    while(*cursor) {
        char* end = NULL; uint32_t value = 0U;
        furi_check(strint_to_uint32(cursor, &end, &value, 0U) == StrintParseNoError);
        furi_check(end > cursor && (*end == ',' || *end == '\\0'));
        total += value; fields++;
        cursor = (*end == ',') ? end + 1 : end;
    }
    furi_check(fields == 3U && total == 538U);''')
add('scale_string_integer','late overflow prevents a partial record summary from being published','Build a parser app that reads comma-separated uint32 fields and aborts when a later field overflows, preserving the prior complete-field summary.','The valid first value is accumulated; the second parse returns StrintParseOverflowError and does not advance the committed cursor or alter the output sentinel.','''    const char record[] = "9,4294967296,4";
    const char* cursor = record; uint32_t total = 0U; size_t committed = 0U;
    char* end = NULL; uint32_t first = 0U;
    furi_check(strint_to_uint32(cursor, &end, &first, 10U) == StrintParseNoError);
    furi_check(*end == ','); total += first; committed++;
    cursor = end + 1;
    uint32_t sentinel = 77U; end = (char*)cursor;
    furi_check(strint_to_uint32(cursor, &end, &sentinel, 10U) == StrintParseOverflowError);
    furi_check(total == 9U && committed == 1U && sentinel == 77U && end == cursor);''')
add('scale_string_integer','validated signed records are emitted as a varint stream','Create an app that parses two signed delimited measurements, packs each into a contiguous signed-varint stream, then decodes them in cursor order.','The parser uses end pointers to delimit fields; the encoder’s returned lengths advance the write cursor, and decoder lengths advance the read cursor.','''    const char record[] = "-17,300";
    int32_t values[2] = {0}; const char* cursor = record;
    for(size_t i = 0U; i < 2U; ++i) {
        char* end = NULL;
        furi_check(strint_to_int32(cursor, &end, &values[i], 10U) == StrintParseNoError);
        furi_check(end > cursor && (i == 1U ? *end == '\\0' : *end == ','));
        cursor = (i == 1U) ? end : end + 1;
    }
    uint8_t stream[10] = {0U}; size_t written = 0U;
    for(size_t i = 0U; i < 2U; ++i) written += varint_int32_pack(values[i], stream + written);
    size_t read = 0U; int32_t decoded = 0;
    for(size_t i = 0U; i < 2U; ++i) {
        size_t used = varint_int32_unpack(&decoded, stream + read, written - read);
        furi_check(decoded == values[i] && used > 0U); read += used;
    }
    furi_check(read == written);''',companions=['lib/toolbox/varint.h','lib/toolbox/varint.c'])

# Byteframe workflows: length prefix, payload, CRC, hex text and varint cursor.
add('scale_varint_encoding','hex payload becomes a length-prefixed CRC frame','Create an app that parses an exact hex payload, writes its length as an unsigned varint, appends bytes, and checks a CRC over the serialized frame.','The prefix length is the byte count, not the hex character count. The frame CRC is computed both over the combined bytes and incrementally over prefix plus payload.','''    FuriString* text = furi_string_alloc_set_str("A1B2C3");
    uint8_t payload[3] = {0U};
    furi_check(hex_chars_to_uint8(furi_string_get_cstr(text), payload));
    uint8_t frame[8] = {0U};
    size_t prefix = varint_uint32_pack(3U, frame);
    memcpy(frame + prefix, payload, sizeof(payload));
    uint32_t full = crc32_calc_buffer(0U, frame, prefix + sizeof(payload));
    uint32_t chained = crc32_calc_buffer(0U, frame, prefix);
    chained = crc32_calc_buffer(chained, payload, sizeof(payload));
    furi_check(full == chained && prefix == 1U && frame[0] == 3U);
    uint32_t decoded_length = 0U;
    furi_check(varint_uint32_unpack(&decoded_length, frame, prefix) == prefix);
    furi_check(decoded_length == sizeof(payload));
    furi_string_free(text);''',companions=['lib/toolbox/hex.h','lib/toolbox/hex.c','lib/toolbox/crc32_calc.h','lib/toolbox/crc32_calc.c'])
add('scale_varint_encoding','valid stream cursor consumes three different varint sizes','Write an app that walks a byte stream of three unsigned varints of different encoded widths and verifies each value and final cursor.','Each unpack result is the number of bytes consumed; the remaining input size is reduced before the next decode, preventing reuse of prior bytes.','''    const uint8_t stream[] = {0x2AU, 0xACU, 0x02U, 0x80U, 0x01U};
    const uint32_t expected[] = {42U, 300U, 128U};
    size_t cursor = 0U;
    for(size_t i = 0U; i < 3U; ++i) {
        uint32_t value = 0U;
        size_t used = varint_uint32_unpack(&value, stream + cursor, sizeof(stream) - cursor);
        furi_check(value == expected[i] && used > 0U);
        cursor += used;
    }
    furi_check(cursor == sizeof(stream));''')
add('scale_varint_encoding','signed reading and sequence form a checksummed frame','Create an app serializing a signed sensor value and unsigned sequence as adjacent varints, then verify the encoded bytes and checksum can be consumed exactly.','The signed packer and unsigned packer produce separate variable-width fields; their returned sizes define the CRC input extent and the decoder cursor.','''    uint8_t frame[10] = {0U}; size_t used = 0U;
    used += varint_int32_pack(-1234, frame + used);
    used += varint_uint32_pack(513U, frame + used);
    furi_check(used == 4U);
    uint32_t checksum = crc32_calc_buffer(0U, frame, used);
    int32_t reading = 0; uint32_t sequence = 0U; size_t cursor = 0U;
    size_t n = varint_int32_unpack(&reading, frame + cursor, used - cursor); cursor += n;
    n = varint_uint32_unpack(&sequence, frame + cursor, used - cursor); cursor += n;
    furi_check(cursor == used && reading == -1234 && sequence == 513U);
    furi_check(checksum == crc32_calc_buffer(0U, frame, cursor));''',companions=['lib/toolbox/crc32_calc.h','lib/toolbox/crc32_calc.c'])
add('scale_varint_encoding','incomplete continuation byte is held until another byte arrives','Build a small stream-reader check that leaves the cursor unchanged when the available byte has its continuation bit set and cannot complete a varint.','The unpacker stops only on a byte without the high continuation bit. The caller checks the available final byte before invoking it and defers consumption of this incomplete one-byte prefix.','''    const uint8_t available[] = {0x80U};
    size_t cursor = 0U;
    bool complete = (available[cursor] & 0x80U) == 0U;
    if(complete) {
        uint32_t value = 0U;
        cursor += varint_uint32_unpack(&value, available + cursor, sizeof(available) - cursor);
    }
    furi_check(!complete && cursor == 0U);''')

# Bounded queue producer/consumer examples with typed records and mutex discipline.
add('scale_message_queue','parsed command is committed as a typed event under mutex','Create an app that parses a command and sequence value, commits one typed event while a normal mutex is held, then consumes and validates that event after releasing the lock.','The event is fully validated before enqueue; acquisition and release statuses are checked, owner identity is checked while held, and queue/mutex allocations are freed after the consumer completes.','''    typedef struct { uint8_t command; uint32_t sequence; } Event;
    FuriString* args = furi_string_alloc_set_str("CAPTURE 77");
    FuriString* word = furi_string_alloc();
    furi_check(args_read_string_and_trim(args, word) && furi_string_equal_str(word, "CAPTURE"));
    furi_check(args_read_string_and_trim(args, word) && furi_string_empty(args));
    uint32_t sequence = 0U; char* end = NULL;
    furi_check(strint_to_uint32(furi_string_get_cstr(word), &end, &sequence, 10U) == StrintParseNoError);
    furi_check(*end == '\\0' && sequence == 77U);
    FuriMutex* mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    FuriMessageQueue* queue = furi_message_queue_alloc(1U, sizeof(Event));
    Event send = {.command = 3U, .sequence = sequence}, receive = {0};
    furi_check(furi_mutex_acquire(mutex, FuriWaitForever) == FuriStatusOk);
    furi_check(furi_mutex_get_owner(mutex) == furi_thread_get_current_id());
    furi_check(furi_message_queue_put(queue, &send, 0U) == FuriStatusOk);
    furi_check(furi_mutex_release(mutex) == FuriStatusOk);
    furi_check(furi_message_queue_get(queue, &receive, 0U) == FuriStatusOk);
    furi_check(receive.command == 3U && receive.sequence == 77U);
    furi_message_queue_free(queue); furi_mutex_free(mutex);
    furi_string_free(word); furi_string_free(args);''',companions=['furi/core/mutex.h','furi/core/mutex.c','lib/toolbox/args.h','lib/toolbox/args.c','lib/toolbox/strint.h','lib/toolbox/strint.c','furi/core/string.h','furi/core/string.c'])
add('scale_message_queue','bounded event batch rejects overflow without losing accepted events','Write an external app that stages two validated events in a two-slot queue while holding a mutex, detects a third enqueue failure, then drains the accepted pair in order.','Zero-timeout failure on the full queue reports resource error; successful entries remain FIFO. The mutex is released before consuming records and both resources are freed.','''    typedef struct { uint16_t kind; uint16_t id; } Event;
    FuriMutex* mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    FuriMessageQueue* queue = furi_message_queue_alloc(2U, sizeof(Event));
    Event a = {.kind = 1U, .id = 10U}, b = {.kind = 2U, .id = 20U};
    Event c = {.kind = 3U, .id = 30U}, got = {0};
    furi_check(furi_mutex_acquire(mutex, 0U) == FuriStatusOk);
    furi_check(furi_message_queue_put(queue, &a, 0U) == FuriStatusOk);
    furi_check(furi_message_queue_put(queue, &b, 0U) == FuriStatusOk);
    furi_check(furi_message_queue_put(queue, &c, 0U) == FuriStatusErrorResource);
    furi_check(furi_message_queue_get_count(queue) == 2U);
    furi_check(furi_mutex_release(mutex) == FuriStatusOk);
    furi_check(furi_message_queue_get(queue, &got, 0U) == FuriStatusOk && got.id == 10U);
    furi_check(furi_message_queue_get(queue, &got, 0U) == FuriStatusOk && got.id == 20U);
    furi_message_queue_free(queue); furi_mutex_free(mutex);''',companions=['furi/core/mutex.h','furi/core/mutex.c'])
add('scale_message_queue','invalid parsed record leaves the queue unchanged','Create a transactional command-ingest app that rejects an overflowing sequence field before acquiring the queue lock or enqueueing anything.','Parsing into a temporary value fails with overflow; because the application commits only after complete validation, count remains zero and the mutex has no owner.','''    FuriString* args = furi_string_alloc_set_str("EVENT 4294967296");
    FuriString* token = furi_string_alloc();
    furi_check(args_read_string_and_trim(args, token));
    furi_check(args_read_string_and_trim(args, token) && furi_string_empty(args));
    FuriMessageQueue* queue = furi_message_queue_alloc(2U, sizeof(uint32_t));
    FuriMutex* mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    uint32_t sequence = 0U; char* end = NULL;
    furi_check(strint_to_uint32(furi_string_get_cstr(token), &end, &sequence, 10U) == StrintParseOverflowError);
    furi_check(furi_message_queue_get_count(queue) == 0U);
    furi_check(furi_mutex_get_owner(mutex) == NULL);
    furi_mutex_free(mutex); furi_message_queue_free(queue);
    furi_string_free(token); furi_string_free(args);''',companions=['furi/core/mutex.h','furi/core/mutex.c','lib/toolbox/args.h','lib/toolbox/args.c','furi/core/string.h','furi/core/string.c','lib/toolbox/strint.h','lib/toolbox/strint.c'])
add('scale_message_queue','invalid second event rolls back a staged batch with queue reset','Build an app that stages one event, detects a malformed second event, resets the queue as a batch rollback while protected by a mutex, and verifies capacity is restored.','The reset API clears all pending entries and reports success in task context; lock release follows reset, then count/space confirm no partial batch was published.','''    FuriMessageQueue* queue = furi_message_queue_alloc(2U, sizeof(uint8_t));
    FuriMutex* mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    uint8_t first = 4U;
    furi_check(furi_mutex_acquire(mutex, FuriWaitForever) == FuriStatusOk);
    furi_check(furi_message_queue_put(queue, &first, 0U) == FuriStatusOk);
    const char malformed[] = "2x"; char* end = NULL; uint32_t second = 0U;
    furi_check(strint_to_uint32(malformed, &end, &second, 10U) == StrintParseNoError);
    furi_check(*end == 'x');
    furi_check(furi_message_queue_reset(queue) == FuriStatusOk);
    furi_check(furi_mutex_release(mutex) == FuriStatusOk);
    furi_check(furi_message_queue_get_count(queue) == 0U);
    furi_check(furi_message_queue_get_space(queue) == 2U);
    furi_mutex_free(mutex); furi_message_queue_free(queue);''',companions=['furi/core/mutex.h','furi/core/mutex.c','lib/toolbox/strint.h','lib/toolbox/strint.c'])

# Hierarchical path workflows: normalize, split, classify, and filter complete candidate paths.
add('scale_path_helpers','normalize a hierarchy and recover its parent and leaf','Create an app that joins a base directory, month folder, and report filename, then extracts the normalized parent, basename, and extension.','Each append removes boundary slash padding before joining. The final path is then decomposed using the public dirname, basename, and extension helpers.','''    FuriString* path = furi_string_alloc_set_str(" /ext/logs/// ");
    path_append(path, "2026/07/");
    path_append(path, "summary.csv");
    FuriString* dir = furi_string_alloc(); FuriString* base = furi_string_alloc(); FuriString* ext = furi_string_alloc();
    path_extract_dirname(furi_string_get_cstr(path), dir);
    path_extract_basename(furi_string_get_cstr(path), base);
    path_extract_ext_str(path, ext);
    furi_check(furi_string_equal_str(path, "/ext/logs/2026/07/summary.csv"));
    furi_check(furi_string_equal_str(dir, "/ext/logs/2026/07"));
    furi_check(furi_string_equal_str(base, "summary.csv"));
    furi_check(furi_string_equal_str(ext, ".csv"));
    furi_string_free(ext); furi_string_free(base); furi_string_free(dir); furi_string_free(path);''',companions=['furi/core/string.h','furi/core/string.c'])
add('scale_path_helpers','filter a path list by safe basename and required extension','Write a utility that classifies several candidate paths and counts those with ASCII-safe names and a `.txt` extension.','The filtering loop uses basename validation and extension extraction independently; only matching complete paths contribute to the count.','''    const char* candidates[] = {"/ext/notes/a.txt", "/ext/notes/b.bin", "/ext/notes/bad?.txt"};
    size_t accepted = 0U;
    for(size_t i = 0U; i < sizeof(candidates) / sizeof(candidates[0]); ++i) {
        FuriString* path = furi_string_alloc_set_str(candidates[i]);
        FuriString* ext = furi_string_alloc();
        path_extract_ext_str(path, ext);
        if(path_contains_only_ascii(candidates[i]) && furi_string_equal_str(ext, ".txt")) accepted++;
        furi_string_free(ext); furi_string_free(path);
    }
    furi_check(accepted == 1U);''',companions=['furi/core/string.h','furi/core/string.c'])
add('scale_path_helpers','quoted relative path is rooted and canonicalized','Create an app that parses a quoted relative filename, roots it under an application directory, and checks its final path components.','The argument parser preserves the quoted relative path; path_concat replaces the output with the rooted path and normalizes the join before basename/extension inspection.','''    FuriString* args = furi_string_alloc_set_str("\\\"reports/week 1.csv\\\"");
    FuriString* relative = furi_string_alloc(); FuriString* output = furi_string_alloc_set_str("stale");
    furi_check(args_read_probably_quoted_string_and_trim(args, relative));
    furi_check(furi_string_empty(args));
    path_concat("/ext/apps/", furi_string_get_cstr(relative), output);
    FuriString* base = furi_string_alloc(); FuriString* ext = furi_string_alloc();
    path_extract_basename(furi_string_get_cstr(output), base); path_extract_ext_str(output, ext);
    furi_check(furi_string_equal_str(output, "/ext/apps/reports/week 1.csv"));
    furi_check(furi_string_equal_str(base, "week 1.csv") && furi_string_equal_str(ext, ".csv"));
    furi_string_free(ext); furi_string_free(base); furi_string_free(output); furi_string_free(relative); furi_string_free(args);''',companions=['furi/core/string.h','furi/core/string.c','lib/toolbox/args.h','lib/toolbox/args.c'])
add('scale_path_helpers','path component classification excludes directory dots','Build an app classifying an archive filename in a dotted directory and confirming extension extraction uses the final dot after the final slash.','The helper only returns an extension when the last dot follows the last slash; dots in parent directory names do not become the filename extension.','''    FuriString* path = furi_string_alloc_set_str("/data.v2/export/backup.tar");
    FuriString* ext = furi_string_alloc(); FuriString* base = furi_string_alloc();
    path_extract_ext_str(path, ext); path_extract_basename(furi_string_get_cstr(path), base);
    furi_check(furi_string_equal_str(ext, ".tar"));
    furi_check(furi_string_equal_str(base, "backup.tar"));
    furi_string_free(base); furi_string_free(ext); furi_string_free(path);''',companions=['furi/core/string.h','furi/core/string.c'])

# Append-only string ownership and structured records with checksums.
add('v2_furi_string_builder','append-only status log snapshots remain stable after later appends','Create an app that builds a formatted status log, stores owned snapshots of successive revisions, and computes a checksum of the final log.','`str_buffer_make_owned_clone` duplicates each current C string; later formatted appends do not mutate prior snapshots. All clones are released together after validation.','''    StrBuffer snapshots = {0};
    FuriString* log = furi_string_alloc_set_str("BOOT");
    const char* initial = str_buffer_make_owned_clone(&snapshots, furi_string_get_cstr(log));
    furi_string_cat_printf(log, ":%s", "READY");
    const char* ready = str_buffer_make_owned_clone(&snapshots, furi_string_get_cstr(log));
    furi_string_cat_printf(log, ":%u", 2U);
    furi_check(strcmp(initial, "BOOT") == 0);
    furi_check(strcmp(ready, "BOOT:READY") == 0);
    furi_check(furi_string_equal_str(log, "BOOT:READY:2"));
    uint32_t crc = crc32_calc_buffer(0U, furi_string_get_cstr(log), furi_string_size(log));
    furi_check(crc != 0U && snapshots.n_owned_strings == 2U);
    str_buffer_clear_all_clones(&snapshots);
    furi_string_free(log);''',companions=['lib/toolbox/str_buffer.h','lib/toolbox/str_buffer.c','lib/toolbox/crc32_calc.h','lib/toolbox/crc32_calc.c'])
add('v2_furi_string_builder','semicolon telemetry row is sliced, validated, and summarized','Write an app that splits one semicolon-delimited telemetry record into name, integer, and status fields, validates the integer, and formats a summary string.','Character search supplies exact delimiters and `furi_string_set_n` copies each span. The integer converter must stop at the field’s NUL terminator before the summary is built.','''    FuriString* row = furi_string_alloc_set_str("TEMP;42;OK");
    size_t first = furi_string_search_char(row, ';', 0U);
    size_t second = furi_string_search_char(row, ';', first + 1U);
    furi_check(first == 4U && second == 7U);
    FuriString* name = furi_string_alloc(); FuriString* number = furi_string_alloc(); FuriString* status = furi_string_alloc();
    furi_string_set_n(name, row, 0U, first);
    furi_string_set_n(number, row, first + 1U, second - first - 1U);
    furi_string_set_n(status, row, second + 1U, furi_string_size(row) - second - 1U);
    int32_t reading = 0; char* end = NULL;
    furi_check(strint_to_int32(furi_string_get_cstr(number), &end, &reading, 10U) == StrintParseNoError);
    furi_check(*end == '\\0' && reading == 42 && furi_string_equal_str(status, "OK"));
    FuriString* summary = furi_string_alloc_printf("%s=%ld/%s", furi_string_get_cstr(name), (long)reading, furi_string_get_cstr(status));
    furi_check(furi_string_equal_str(summary, "TEMP=42/OK"));
    furi_string_free(summary); furi_string_free(status); furi_string_free(number); furi_string_free(name); furi_string_free(row);''',companions=['lib/toolbox/strint.h','lib/toolbox/strint.c'])
add('v2_furi_string_builder','owned token snapshots survive source reset','Create an app that clones two parsed tokens into a StrBuffer, resets the scratch FuriString between tokens, and verifies both owned values before bulk cleanup.','The scratch string is reused and cleared, while each clone is independently owned; the original token snapshots remain valid until `str_buffer_clear_all_clones`.','''    StrBuffer tokens = {0};
    FuriString* scratch = furi_string_alloc_set_str("ALPHA");
    const char* first = str_buffer_make_owned_clone(&tokens, furi_string_get_cstr(scratch));
    furi_string_reset(scratch);
    furi_string_set_str(scratch, "BETA");
    const char* second = str_buffer_make_owned_clone(&tokens, furi_string_get_cstr(scratch));
    furi_string_reset(scratch);
    furi_check(strcmp(first, "ALPHA") == 0 && strcmp(second, "BETA") == 0);
    furi_check(tokens.n_owned_strings == 2U && tokens.owned_strings != NULL);
    str_buffer_clear_all_clones(&tokens);
    furi_check(tokens.owned_strings == NULL);
    furi_string_free(scratch);''')
add('v2_furi_string_builder','formatted summary and checksum cover the same byte range','Build a deterministic diagnostic summary from typed fields, then verify its CRC using exactly the FuriString byte length rather than the allocated capacity.','Formatting first produces the complete text; CRC receives the pointer and `furi_string_size` byte count, excluding the terminating NUL.','''    FuriString* summary = furi_string_alloc_printf("ERR:%u:%s", 7U, "timeout");
    const char* bytes = furi_string_get_cstr(summary);
    size_t length = furi_string_size(summary);
    uint32_t crc = crc32_calc_buffer(0U, bytes, length);
    furi_check(length == strlen("ERR:7:timeout"));
    furi_check(crc == crc32_calc_buffer(0U, bytes, strlen(bytes)));
    furi_check(crc != crc32_calc_buffer(0U, bytes, length + 1U));
    furi_string_free(summary);''',companions=['lib/toolbox/crc32_calc.h','lib/toolbox/crc32_calc.c'])

# Hex ingestion -> canonical output and checksummed payload.
add('scale_hex_conversion','parsed lowercase hex payload is emitted as canonical uppercase text','Create an app that reads a command payload as byte pairs, validates both bytes, and writes canonical uppercase hex characters.','`args_read_hex_bytes` applies exact token width; `uint8_to_hex_chars` formats exactly four characters without appending a terminator, so comparison uses the fixed output span.','''    FuriString* args = furi_string_alloc_set_str("a10f");
    uint8_t payload[2] = {0U, 0U}; uint8_t canonical[4] = {0U};
    furi_check(args_read_hex_bytes(args, payload, 2U));
    furi_check(payload[0] == 0xA1U && payload[1] == 0x0FU);
    uint8_to_hex_chars(payload, canonical, 4);
    furi_check(memcmp(canonical, "A10F", 4U) == 0);
    furi_string_free(args);''',companions=['lib/toolbox/args.h','lib/toolbox/args.c'])
add('scale_hex_conversion','hex command payload becomes a CRC-checked record','Build an app that parses a command containing a two-byte hex payload and expected CRC text, then compares the computed CRC after conversion.','Each field is read from the command in order; payload bytes are decoded before CRC calculation and the expected checksum is independently parsed as a uint32 hex integer.','''    FuriString* args = furi_string_alloc_set_str("FRAME 010203 55BC801D");
    FuriString* word = furi_string_alloc();
    furi_check(args_read_string_and_trim(args, word) && furi_string_equal_str(word, "FRAME"));
    furi_check(args_read_string_and_trim(args, word));
    uint8_t payload[4] = {0U};
    furi_check(hex_chars_to_uint8(furi_string_get_cstr(word), payload));
    furi_check(args_read_string_and_trim(args, word) && furi_string_empty(args));
    uint32_t expected = 0U; char* end = NULL;
    furi_check(strint_to_uint32(furi_string_get_cstr(word), &end, &expected, 16U) == StrintParseNoError);
    furi_check(*end == '\\0');
    uint32_t actual = crc32_calc_buffer(0U, payload, 3U);
    furi_check(actual == expected);
    furi_string_free(word); furi_string_free(args);''',companions=['furi/core/string.h','furi/core/string.c','lib/toolbox/strint.h','lib/toolbox/strint.c','lib/toolbox/crc32_calc.h','lib/toolbox/crc32_calc.c'])
add('scale_hex_conversion','invalid payload offset is converted into a byte diagnostic','Create an app that converts the first rejected nibble position into its containing byte index and high/low nibble position.','The scanner stops at the first unrecognized nibble. Integer division and remainder map character offset three to byte one, low nibble.','''    const char input[] = "A10G";
    size_t invalid = sizeof(input) - 1U;
    for(size_t i = 0U; i < sizeof(input) - 1U; ++i) {
        uint8_t nibble = 0U;
        if(!hex_char_to_hex_nibble(input[i], &nibble)) { invalid = i; break; }
    }
    furi_check(invalid == 3U);
    furi_check(invalid / 2U == 1U && (invalid % 2U) == 1U);''')

# Keep this batch focused on composed parser/record workflows; no unsupported SimpleArray usage.
if len(rows)!=28: raise RuntimeError(f'expected 28 meaningful scenarios; generated {len(rows)}')
def valid_c_string_arg(code, function_name):
    """Require one well-formed C string argument and no stray tokens before `)`."""
    marker = function_name + "("
    for line in code.splitlines():
        pos = line.find(marker)
        if pos < 0:
            continue
        tail = line[pos + len(marker):].lstrip()
        if not tail.startswith('"'):
            continue
        i = 1
        while i < len(tail):
            if tail[i] == "\\":
                i += 2
                continue
            if tail[i] == '"':
                return tail[i + 1:].lstrip().startswith(')')
            i += 1
        return False
    return True

for row in rows:
    seed=row['seed']; code=next(v for k,v in seed['exact_answer_files'].items() if k.endswith('.c'))
    if not valid_c_string_arg(code, 'furi_string_alloc_set_str'):
        raise RuntimeError(f'broken C string literal in {seed["candidate_id"]}')
    if not all(line.startswith('#include <') or line.startswith('#include "') for line in code.splitlines() if line.startswith('#include')):
        raise RuntimeError(f'malformed include in {seed["candidate_id"]}')
with OUT.open('w') as f:
    for row in rows: f.write(json.dumps(row,ensure_ascii=False,separators=(',',':'))+'\n')
print('wrote',len(rows),counts)
