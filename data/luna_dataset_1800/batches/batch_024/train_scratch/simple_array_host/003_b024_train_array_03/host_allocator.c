#include <stdlib.h>
void* __wrap_malloc(size_t size) { return calloc(1U, size); }
