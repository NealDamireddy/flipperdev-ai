#include <furi.h>
#include <nfc/protocols/iso14443_3a/iso14443_3a.h>
#include <string.h>

int32_t b059_val_nfc_3a_cuid_sak_01_app(void* context) {
    (void)context;
    static const uint8_t uid[7] = {0x04U, 0x51U, 0x62U, 0x73U, 0x84U, 0x95U, 0xA6U};
    static const uint8_t atqa[2] = {0x44U, 0x00U};
    Iso14443_3aData* data = iso14443_3a_alloc();
    furi_check(data);
    iso14443_3a_reset(data);
    furi_check(iso14443_3a_set_uid(data, uid, sizeof(uid)));
    furi_check(iso14443_3a_get_cuid(data) == 0x738495A6U);
    iso14443_3a_set_atqa(data, atqa);
    uint8_t copied_atqa[2] = {0U, 0U};
    iso14443_3a_get_atqa(data, copied_atqa);
    furi_check(memcmp(copied_atqa, atqa, sizeof(atqa)) == 0);
    iso14443_3a_set_sak(data, 0x01U);
    furi_check(!iso14443_3a_supports_iso14443_4(data));
    iso14443_3a_set_sak(data, 0x21U);
    furi_check(iso14443_3a_supports_iso14443_4(data));
    furi_check(iso14443_3a_get_sak(data) == 0x21U);
    iso14443_3a_free(data);
    return 0;
}
