#include <furi.h>
#include <stdint.h>
#include <stdlib.h>

typedef struct {
    uint32_t generation;
    uint32_t active_profile;
} SettingsSnapshot;

int32_t b081_train_record_destroy_recreate_generation_app(void* context) {
    UNUSED(context);
    static const char record_name[] = "luna.b081.refresh.snapshot";
    if(furi_record_exists(record_name)) {
        return 0;
    }

    SettingsSnapshot* first_owned = malloc(sizeof(SettingsSnapshot));
    first_owned->generation = 1U;
    first_owned->active_profile = 4U;
    furi_record_create(record_name, first_owned);
    SettingsSnapshot* first_borrowed = furi_record_open(record_name);
    furi_check(first_borrowed == first_owned);
    furi_check(first_borrowed->generation == 1U);
    furi_check(first_borrowed->active_profile == 4U);
    furi_record_close(record_name);
    furi_check(furi_record_destroy(record_name));
    free(first_owned);

    SettingsSnapshot* second_owned = malloc(sizeof(SettingsSnapshot));
    second_owned->generation = 2U;
    second_owned->active_profile = 9U;
    furi_record_create(record_name, second_owned);
    SettingsSnapshot* second_borrowed = furi_record_open(record_name);
    furi_check(second_borrowed == second_owned);
    furi_check(second_borrowed->generation == 2U);
    furi_check(second_borrowed->active_profile == 9U);
    furi_record_close(record_name);
    furi_check(furi_record_destroy(record_name));
    furi_check(!furi_record_exists(record_name));
    free(second_owned);
    return 0;
}
