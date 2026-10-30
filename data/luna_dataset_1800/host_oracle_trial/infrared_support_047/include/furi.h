#pragma once
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#define furi_check(condition, ...) assert(condition)
#define furi_assert(condition, ...) assert(condition)
#define UNUSED(value) ((void)(value))
