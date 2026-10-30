#include <stdio.h>
#include <infrared.h>
int main(void) {
    InfraredEncoderHandler* e = infrared_alloc_encoder();
    InfraredMessage m = {InfraredProtocolRC5, 5U, 0x2AU, false};
    for(unsigned f = 0; f < 2U; ++f) {
        infrared_reset_encoder(e, &m);
        for(unsigned i = 0; i < 40U; ++i) {
            uint32_t d = 0; bool l = false;
            InfraredStatus s = infrared_encode(e, &d, &l);
            printf("frame=%u event=%u level=%u duration=%u status=%u\n", f, i, l, d, s);
            if(s == InfraredStatusDone) break;
        }
    }
    infrared_free_encoder(e);
    return 0;
}
