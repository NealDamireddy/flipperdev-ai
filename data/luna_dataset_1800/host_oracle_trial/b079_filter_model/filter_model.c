#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
enum { QUERY_CAPACITY = 9U, MAX_MATCHES = 6U };
typedef struct {
    uint32_t id;
    const char* title;
} CatalogEntry;

static const CatalogEntry catalog[] = {
    {101U, "RFID inventory"},
    {102U, "NFC tag reader"},
    {103U, "Infrared remote"},
    {104U, "Sub-GHz remote"},
    {105U, "USB device logs"},
    {106U, "GPIO monitor"},
};

static char ascii_lower(char value) {
    if(value >= 'A' && value <= 'Z') {
        return (char)(value - 'A' + 'a');
    }
    return value;
}

static bool contains_ascii_casefold(const char* title, const char* query) {
    if(title == NULL || query == NULL || query[0] == '\0') {
        return false;
    }
    size_t title_length = strlen(title);
    size_t query_length = strlen(query);
    if(query_length > title_length) {
        return false;
    }
    for(size_t start = 0U; start <= title_length - query_length; start++) {
        size_t offset = 0U;
        while(offset < query_length &&
              ascii_lower(title[start + offset]) == ascii_lower(query[offset])) {
            offset++;
        }
        if(offset == query_length) {
            return true;
        }
    }
    return false;
}

static bool filter_catalog(
    const char* query,
    uint32_t* match_ids,
    size_t match_capacity,
    size_t* match_count) {
    if(query == NULL || match_ids == NULL || match_count == NULL) {
        return false;
    }
    size_t query_length = strlen(query);
    if(query_length == 0U || query_length > QUERY_CAPACITY - 1U) {
        return false;
    }

    uint32_t staged[MAX_MATCHES] = {0U};
    size_t staged_count = 0U;
    for(size_t i = 0U; i < sizeof(catalog) / sizeof(catalog[0]); i++) {
        if(contains_ascii_casefold(catalog[i].title, query)) {
            if(staged_count >= MAX_MATCHES) {
                return false;
            }
            staged[staged_count++] = catalog[i].id;
        }
    }
    if(staged_count > match_capacity) {
        return false;
    }
    for(size_t i = 0U; i < staged_count; i++) {
        match_ids[i] = staged[i];
    }
    *match_count = staged_count;
    return true;
}

static bool id_is_match(const uint32_t* match_ids, size_t match_count, uint32_t id) {
    for(size_t i = 0U; i < match_count; i++) {
        if(match_ids[i] == id) {
            return true;
        }
    }
    return false;
}

int main(void) {
    uint32_t ids[MAX_MATCHES] = {0U};
    size_t count = 0U;
    if(!filter_catalog("rF", ids, MAX_MATCHES, &count) || count != 1U || ids[0] != 101U) return 1;
    if(!filter_catalog("rEmOtE", ids, MAX_MATCHES, &count) || count != 2U || ids[0] != 103U || ids[1] != 104U) return 2;
    if(!filter_catalog("zz", ids, MAX_MATCHES, &count) || count != 0U) return 3;
    uint32_t preserved[1] = {77U};
    size_t prior_count = 42U;
    if(filter_catalog("remote", preserved, 1U, &prior_count)) return 4;
    if(preserved[0] != 77U || prior_count != 42U) return 5;
    if(filter_catalog("", ids, MAX_MATCHES, &count)) return 6;
    if(!id_is_match((uint32_t[]){103U, 104U}, 2U, 104U)) return 7;
    if(id_is_match((uint32_t[]){103U, 104U}, 2U, 102U)) return 8;
    return 0;
}
