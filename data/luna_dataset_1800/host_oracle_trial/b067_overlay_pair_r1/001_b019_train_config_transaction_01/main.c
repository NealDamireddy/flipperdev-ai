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
