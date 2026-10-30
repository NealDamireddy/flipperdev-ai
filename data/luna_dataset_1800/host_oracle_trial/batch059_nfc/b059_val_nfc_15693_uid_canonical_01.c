#include <furi.h>
#include <nfc/protocols/iso15693_3/iso15693_3.h>
#include <string.h>

int32_t b059_val_nfc_15693_uid_canonical_01_app(void* context) {
    (void)context;
    static const uint8_t candidate[8] = {0x12U, 0x34U, 0x56U, 0x78U, 0x9AU, 0xBCU, 0xDEU, 0xF0U};
    static const uint8_t bad_uid[7] = {0x21U, 0x43U, 0x65U, 0x87U, 0xA9U, 0xCBU, 0xEDU};
    static const uint8_t expected[8] = {0xE0U, 0x34U, 0x56U, 0x78U, 0x9AU, 0xBCU, 0xDEU, 0xF0U};
    Iso15693_3Data* data = iso15693_3_alloc();
    furi_check(data);
    iso15693_3_reset(data);
    furi_check(iso15693_3_set_uid(data, candidate, sizeof(candidate)));
    furi_check(iso15693_3_get_manufacturer_id(data) == 0x34U);
    size_t uid_size = 0U;
    const uint8_t* uid = iso15693_3_get_uid(data, &uid_size);
    furi_check(uid_size == sizeof(expected));
    furi_check(memcmp(uid, expected, sizeof(expected)) == 0);
    furi_check(!iso15693_3_set_uid(data, bad_uid, sizeof(bad_uid)));
    uid = iso15693_3_get_uid(data, &uid_size);
    furi_check(uid_size == sizeof(expected) && memcmp(uid, expected, sizeof(expected)) == 0);
    iso15693_3_free(data);
    return 0;
}
