#include <furi.h>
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


typedef struct { uint32_t address; uint32_t network; uint32_t broadcast; uint32_t mask; uint32_t prefix; } CidrPlan;
static bool parse_cidr(const char* text,CidrPlan* out) {
    if(!text || !out) { return false; }
    const char* slash=strchr(text,'/');
    if(!slash || slash==text || strchr(slash+1,'/')) { return false; }
    size_t address_len=(size_t)(slash-text);
    if(address_len>=16U) { return false; }
    char address_text[16];
    memcpy(address_text,text,address_len);
    address_text[address_len]='\0';
    uint32_t address=0U;
    if(!parse_ipv4(address_text,&address)) { return false; }
    const char* prefix_text=slash+1;
    if(*prefix_text<'0' || *prefix_text>'9') { return false; }
    for(const char* c=prefix_text;*c!='\0';c++) {
        if(*c<'0' || *c>'9') { return false; }
    }
    char* end=NULL;
    uint32_t prefix=0U;
    if(strint_to_uint32(prefix_text,&end,&prefix,10U)!=StrintParseNoError || !end || *end!='\0' || prefix>32U) { return false; }
    uint32_t mask=(prefix==0U)?0U:(0xFFFFFFFFU << (32U-prefix));
    CidrPlan staged={0};
    staged.address=address;
    staged.prefix=prefix;
    staged.mask=mask;
    staged.network=address & mask;
    staged.broadcast=staged.network | ~mask;
    *out=staged;
    return true;
}
static bool cidr_contains(const CidrPlan* plan,uint32_t address) {
    return plan && ((address & plan->mask)==plan->network);
}
static void expect_bad_cidr(const char* text,CidrPlan* output) {
    CidrPlan before=*output;
    furi_check(!parse_cidr(text,output));
    furi_check(memcmp(&before,output,sizeof(before))==0);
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
    CidrPlan plan={0};
    furi_check(parse_cidr("192.168.1.7/24",&plan));
    furi_check(plan.address==0xC0A80107U && plan.prefix==24U);
    furi_check(plan.mask==0xFFFFFF00U && plan.network==0xC0A80100U && plan.broadcast==0xC0A801FFU);
    furi_check(cidr_contains(&plan,0xC0A80100U));
    furi_check(cidr_contains(&plan,0xC0A801FFU));
    furi_check(!cidr_contains(&plan,0xC0A80200U));
    furi_check(parse_cidr("10.0.0.4/31",&plan));
    furi_check(plan.network==0x0A000004U && plan.broadcast==0x0A000005U);
    furi_check(cidr_contains(&plan,0x0A000005U) && !cidr_contains(&plan,0x0A000006U));
    furi_check(parse_cidr("203.0.113.9/32",&plan));
    furi_check(plan.network==0xCB007109U && plan.broadcast==0xCB007109U);
    furi_check(cidr_contains(&plan,0xCB007109U) && !cidr_contains(&plan,0xCB007108U));
    furi_check(parse_cidr("198.51.100.23/0",&plan));
    furi_check(plan.network==0U && plan.broadcast==0xFFFFFFFFU && cidr_contains(&plan,0xFFFFFFFFU));
    expect_bad_cidr("192.168.1.7/33",&plan);
    expect_bad_cidr("192.168.1.7/",&plan);
    expect_bad_cidr("192.168.1.7/+24",&plan);
    expect_bad_cidr("192.168.1.7/ 24",&plan);
    expect_bad_cidr("192.168.1.7/24x",&plan);
    expect_bad_cidr("192.168.1.7/24/1",&plan);
    expect_bad_cidr("192.168.1.999/24",&plan);
    furi_check(plan.prefix==0U && plan.network==0U && plan.broadcast==0xFFFFFFFFU);
    return 0;
}
