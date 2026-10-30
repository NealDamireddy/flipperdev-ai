#include <furi.h>
#include <stdint.h>
#include <stdlib.h>

typedef struct {
    uint32_t sample_count;
    uint32_t total;
} CounterSnapshot;

int32_t b081_train_record_balanced_nested_leases_app(void* context) {
    UNUSED(context);
    static const char record_name[] = "luna.b081.lease.snapshot";
    if(furi_record_exists(record_name)) {
        return 0;
    }

    CounterSnapshot* owned = malloc(sizeof(CounterSnapshot));
    owned->sample_count = 5U;
    owned->total = 73U;
    furi_record_create(record_name, owned);

    CounterSnapshot* first = furi_record_open(record_name);
    CounterSnapshot* second = furi_record_open(record_name);
    furi_check(first == owned && second == owned);
    furi_check(first->sample_count == 5U && second->total == 73U);
    furi_check(!furi_record_destroy(record_name));
    furi_check(furi_record_exists(record_name));

    furi_record_close(record_name);
    furi_check(!furi_record_destroy(record_name));
    furi_record_close(record_name);
    furi_check(furi_record_destroy(record_name));
    furi_check(!furi_record_exists(record_name));
    free(owned);
    return 0;
}
