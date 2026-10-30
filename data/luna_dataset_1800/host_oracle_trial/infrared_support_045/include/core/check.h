#pragma once
#include <assert.h>
#define furi_check(condition, ...) assert(condition)
#define furi_assert(condition, ...) assert(condition)
#define furi_crash(...) do { assert(!"pinned codec reached furi_crash"); } while(0)
