# Batch 028 revision 2 author report

Revision 2 preserves the candidate ID, TRAIN split, family, source bindings, and original prompt intent. `convert_sample` now promotes raw input and Q8 gain to `int64_t` before multiplication and rounding, then bounds-checks the adjusted result before narrowing. This prevents signed overflow for the declared full uint16 input/gain domain.

The app adds a maximum raw/gain/signed-offset assertion with the independently calculated result 16809471, tests the minimum int16 offset at raw zero (-32768), and verifies an unknown channel leaves that value unchanged. The exact app was compiled and run against pinned `simple_array.c` using the documented host allocator adapter that reproduces the firmware allocator's zero-fill contract; no SimpleArray semantics were mocked.
