# Batch 035 immutable revision 2

`b035_train_stack_04` now implements the serial search behavior in its prompt. The lower ViewStack child maintains a bounded eight-digit query, appends digits, erases one digit on ASCII backspace/delete, clears on Y or Back, and renders matches from a fixed three-record local fixture. N retains the query. Back with an empty query falls through to the ViewHolder Back callback. The Y/N callbacks post flags; only the app thread removes the prompt after callback return. Cleanup detaches the stack before child release.

Rows 01–03 are exactly unchanged. Row 04 retains its existing `.fam`, source paths/hashes, split, family, and original generator metadata. No firmware source/SDK changes or author-side SDK build. Independent review/build requested.

Candidate SHA-256: `4350c682ad11de38e941e5f078dc0db74bdca1d5a09f3b4491ccee407568c830`. Main C hash before: `8cc6d5f94cb939c3ff4a36cd7814ebbdfd5206372dd9a29b703dd66a8841ccd9`; after: `2c1f0d4caf2537f0123214d8b37fd74b611c8f402384bd3781ab2b4ada561833`.
