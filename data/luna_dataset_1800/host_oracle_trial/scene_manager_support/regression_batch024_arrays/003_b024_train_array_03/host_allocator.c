#include <stdlib.h>
void* host_zero_malloc(size_t size) { return calloc(1U, size); }
