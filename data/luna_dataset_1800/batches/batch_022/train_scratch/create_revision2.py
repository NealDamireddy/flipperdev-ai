import json
from pathlib import Path
B=Path('data/luna_dataset_1800/batches/batch_022')
rows=[json.loads(l) for l in (B/'train_candidates.jsonl').read_text().splitlines()]
new_code=r'''#include <furi.h>
#include <lib/toolbox/strint.h>

static bool parse_ipv4(const char* text, uint32_t* out) {
    uint32_t octets[4];
    const char* cursor = text;
    for(size_t i = 0; i < 4U; i++) {
        const char* digits = cursor;
        while(*cursor >= '0' && *cursor <= '9') cursor++;
        if(cursor == digits) return false;
        if(i < 3U) {
            if(*cursor != '.') return false;
        } else if(*cursor != '\0') {
            return false;
        }
        char* end = NULL;
        uint32_t value = 0U;
        if(strint_to_uint32(digits, &end, &value, 10U) != StrintParseNoError || end != cursor || value > 255U) return false;
        octets[i] = value;
        if(i < 3U) cursor++;
    }
    *out = (octets[0] << 24) | (octets[1] << 16) | (octets[2] << 8) | octets[3];
    return true;
}

int32_t b022_train_strint_01_app(void* p) {
    UNUSED(p);
    uint32_t address = 0xDEADBEEFU;
    furi_check(parse_ipv4("192.168.1.7", &address));
    furi_check(address == 0xC0A80107U);
    const char* invalid[] = {
        "+192.168.1.7", " 192.168.1.7", "192. 168.1.7", "192.168.1",
        "192.168.1.7.8", "192.168.1.4294967296", "192.168.1.7x", "192.168.1.-7"
    };
    for(size_t i = 0; i < sizeof(invalid) / sizeof(invalid[0]); i++) {
        furi_check(!parse_ipv4(invalid[i], &address));
        furi_check(address == 0xC0A80107U);
    }
    return 0;
}
'''
for row in rows:
    if row['seed']['candidate_id']=='b022_train_strint_01':
        s=row['seed']
        s['developer_prompt']='Create a complete external app parsing a strict dotted-decimal IPv4 address into a network-order uint32. Accept only four nonempty ASCII decimal octets separated by exactly three dots: no sign, whitespace, extra/missing component, overflow, or trailing characters. Reject any octet above 255 and preserve the caller’s previous packed result on failure.'
        s['architectural_explanation']='The parser first scans each component with an ASCII digit-only grammar, then uses strint_to_uint32 to detect decimal overflow and validates the exact dot or end delimiter. It stages all four octets locally and commits the network-order value only after every component passes; the valid vector is 192.168.1.7 -> 0xC0A80107 and all invalid grammar/range fixtures preserve the previous output.'
        s['exact_answer_files']['main.c']=new_code
        break
else: raise RuntimeError('candidate not found')
out=B/'train_candidates_revision2.jsonl'
out.write_text(''.join(json.dumps(r,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n' for r in rows))
print(out)
