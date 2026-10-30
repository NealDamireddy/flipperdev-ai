import json, hashlib
from pathlib import Path
root=Path('/Users/nealdamireddy/Documents/ChatGPT/flipper zero')
data=root/'data/luna_dataset_1800'
out=data/'batches/batch_037'
manifest={d['source_path']:d for d in map(json.loads,open(root/'data/corpus/manifest.jsonl'))}
common='lib/infrared/encoder_decoder/'
base=[common+'infrared.h',common+'infrared.c']
necproto=[common+'nec/infrared_protocol_nec.c',common+'nec/infrared_protocol_nec.h',common+'nec/infrared_protocol_nec_i.h']
sircproto=[common+'sirc/infrared_protocol_sirc.c',common+'sirc/infrared_protocol_sirc.h',common+'sirc/infrared_protocol_sirc_i.h']
common_enc=[common+'common/infrared_common_encoder.c',common+'common/infrared_common_i.h']
common_dec=[common+'common/infrared_common_decoder.c',common+'common/infrared_common_i.h']

def fam(appid,entry):
 return f'''App(\n    appid="{appid}",\n    name="{appid} Offline IR Tool",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="{entry}",\n    stack_size=4096,\n    fap_category="Examples",\n)\n'''

def header():
 return '''#include <infrared.h>\n#include <stdbool.h>\n#include <stddef.h>\n#include <stdint.h>\n#include <string.h>\n'''

def trace_helpers():
 return r'''
typedef struct { bool level; uint32_t duration; } Timing;

static void append(Timing* trace, size_t* count, bool level, uint32_t duration) {
    if(*count >= 80U) return;
    trace[*count].level = level;
    trace[*count].duration = duration;
    ++*count;
}

/* Independent NEC pulse-distance fixture based on the published format. */
static size_t build_nec_trace(Timing* trace, bool include_gap) {
    static const uint8_t bytes[4] = {0x10U, 0xEFU, 0x5AU, 0xA5U};
    size_t count = 0;
    append(trace, &count, false, 110000U);
    append(trace, &count, true, 9000U);
    append(trace, &count, false, 4500U);
    for(size_t byte = 0; byte < 4U; ++byte) {
        for(size_t bit = 0; bit < 8U; ++bit) {
            const bool value = ((bytes[byte] >> bit) & 1U) != 0U;
            append(trace, &count, true, 560U);
            append(trace, &count, false, value ? 1690U : 560U);
        }
    }
    append(trace, &count, true, 560U);
    if(include_gap) append(trace, &count, false, 110000U);
    return count;
}

/* Independent SIRC fixture: 7 command bits followed by 5 address bits, LSB first. */
static size_t build_sirc_trace(Timing* trace) {
    static const bool bits[12] = {
        false, true, false, true, false, true, false,
        true, false, true, false, false,
    };
    size_t count = 0;
    append(trace, &count, false, 10000U);
    append(trace, &count, true, 2400U);
    append(trace, &count, false, 600U);
    for(size_t bit = 0; bit < 12U; ++bit) {
        append(trace, &count, true, bits[bit] ? 1200U : 600U);
        if(bit + 1U < 12U) append(trace, &count, false, 600U);
    }
    return count;
}

static bool drain_and_match(
    InfraredEncoderHandler* encoder,
    const Timing* expected,
    size_t expected_count) {
    size_t count = 0;
    uint32_t duration = 0;
    bool level = false;
    for(;;) {
        const InfraredStatus status = infrared_encode(encoder, &duration, &level);
        if(status != InfraredStatusOk && status != InfraredStatusDone) return false;
        if(count >= expected_count || level != expected[count].level || duration != expected[count].duration) {
            return false;
        }
        ++count;
        if(status == InfraredStatusDone) return count == expected_count;
    }
}
'''

apps=[]
# 01 metadata gate
id='b037_test_ir_meta_01'; entry=id+'_app'
code=header()+r'''
static uint32_t width_mask(uint8_t width) {
    if(width == 0U) return 0U;
    if(width >= 32U) return UINT32_MAX;
    return (1UL << width) - 1U;
}

typedef struct {
    const char* name;
    InfraredProtocol protocol;
    uint8_t address_bits;
    uint8_t command_bits;
    uint32_t frequency;
} ProtocolRow;

int32_t b037_test_ir_meta_01_app(void* context) {
    (void)context;
    static const ProtocolRow rows[] = {
        {"NEC", InfraredProtocolNEC, 8U, 8U, 38000U},
        {"SIRC20", InfraredProtocolSIRC20, 13U, 7U, 40000U},
    };
    for(size_t i = 0; i < sizeof(rows) / sizeof(rows[0]); ++i) {
        const InfraredProtocol protocol = infrared_get_protocol_by_name(rows[i].name);
        if(!infrared_is_protocol_valid(protocol) || protocol != rows[i].protocol) return 1;
        if(strcmp(infrared_get_protocol_name(protocol), rows[i].name) != 0) return 2;
        if(infrared_get_protocol_address_length(protocol) != rows[i].address_bits) return 3;
        if(infrared_get_protocol_command_length(protocol) != rows[i].command_bits) return 4;
        if(infrared_get_protocol_frequency(protocol) != rows[i].frequency) return 5;
        const uint32_t address = (rows[i].address_bits == 8U) ? 0x10U : 0x1234U;
        const uint32_t command = 0x2AU;
        if((address & ~width_mask(rows[i].address_bits)) != 0U) return 6;
        if((command & ~width_mask(rows[i].command_bits)) != 0U) return 7;
    }
    const InfraredProtocol unknown = infrared_get_protocol_by_name("NO_SUCH_FORMAT");
    if(unknown != InfraredProtocolUnknown || infrared_is_protocol_valid(unknown)) return 8;
    return 0;
}
'''
prompt='''Build an offline metadata preflight for a local IR fixture catalog. Resolve the exact protocol names NEC and SIRC20, check each result with infrared_is_protocol_valid before calling any metadata getter, and compare address width, command width, and carrier frequency with the supplied catalog rows. Use the source-reported widths to reject values that do not fit before any encoder reset. An unknown name must return InfraredProtocolUnknown and must not reach an asserting getter. This utility only checks synthetic metadata and message fields; it must not send or capture a signal.'''
rationale='''The app uses the public protocol lookup and metadata boundary to validate fixture records before later codec work. It applies width masks safely and rejects unknown protocol values before the source getters that assert on invalid enums. The oracle is a fixed two-row independent catalog, not a call to the encoder.'''
apps.append((id,entry,code,prompt,rationale,base+necproto+sircproto))
# 02 exact bounded NEC encoder trace
id='b037_test_ir_encode_01'; entry=id+'_app'
code=header()+trace_helpers()+r'''
int32_t b037_test_ir_encode_01_app(void* context) {
    (void)context;
    Timing expected[80];
    const size_t expected_count = build_nec_trace(expected, false);
    if(expected_count != 68U) return 1;
    InfraredEncoderHandler* encoder = infrared_alloc_encoder();
    if(!encoder) return 2;
    const InfraredMessage message = {
        .protocol = InfraredProtocolNEC, .address = 0x10U, .command = 0x5AU, .repeat = false,
    };
    infrared_reset_encoder(encoder, &message);
    const bool matches = drain_and_match(encoder, expected, expected_count);
    infrared_free_encoder(encoder);
    return matches ? 0 : 3;
}
'''
prompt='''Create a bounded offline waveform preview for one synthetic NEC record: address 0x10, command 0x5A, non-repeat. Drain infrared_encode into a local trace and stop at the first InfraredStatusDone. Compare every level and duration with the independent standard-format fixture: initial low idle 110000 us; header mark/space 9000/4500 us; 560 us marks; 0 spaces 560 us; 1 spaces 1690 us; address and command followed by their complements, least-significant bit first; and a final 560 us mark. Return nonzero on any mismatch. Do not call a transmit, worker, or HAL API, and do not validate by decoding the generated output.'''
rationale='''This tests the encoder's finite-frame status boundary and exact level/duration sequence against an independent standard NEC fixture. Stopping at the first Done avoids accidentally incorporating a repeat interval. The message and expected trace are fixed local data; decoder output is not used as an oracle.'''
apps.append((id,entry,code,prompt,rationale,base+common_enc+necproto+[common+'nec/infrared_encoder_nec.c']))
# 03 same handler reconfigured across protocol families
id='b037_test_ir_encode_02'; entry=id+'_app'
code=header()+trace_helpers()+r'''
int32_t b037_test_ir_encode_02_app(void* context) {
    (void)context;
    Timing nec[80], sirc[80];
    const size_t nec_count = build_nec_trace(nec, false);
    const size_t sirc_count = build_sirc_trace(sirc);
    if(nec_count != 68U || sirc_count != 26U) return 1;
    InfraredEncoderHandler* encoder = infrared_alloc_encoder();
    if(!encoder) return 2;
    const InfraredMessage first = {
        .protocol = InfraredProtocolNEC, .address = 0x10U, .command = 0x5AU, .repeat = false,
    };
    infrared_reset_encoder(encoder, &first);
    if(!drain_and_match(encoder, nec, nec_count)) {
        infrared_free_encoder(encoder);
        return 3;
    }
    const InfraredMessage second = {
        .protocol = InfraredProtocolSIRC, .address = 5U, .command = 0x2AU, .repeat = false,
    };
    infrared_reset_encoder(encoder, &second);
    const bool matches = drain_and_match(encoder, sirc, sirc_count);
    infrared_free_encoder(encoder);
    return matches ? 0 : 4;
}
'''
prompt='''Build an offline two-entry waveform preview that reuses one InfraredEncoderHandler across a NEC record and a SIRC record. The first record is NEC address 0x10/command 0x5A; drain it through its first Done and compare its whole trace with the fixed NEC fixture. Then call infrared_reset_encoder with SIRC address 5/command 0x2A, drain through Done, and compare against the independent SIRC fixture: low idle 10000 us, 2400/600 us preamble, 7 command bits followed by 5 address bits least-significant first, 1200 us mark for one, 600 us mark for zero, and 600 us spaces. Return nonzero on any wrong sample, count, or status. Do not use the decoder as an oracle or call any transmission API.'''
rationale='''Unlike a single-frame preview, this checks the public encoder's protocol-switch lifecycle on one handler and verifies two independently specified traces. It exercises replacement of protocol-specific encoder state and prevents stale NEC output from leaking into the SIRC record.'''
apps.append((id,entry,code,prompt,rationale,base+common_enc+necproto+sircproto+[common+'nec/infrared_encoder_nec.c',common+'sirc/infrared_encoder_sirc.c']))
# 04 decoder message ownership
id='b037_test_ir_decode_01'; entry=id+'_app'
code=header()+trace_helpers()+r'''
int32_t b037_test_ir_decode_01_app(void* context) {
    (void)context;
    Timing fixture[80];
    const size_t count = build_nec_trace(fixture, true);
    InfraredDecoderHandler* decoder = infrared_alloc_decoder();
    if(!decoder) return 1;
    InfraredMessage copied = {.protocol = InfraredProtocolUnknown, .address = 0, .command = 0, .repeat = false};
    bool found = false;
    for(size_t i = 0; i < count; ++i) {
        const InfraredMessage* borrowed = infrared_decode(decoder, fixture[i].level, fixture[i].duration);
        if(borrowed) {
            copied = *borrowed;
            found = true;
            break;
        }
    }
    if(!found) {
        infrared_free_decoder(decoder);
        return 2;
    }
    infrared_reset_decoder(decoder);
    const bool correct = copied.protocol == InfraredProtocolNEC && copied.address == 0x10U &&
                         copied.command == 0x5AU && !copied.repeat;
    infrared_free_decoder(decoder);
    return correct ? 0 : 3;
}
'''
prompt='''Write an offline decoder journal reader for one fixed synthetic NEC timing record. Feed the supplied local standard-format fixture to one InfraredDecoderHandler. When infrared_decode returns a message, copy its protocol, address, command, and repeat fields immediately before making another handler call. Then reset and free the handler and validate that the copied record still contains NEC, address 0x10, command 0x5A, repeat=false. Return a nonzero result if no complete frame appears or any field differs. The fixture contains an ending idle interval and is not captured from hardware.'''
rationale='''The app validates the decoder's public streaming boundary and the ownership rule for its borrowed InfraredMessage pointer. It copies fields before reset/free and uses an independent timing fixture with fixed expected semantics.'''
apps.append((id,entry,code,prompt,rationale,base+common_dec+necproto+[common+'nec/infrared_decoder_nec.c']))
# 05 delayed SIRC ready check
id='b037_test_ir_sirc_01'; entry=id+'_app'
code=header()+trace_helpers()+r'''
int32_t b037_test_ir_sirc_01_app(void* context) {
    (void)context;
    Timing fixture[80];
    const size_t count = build_sirc_trace(fixture);
    InfraredDecoderHandler* decoder = infrared_alloc_decoder();
    if(!decoder) return 1;
    bool premature = false;
    for(size_t i = 0; i < count; ++i) {
        if(infrared_decode(decoder, fixture[i].level, fixture[i].duration)) premature = true;
    }
    const InfraredMessage* borrowed = infrared_check_decoder_ready(decoder);
    if(!borrowed) {
        infrared_free_decoder(decoder);
        return 2;
    }
    const InfraredMessage copied = *borrowed;
    infrared_free_decoder(decoder);
    if(premature) return 3;
    if(copied.protocol != InfraredProtocolSIRC || copied.address != 5U ||
       copied.command != 0x2AU || copied.repeat) return 4;
    return 0;
}
'''
prompt='''Implement an offline SIRC timing-record validator for one fixed 12-bit synthetic frame. Feed the locally supplied timing intervals through infrared_decode and require that no complete message is returned during the final bit timing. After the fixture's frame-ending idle timeout, call infrared_check_decoder_ready, copy the returned message before any other handler call, and check protocol SIRC, address 5, command 0x2A, repeat=false. Return nonzero if completion is reported too early, check-ready yields nothing, or the fields disagree. Do not infer SIRC repeats; the pinned decoder reports repeat=false because SIRC repeat detection is unspecified.'''
rationale='''SIRC supports multiple frame lengths and the decoder cannot know the message boundary from the final payload bit alone. This app covers the timeout-driven check-ready API boundary with an independent SIRC timing fixture and checks the source-defined non-repeat result.'''
apps.append((id,entry,code,prompt,rationale,base+common_dec+sircproto+[common+'sirc/infrared_decoder_sirc.c']))
# 06 NEC held-key repeat semantics
id='b037_test_ir_repeat_01'; entry=id+'_app'
code=header()+trace_helpers()+r'''
int32_t b037_test_ir_repeat_01_app(void* context) {
    (void)context;
    Timing fixture[80];
    const size_t count = build_nec_trace(fixture, true);
    InfraredDecoderHandler* decoder = infrared_alloc_decoder();
    if(!decoder) return 1;
    InfraredMessage first = {.protocol = InfraredProtocolUnknown};
    bool first_found = false;
    for(size_t i = 0; i < count; ++i) {
        const InfraredMessage* message = infrared_decode(decoder, fixture[i].level, fixture[i].duration);
        if(message) { first = *message; first_found = true; break; }
    }
    if(!first_found || first.protocol != InfraredProtocolNEC || first.address != 0x10U ||
       first.command != 0x5AU || first.repeat) {
        infrared_free_decoder(decoder);
        return 2;
    }
    static const Timing repeat[] = {{false, 110000U}, {true, 9000U}, {false, 2250U}, {true, 560U}};
    InfraredMessage held = {.protocol = InfraredProtocolUnknown};
    bool repeat_found = false;
    for(size_t i = 0; i < sizeof(repeat) / sizeof(repeat[0]); ++i) {
        const InfraredMessage* message = infrared_decode(decoder, repeat[i].level, repeat[i].duration);
        if(message) { held = *message; repeat_found = true; }
    }
    infrared_free_decoder(decoder);
    if(!repeat_found) return 3;
    return (held.protocol == first.protocol && held.address == first.address &&
            held.command == first.command && held.repeat) ? 0 : 4;
}
'''
prompt='''Build an offline held-key timeline checker from a fixed NEC message followed by the standard NEC repeat frame. Feed the initial frame to one decoder, copy and verify its NEC address 0x10/command 0x5A with repeat=false, then feed the repeat gap and repeat mark/space/tail intervals. Copy the repeated result and require the same protocol/address/command with repeat=true. Count it as a continuation of the prior synthetic key record. Do not infer repeat from matching address/command alone, and do not call transmit or capture APIs.'''
rationale='''The NEC decoder recognizes a repeat frame that carries no address or command and marks the prior decoded message with repeat=true. This checks protocol-specific held-key semantics independently from ordinary frame decoding.'''
apps.append((id,entry,code,prompt,rationale,base+common_dec+necproto+[common+'nec/infrared_decoder_nec.c']))
# 07 decoder record boundary recovery
id='b037_test_ir_reset_01'; entry=id+'_app'
code=header()+trace_helpers()+r'''
int32_t b037_test_ir_reset_01_app(void* context) {
    (void)context;
    InfraredDecoderHandler* decoder = infrared_alloc_decoder();
    if(!decoder) return 1;
    static const Timing partial[] = {{false, 110000U}, {true, 9000U}, {false, 1800U}};
    for(size_t i = 0; i < sizeof(partial) / sizeof(partial[0]); ++i) {
        if(infrared_decode(decoder, partial[i].level, partial[i].duration)) {
            infrared_free_decoder(decoder);
            return 2;
        }
    }
    infrared_reset_decoder(decoder);
    Timing fixture[80];
    const size_t count = build_nec_trace(fixture, true);
    InfraredMessage copied = {.protocol = InfraredProtocolUnknown};
    bool found = false;
    for(size_t i = 0; i < count; ++i) {
        const InfraredMessage* message = infrared_decode(decoder, fixture[i].level, fixture[i].duration);
        if(message) { copied = *message; found = true; break; }
    }
    infrared_free_decoder(decoder);
    if(!found) return 3;
    return (copied.protocol == InfraredProtocolNEC && copied.address == 0x10U &&
            copied.command == 0x5AU && !copied.repeat) ? 0 : 4;
}
'''
prompt='''Create an offline journal scanner that reuses one decoder across records. The first record is an intentionally truncated NEC-like prefix that ends before a complete frame; it must produce no message. At the record boundary call infrared_reset_decoder. Then feed a complete independent NEC fixture and require protocol NEC, address 0x10, command 0x5A, repeat=false. Copy the completed message before freeing the handler and return nonzero if the partial prefix is accepted or the clean record is affected by the previous state.'''
rationale='''This exercises explicit decoder reset as a record-isolation boundary. It checks that an incomplete prior timing prefix cannot contaminate the next independently supplied frame.'''
apps.append((id,entry,code,prompt,rationale,base+common_dec+necproto+[common+'nec/infrared_decoder_nec.c']))

rows=[]
for cid,entry,code,prompt,rationale,paths in apps:
 paths=list(dict.fromkeys(paths))
 for p in paths:
  assert p in manifest and manifest[p]['license']=='GPL-3.0' and manifest[p]['git_commit']=='d3f89dfe2ef6b01839201598e9be1590cba80322',p
 seed={'candidate_id':cid,'bucket':'B','task_category':'native_app_synthesis','task_family':'scale_offline_infrared_encoder_decoder',
       'origin_type':'pinned_corpus','source_repo':'Momentum-Firmware','repo_key':'momentum','source_paths':paths,
       'git_commit':'d3f89dfe2ef6b01839201598e9be1590cba80322',
       'git_blob_shas':{p:manifest[p]['git_blob_sha'] for p in paths},'sha256_hashes':{p:manifest[p]['sha256'] for p in paths},
       'license':'GPL-3.0','pin_version':1,'developer_prompt':prompt,'architectural_explanation':rationale,
       'exact_answer_files':{'application.fam':fam(cid,entry),'main.c':code},'initial_broken_files':{}}
 rows.append({'id':cid,'split':'test','scenario':prompt.split('.')[0],
              'generator':{'model':'gpt-6-luna','effort':'medium','method':'native_agent_authored','session_id':'01a1894c-d5ec-71e3-b62a-5a5886052e9c'},'seed':seed})
path=out/'test_candidates.jsonl'
path.write_text(''.join(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n' for r in rows))
print('rows',len(rows),'sha256',hashlib.sha256(path.read_bytes()).hexdigest())
