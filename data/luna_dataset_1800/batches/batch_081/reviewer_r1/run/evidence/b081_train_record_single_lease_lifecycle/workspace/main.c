#include <furi.h>
#include <stdint.h>
#include <stdlib.h>

typedef struct {
    uint32_t generation;
    uint32_t entry_limit;
} ConfigSnapshot;

int32_t b081_train_record_single_lease_lifecycle_app(void* context) {
    UNUSED(context);
    static const char record_name[] = "luna.b081.basic.snapshot";
    if(furi_record_exists(record_name)) {
        return 0;
    }

    ConfigSnapshot* owned = malloc(sizeof(ConfigSnapshot));
    owned->generation = 7U;
    owned->entry_limit = 24U;
    furi_record_create(record_name, owned);
    furi_check(furi_record_exists(record_name));

    ConfigSnapshot* borrowed = furi_record_open(record_name);
    furi_check(borrowed == owned);
    furi_check(borrowed->generation == 7U);
    furi_check(borrowed->entry_limit == 24U);
    furi_record_close(record_name);

    furi_check(furi_record_destroy(record_name));
    furi_check(!furi_record_exists(record_name));
    free(owned);
    return 0;
}
