#pragma once
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#define UNUSED(x) ((void)(x))
#define furi_check(condition) assert(condition)
#define furi_crash(...) abort()
#define FURI_BIT(value, bit) (((value) >> (bit)) & 1U)
