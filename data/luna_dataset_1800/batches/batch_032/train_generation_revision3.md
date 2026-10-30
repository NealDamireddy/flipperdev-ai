# Batch 032 revision 3

This revision changes only `b032_train_property_variadic_types` from revision 2. It obtains the double argument from `strtod("21.5", NULL)` to avoid the pinned SDK's `-Werror=double-promotion` diagnostic for the unsuffixed literal. The format remains `%.1f`, and the expected callback value remains `002A:-3:21.5`; the candidate continues to exercise the unsigned, signed, and double variadic argument types.

A fresh actual pinned-source host run passed all eight rows.
