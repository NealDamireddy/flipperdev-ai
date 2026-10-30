#include <stddef.h>
#include <stdbool.h>
#include <stdint.h>
enum { COMMAND_COUNT=3U, RESULT_VALUE=1U, RESULT_COMPLETE=2U, RESULT_ERROR=3U };
typedef struct { uint32_t kind; uint32_t index; uint32_t value; int32_t error; } WorkerResult;
typedef struct { uint32_t committed[COMMAND_COUNT]; } AppOutput;

static bool apply_value_result(AppOutput* output, const WorkerResult* result) {
    if(output == NULL || result == NULL || result->kind != RESULT_VALUE || result->index >= COMMAND_COUNT) {
        return false;
    }
    output->committed[result->index] = result->value;
    return true;
}
int main(void) {
    AppOutput out={.committed={700U,800U,900U}};
    WorkerResult error={.kind=RESULT_ERROR,.index=1U,.value=0U,.error=-17};
    if(apply_value_result(&out,&error)) return 1;
    if(out.committed[0]!=700U||out.committed[1]!=800U||out.committed[2]!=900U) return 2;
    WorkerResult value={.kind=RESULT_VALUE,.index=1U,.value=16U,.error=0};
    if(!apply_value_result(&out,&value)||out.committed[1]!=16U) return 3;
    return 0;
}
