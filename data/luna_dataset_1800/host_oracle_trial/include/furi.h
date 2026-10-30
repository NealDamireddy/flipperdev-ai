#pragma once
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <furi/core/string.h>
#define furi_check(condition) assert(condition)
#define furi_assert(condition) assert(condition)
#define furi_crash(message) do { (void)(message); assert(!"pinned code reached furi_crash"); } while(0)
#define UNUSED(value) ((void)(value))
