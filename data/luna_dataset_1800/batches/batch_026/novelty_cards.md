# Batch 026 novelty cards (checked against selected export: 373 accepted, plus pending batch024 candidates)

| Candidate | Closest related prior or pending example | New behavior |
|---|---|---|
| `str_01` UTF-8 profile-name validation | Pending `b024_train_string_01` truncates a label at a six-codepoint boundary | Validate the whole candidate before commit, reject ASCII controls and incomplete UTF-8, and preserve the previous stored name. It does not truncate or choose a display prefix. The accepted export currently has no UTF-8 decoder/length calls. |
| `str_02` Unicode temperature display formatter | `b006_train_str_03` builds an ASCII diagnostic report; pending batch024 handles label truncation | Encode U+00B0 as a rendered temperature unit and verify the byte/codepoint lengths. This creates a sensor display string rather than validating or shortening input text. |

The accepted train set has no close behavior match for these UTF-8 operations. The references above are the nearest text/display workflows, with their different algorithm and user-visible result called out.
