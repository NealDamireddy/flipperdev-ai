#include <furi.h>
#include <core/string.h>
#include <lib/toolbox/property.h>
#include <stdio.h>
#include <string.h>

typedef struct {
    char keys[3][64];
    char values[3][64];
    bool last[3];
    size_t calls;
} Capture;

typedef struct {
    char keys[3][64];
    char values[3][64];
    bool last[3];
    size_t count;
    size_t completed_batches;
} PropertyTable;

static void capture(const char* key, const char* value, bool last, void* context) {
    Capture* capture = context;
    furi_check(capture->calls < 3U);
    size_t index = capture->calls;
    furi_check(strlen(key) < sizeof(capture->keys[index]));
    furi_check(strlen(value) < sizeof(capture->values[index]));
    strcpy(capture->keys[index], key);
    strcpy(capture->values[index], value);
    capture->last[index] = last;
    capture->calls++;
}

static void property_table_upsert(const char* key, const char* value, bool last, void* context) {
    PropertyTable* table = context;
    size_t index = 0U;
    while(index < table->count && strcmp(table->keys[index], key) != 0) {
        index++;
    }
    if(index == table->count) {
        furi_check(table->count < 3U);
        furi_check(strlen(key) < sizeof(table->keys[index]));
        strcpy(table->keys[index], key);
        table->count++;
    }
    furi_check(strlen(value) < sizeof(table->values[index]));
    strcpy(table->values[index], value);
    table->last[index] = last;
    if(last) {
        table->completed_batches++;
    }
}

static bool property_key_has_component_prefix(const char* key, const char* prefix) {
    if(key == NULL || prefix == NULL || prefix[0] == '\0') {
        return false;
    }
    size_t key_size = strlen(key);
    size_t prefix_size = strlen(prefix);
    if(key_size < prefix_size || memcmp(key, prefix, prefix_size) != 0) {
        return false;
    }
    return key_size == prefix_size || key[prefix_size] == '/';
}

static bool property_table_emit_prefix(
    const PropertyTable* table,
    const char* prefix,
    PropertyValueCallback callback,
    void* context) {
    if(table == NULL || prefix == NULL || prefix[0] == '\0' || callback == NULL) {
        return false;
    }
    size_t match_count = 0U;
    for(size_t i = 0U; i < table->count; i++) {
        if(property_key_has_component_prefix(table->keys[i], prefix)) {
            match_count++;
        }
    }
    size_t emitted = 0U;
    for(size_t i = 0U; i < table->count; i++) {
        if(property_key_has_component_prefix(table->keys[i], prefix)) {
            emitted++;
            callback(table->keys[i], table->values[i], emitted == match_count, context);
        }
    }
    return true;
}

int32_t b032_train_property_copy_reusable_buffers_app(void* p) {
    UNUSED(p);
    Capture original = {0};
    FuriString* key = furi_string_alloc();
    FuriString* value = furi_string_alloc();
    PropertyValueContext context = {
        .key = key,
        .value = value,
        .out = capture,
        .sep = '/',
        .last = false,
        .context = &original,
    };
    property_value_out(&context, "%s:%04u", 3U, "network", "interface", "name", "ethernet-long", 7U);
    context.last = true;
    property_value_out(&context, "%s:%u", 2U, "n", "i", "up", 1U);
    furi_check(original.calls == 2U);
    furi_check(strcmp(original.keys[0], "network/interface/name") == 0);
    furi_check(strcmp(original.values[0], "ethernet-long:0007") == 0 && !original.last[0]);
    furi_check(strcmp(original.keys[1], "n/i") == 0);
    furi_check(strcmp(original.values[1], "up:1") == 0 && original.last[1]);

    PropertyTable table = {0};
    FuriString* table_key = furi_string_alloc();
    FuriString* table_value = furi_string_alloc();
    PropertyValueContext table_context = {
        .key = table_key,
        .value = table_value,
        .out = property_table_upsert,
        .sep = '/',
        .last = false,
        .context = &table,
    };
    property_value_out(&table_context, NULL, 2U, "node", "status", "booting");
    property_value_out(&table_context, NULL, 2U, "node", "rssi", "-54");
    table_context.last = true;
    property_value_out(&table_context, NULL, 2U, "node", "status", "ready");
    table_context.last = false;
    property_value_out(&table_context, NULL, 2U, "nodeish", "status", "online");
    furi_check(table.count == 3U && table.completed_batches == 1U);
    furi_check(strcmp(table.keys[0], "node/status") == 0);
    furi_check(strcmp(table.values[0], "ready") == 0 && table.last[0]);
    furi_check(strcmp(table.keys[1], "node/rssi") == 0);
    furi_check(strcmp(table.values[1], "-54") == 0 && !table.last[1]);

    Capture filtered = {0};
    furi_check(property_table_emit_prefix(&table, "node", capture, &filtered));
    furi_check(filtered.calls == 2U);
    furi_check(strcmp(filtered.keys[0], "node/status") == 0);
    furi_check(strcmp(filtered.values[0], "ready") == 0 && !filtered.last[0]);
    furi_check(strcmp(filtered.keys[1], "node/rssi") == 0);
    furi_check(strcmp(filtered.values[1], "-54") == 0 && filtered.last[1]);

    Capture decoy = {0};
    furi_check(property_table_emit_prefix(&table, "nodeish", capture, &decoy));
    furi_check(decoy.calls == 1U);
    furi_check(strcmp(decoy.keys[0], "nodeish/status") == 0);
    furi_check(decoy.last[0]);
    Capture absent = {0};
    furi_check(property_table_emit_prefix(&table, "missing", capture, &absent));
    furi_check(absent.calls == 0U);
    furi_check(!property_table_emit_prefix(&table, "", capture, &absent));
    furi_check(absent.calls == 0U);
    furi_check(strcmp(filtered.values[0], "ready") == 0 && strcmp(filtered.values[1], "-54") == 0);
    furi_check(table.count == 3U && table.completed_batches == 1U);
    furi_string_free(table_value);
    furi_string_free(table_key);
    furi_string_free(value);
    furi_string_free(key);
    return 0;
}
