#include <furi.h>
#include <flipper_format/flipper_format.h>
#include <stream/stream.h>
#include <stream/stream_file.h>
#include <stream/stream_string.h>

int32_t baseline_app(void* context) {
    FuriString* buffer = furi_string_alloc();
    Stream* stream = stream_string_alloc();
    FlipperFormat* format = flipper_format_alloc();
    flipper_format_set_stream(format, stream);

    FuriString* value1 = furi_string_alloc_set("value1");
    FuriString* value2 = furi_string_alloc_set("value2");

    flipper_format_write_string(format, "key1", value1);
    flipper_format_write_string(format, "key2", value2);

    bool key1_exists = flipper_format_has_key(format, "key1");
    bool key2_exists = flipper_format_has_key(format, "key2");
    uint32_t count1 = 0;
    flipper_format_get_value_count(format, "key1", &count1);

    furi_check(key1_exists);
    furi_check(key2_exists);
    furi_check(count1 == 1);

    furi_string_free(value1);
    furi_string_free(value2);
    flipper_format_free(format);
    stream_string_free(stream);
    furi_string_free(buffer);

    return 0;
}
