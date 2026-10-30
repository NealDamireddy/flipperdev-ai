#include <furi.h>
#include <lib/toolbox/value_index.h>


int32_t b007_val_value_index_02_main(void* context) {
    UNUSED(context);
    const uint32_t values[] = {UINT32_MAX, UINT32_MAX - 1U, UINT32_MAX - 1U};
    furi_check(value_index_uint32(UINT32_MAX - 1U, values, 3U) == 1U);
    return 0;
}
