# Batch 032 novelty cards

Compared with the current selected TRAIN export `export_auto_f84480fa9a531747`, no rows bind PrettyFormat or Property. Existing `scale_hex_conversion` rows encode/decode byte pairs and do not render aligned hex-plus-ASCII records. Existing FuriString examples exercise string construction but not Property's synchronous borrowed callback contract.

| Candidate | Nearest existing behavior | New behavior under test |
|---|---|---|
| `b032_train_pretty_hex_layout` | generic `scale_hex_conversion` converters | two-column aligned dump with prefix, ASCII substitution for NUL/DEL, and line boundary. |
| `b032_train_pretty_partial_row_padding` | same converter family | short final row pads only hex columns and omits final newline. |
| `b032_train_pretty_append_empty` | FuriString append examples | formatter appends into an existing result; zero-length input appends no bytes. |
| `b032_train_pretty_truncation_cap` | no close match | validates exactly 256 vs 257 byte cap and absent overflow marker byte. |
| `b032_train_property_hierarchical_passthrough` | FuriString formatting examples | Property joins three key segments and handles both direct C-string and formatted percent values with last flags. |
| `b032_train_property_variadic_types` | integer formatting tasks | verifies exact promoted variadic argument types for hex, signed decimal, and double format directives. |
| `b032_train_property_copy_reusable_buffers` | callback configuration examples | copies callback-borrowed strings into persistent snapshots before the same PropertyValueContext reuses its buffers. |
| `b032_train_property_single_key_string` | hierarchical emission above | one-part key boundary and direct passthrough with non-default separator. |

The Property tasks differ in key cardinality, value mode, format types, callback retention, and last-flag semantics; the PrettyFormat tasks each test a different layout or size boundary.
