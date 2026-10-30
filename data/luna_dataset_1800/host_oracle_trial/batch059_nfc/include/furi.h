#pragma once
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#define _ATTRIBUTE(value)
#include <furi/core/core_defines.h>
#include <furi/core/string.h>
typedef struct FuriPubSub FuriPubSub;
#define furi_check(condition) assert(condition)
#define furi_assert(condition) assert(condition)
#define furi_crash(message) do { (void)(message); assert(!"pinned code reached furi_crash"); } while(0)

