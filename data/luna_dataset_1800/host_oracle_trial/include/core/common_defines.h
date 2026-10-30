#pragma once
#define MIN(a, b) ((a) < (b) ? (a) : (b))
#define MAX(a, b) ((a) > (b) ? (a) : (b))
#ifndef static_assert
#define static_assert(condition, ...) _Static_assert(condition, "pinned source static assertion")
#endif
#define _ATTRIBUTE(attributes) __attribute__(attributes)
