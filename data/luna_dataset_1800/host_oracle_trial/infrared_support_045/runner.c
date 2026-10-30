#include <assert.h>
#include <stdint.h>
#include <stdio.h>
int32_t b045_test_ir_replace_01_app(void*);
int32_t b045_test_ir_stream_01_app(void*);
int main(void) { assert(b045_test_ir_replace_01_app(0) == 0); puts("interrupted encoder replacement passed"); assert(b045_test_ir_stream_01_app(0) == 0); puts("continuous mixed-protocol decoder stream passed"); return 0; }
