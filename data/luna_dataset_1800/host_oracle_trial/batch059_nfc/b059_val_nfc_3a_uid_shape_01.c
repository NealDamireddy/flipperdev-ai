#include <furi.h>
#include <nfc/protocols/iso14443_3a/iso14443_3a.h>
#include <string.h>

int32_t b059_val_nfc_3a_uid_shape_01_app(void* context) {
    (void)context;
    static const uint8_t uid4[4] = {0x11U, 0x22U, 0x33U, 0x44U};
    static const uint8_t uid7[7] = {0x31U, 0x42U, 0x53U, 0x64U, 0x75U, 0x86U, 0x97U};
    static const uint8_t bad5[5] = {0xA1U, 0xB2U, 0xC3U, 0xD4U, 0xE5U};
    static const uint8_t uid10[10] = {0x10U, 0x20U, 0x30U, 0x40U, 0x50U, 0x60U, 0x70U, 0x80U, 0x90U, 0xA0U};
    Iso14443_3aData* data = iso14443_3a_alloc();
    furi_check(data);
    iso14443_3a_reset(data);
    furi_check(iso14443_3a_set_uid(data, uid4, sizeof(uid4)));
    size_t uid_size = 0U;
    const uint8_t* uid = iso14443_3a_get_uid(data, &uid_size);
    furi_check(uid_size == sizeof(uid4) && memcmp(uid, uid4, sizeof(uid4)) == 0);
    furi_check(iso14443_3a_set_uid(data, uid7, sizeof(uid7)));
    furi_check(!iso14443_3a_set_uid(data, bad5, sizeof(bad5)));
    uid = iso14443_3a_get_uid(data, &uid_size);
    furi_check(uid_size == sizeof(uid7) && memcmp(uid, uid7, sizeof(uid7)) == 0);
    furi_check(iso14443_3a_set_uid(data, uid10, sizeof(uid10)));
    uid = iso14443_3a_get_uid(data, &uid_size);
    furi_check(uid_size == sizeof(uid10) && memcmp(uid, uid10, sizeof(uid10)) == 0);
    iso14443_3a_free(data);
    return 0;
}
