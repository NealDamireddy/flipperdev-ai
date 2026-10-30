#include <furi.h>
#include <lib/toolbox/args.h>
#include <lib/toolbox/strint.h>
#include <inttypes.h>
#include <string.h>

/* Caller-readable result record filled by b019_train_config_transaction_01_run. */
typedef struct {
    bool valid_committed;
    StrintParseError valid_status;
    int32_t after_valid_values[3];
    char after_valid_text[32];
    bool overflow_batch_committed;
    StrintParseError overflow_batch_status;
    int32_t after_overflow_values[3];
    char after_overflow_text[32];
} ConfigBatchReport;

typedef struct {
    int32_t values[3];
    FuriString* published;
} Config;

static bool parse_uint32_exact(const FuriString* token, uint32_t* value, StrintParseError* error) {
    char* end = NULL;
    *error = strint_to_uint32(furi_string_get_cstr(token), &end, value, 10U);
    return (*error == StrintParseNoError) && end && (*end == '\0');
}

static bool parse_int32_exact(const FuriString* token, int32_t* value, StrintParseError* error) {
    char* end = NULL;
    *error = strint_to_int32(furi_string_get_cstr(token), &end, value, 10U);
    return (*error == StrintParseNoError) && end && (*end == '\0');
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

static bool capture_config(const Config* config, int32_t values[3], char text[32]) {
    size_t text_size = furi_string_size(config->published);
    if(text_size >= 32U) return false;
    memcpy(values, config->values, sizeof(config->values));
    memcpy(text, furi_string_get_cstr(config->published), text_size + 1U);
    return true;
}

/* Runs both batches and returns their actual snapshots and parse outcomes. */

typedef struct { char key[16]; char value[32]; } OverlayPair;
typedef struct { OverlayPair pairs[3]; size_t count; } StringOverlay;
static bool overlay_known_key(const char* key) {
    return strcmp(key,"mode")==0 || strcmp(key,"path")==0 || strcmp(key,"label")==0;
}
static bool parse_escaped_overlay(const char* text,StringOverlay* output) {
    if(!text || !output || *text=='\\0') { return false; }
    StringOverlay staged={0};
    size_t pos=0U;
    size_t text_len=strlen(text);
    while(pos<text_len) {
        char key[16]={0};
        char value[32]={0};
        size_t key_len=0U;
        size_t value_len=0U;
        bool in_value=false;
        while(pos<text_len && text[pos]!=';') {
            char ch=text[pos++];
            if(ch=='\\\\') {
                if(pos>=text_len) { return false; }
                ch=text[pos++];
                if(ch!=';' && ch!='=' && ch!='\\\\') { return false; }
            } else if(ch=='=') {
                if(in_value) { return false; }
                in_value=true;
                continue;
            }
            if(!in_value) {
                if(key_len>=sizeof(key)-1U) { return false; }
                key[key_len++]=ch;
            } else {
                if(value_len>=sizeof(value)-1U) { return false; }
                value[value_len++]=ch;
            }
        }
        if(key_len==0U || value_len==0U || !in_value || !overlay_known_key(key)) { return false; }
        size_t index=0U;
        while(index<staged.count && strcmp(staged.pairs[index].key,key)!=0) { index++; }
        if(index==staged.count) {
            if(staged.count>=3U) { return false; }
            staged.count++;
            strcpy(staged.pairs[index].key,key);
        }
        strcpy(staged.pairs[index].value,value);
        if(pos<text_len) {
            pos++;
            if(pos==text_len) { return false; }
        }
    }
    *output=staged;
    return true;
}
static const char* overlay_value(const StringOverlay* overlay,const char* key) {
    if(!overlay || !key) { return NULL; }
    for(size_t i=0U;i<overlay->count;i++) {
        if(strcmp(overlay->pairs[i].key,key)==0) { return overlay->pairs[i].value; }
    }
    return NULL;
}

bool b019_train_config_transaction_01_run(ConfigBatchReport* report) {
    if(!report) return false;
    memset(report, 0, sizeof(*report));
    Config config = {.values = {11, -2, 7}, .published = NULL};
    config.published = render_config(config.values);
    StrintParseError failure = StrintParseNoError;

    report->valid_committed = apply_batch(&config, "SET 1 25 SET 2 -3 SET 1 31", &failure);
    report->valid_status = failure;
    bool captured_valid = capture_config(&config, report->after_valid_values, report->after_valid_text);

    failure = StrintParseNoError;
    report->overflow_batch_committed = apply_batch(&config, "SET 0 9 SET 2 2147483648", &failure);
    report->overflow_batch_status = failure;
    bool captured_overflow = capture_config(&config, report->after_overflow_values, report->after_overflow_text);
    furi_string_free(config.published);
    return captured_valid && captured_overflow;
}


    StringOverlay overlay={0};
    overlay.count=1U;
    strcpy(overlay.pairs[0].key,"label");
    strcpy(overlay.pairs[0].value,"previous");
    furi_check(parse_escaped_overlay("mode=eco;path=/ext/a\\=b;mode=turbo",&overlay));
    furi_check(overlay.count==2U);
    furi_check(strcmp(overlay.pairs[0].key,"mode")==0 && strcmp(overlay.pairs[0].value,"turbo")==0);
    furi_check(strcmp(overlay.pairs[1].key,"path")==0 && strcmp(overlay.pairs[1].value,"/ext/a=b")==0);
    const char* bad_overlays[]={"mode=eco;unknown=x","mode=eco;path=bad\\q","mode=eco;path=tail\\","mode=eco;","mode=","mode=eco;path=x;label=y;extra=q"};
    for(size_t i=0U;i<sizeof(bad_overlays)/sizeof(bad_overlays[0]);i++) {
        StringOverlay before=overlay;
        furi_check(!parse_escaped_overlay(bad_overlays[i],&overlay));
        furi_check(overlay.count==before.count);
        for(size_t j=0U;j<before.count;j++) {
            furi_check(strcmp(overlay.pairs[j].key,before.pairs[j].key)==0);
            furi_check(strcmp(overlay.pairs[j].value,before.pairs[j].value)==0);
        }
    }
    furi_check(strcmp(overlay_value(&overlay,"mode"),"turbo")==0);

int32_t b019_train_config_transaction_01_main(void* context) {
    UNUSED(context);
    ConfigBatchReport report;
    furi_check(b019_train_config_transaction_01_run(&report));
    furi_check(report.valid_committed && report.valid_status == StrintParseNoError);
    furi_check(report.after_valid_values[0] == 11 && report.after_valid_values[1] == 31 && report.after_valid_values[2] == -3);
    furi_check(strcmp(report.after_valid_text, "0=11;1=31;2=-3") == 0);
    furi_check(!report.overflow_batch_committed && report.overflow_batch_status == StrintParseOverflowError);
    furi_check(report.after_overflow_values[0] == 11 && report.after_overflow_values[1] == 31 && report.after_overflow_values[2] == -3);
    furi_check(strcmp(report.after_overflow_text, "0=11;1=31;2=-3") == 0);
    return 0;
}
