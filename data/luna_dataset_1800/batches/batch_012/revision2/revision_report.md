# Batch 012 immutable parent-answer refresh revision 2

Updated the correct answer C file for all 14 repair tasks to match the selected current B008 parent answers from revision4, including the Back callback setup ordering fix. For each repair row, the original compiler-broken files, prompt, transformation description, parent ID, provenance/source bindings, and `.fam` were preserved. Only the correct-answer C content changed. No rejected parent was selected; every parent ID maps to a B008 currently accepted row.

Detailed original/new answer hashes and broken-file hashes are in `answer_hash_diff.json`. Original candidate inputs and failure evidence remain untouched. No author SDK build was run; independent fresh review/gate requested.

Candidate SHA-256: `b3e097d80b057417db994e28cfdb1e27074954cc5e105ab86e543c2cde6590d7`.
