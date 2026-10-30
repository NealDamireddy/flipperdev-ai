# Batch 022 revision 3 author report

This immutable revision carries forward all eight revision 2 rows. Only `b022_train_strint_03` changed. It now checks the two ASCII digit bytes explicitly before calling the pinned integer parser, validates each field boundary, and commits elapsed seconds only after every field passes. Its rejection checks cover plus/minus signs, whitespace in each component, one or three digits, trailing bytes, and out-of-range minutes/seconds while checking that the previous output remains unchanged.

The other seven rows, including the rejected MAC candidate, are byte-for-byte equivalent as parsed JSON records to revision 2. Candidate IDs and source/license metadata are unchanged.

The first host attempt used `COUNT_OF`, which the host support headers do not define, and failed compilation. The helper was corrected to use `sizeof(array) / sizeof(array[0])`; the fresh final host run then passed all eight rows. No SDK build was run.
