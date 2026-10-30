#include <furi.h>
#include <lib/toolbox/strint.h>
#include <lib/toolbox/varint.h>

int32_t b005_train_strint_04_app(void* p) {
    UNUSED(p);
    const char record[] = "-17,300";
    int32_t values[2] = {0}; const char* cursor = record;
    for(size_t i = 0U; i < 2U; ++i) {
        char* end = NULL;
        furi_check(strint_to_int32(cursor, &end, &values[i], 10U) == StrintParseNoError);
        furi_check(end > cursor && (i == 1U ? *end == '\0' : *end == ','));
        cursor = (i == 1U) ? end : end + 1;
    }
    uint8_t stream[10] = {0U}; size_t written = 0U;
    for(size_t i = 0U; i < 2U; ++i) written += varint_int32_pack(values[i], stream + written);
    size_t read = 0U; int32_t decoded = 0;
    for(size_t i = 0U; i < 2U; ++i) {
        size_t used = varint_int32_unpack(&decoded, stream + read, written - read);
        furi_check(decoded == values[i] && used > 0U); read += used;
    }
    furi_check(written == 3U);
    furi_check(read == written);
    return 0;
}
