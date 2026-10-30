#pragma once
#include <assert.h>
#define furi_check(condition) assert(condition)
#define furi_assert(condition) assert(condition)
#define furi_crash(message) do { (void)(message); assert(!"pinned code reached furi_crash"); } while(0)
