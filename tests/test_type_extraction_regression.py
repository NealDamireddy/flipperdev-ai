"""Regression coverage for GNU attributes on aggregate typedefs."""
from flipperdev.data_pipeline.audit_and_extract import CorpusRecord
from flipperdev.rag.schemas import ChunkKind
from flipperdev.rag.structural_chunker import extract_chunks_for_record, _mask_aggregate_attributes


def _record() -> CorpusRecord:
    return CorpusRecord(
        record_id="test:types.h", source_repo="test", repo_key="test",
        source_path="types.h", source_url="https://example.com/types.h",
        git_commit="a" * 40, git_blob_sha="b" * 40, firmware_flavor="test",
        source_type="api_header", language="c", bucket="B", app_dir=None,
        size_bytes=0, line_count=0, sha256="c" * 64, utf8_valid=True,
        license="test", license_basis="test", copyright_notice=None,
        validation_status="authoritative_pinned", pin_version=1,
        ingested_at="2026-10-28T00:00:00Z",
    )


def test_packed_typedefs_keep_complete_original_definitions_and_ranges():
    source = b'''#ifdef ENABLE_COLORS
/** color documentation */
typedef union __attribute__((packed)) {
    struct { uint8_t r; uint8_t g; uint8_t b; };
    uint32_t value : 24;
} RgbColor;
typedef union __attribute__((packed)) {
    struct { uint8_t h; uint8_t s; uint8_t v; };
    uint32_t value : 24;
} HsvColor;
typedef union __attribute__((packed)) {
    struct { ScreenColorMode mode; RgbColor rgb; };
    uint32_t value;
} ScreenFrameColor;
#endif
'''
    chunks, stats = extract_chunks_for_record(_record(), source)
    found = {c.primary_symbol: c for c in chunks if c.chunk_kind == ChunkKind.C_TYPE_DEF}
    for name in ("RgbColor", "HsvColor", "ScreenFrameColor"):
        chunk = found[name]
        assert name in chunk.defined_symbols
        assert chunk.content.endswith("} " + name + ";")
        assert "__attribute__((packed))" in chunk.content
        assert "struct {" in chunk.content
        assert chunk.conditional_guards == ["preproc_ifdef:ENABLE_COLORS"]
        assert chunk.content == b'\n'.join(source.splitlines()[chunk.start_line - 1:chunk.end_line]).decode()
    assert found["RgbColor"].start_line == 2
    assert stats["parse_error_nodes"] == 1  # original parse errors remain visible
    assert "packed" not in found


def test_multiline_nested_and_other_attributes_and_lexical_safety():
    source = b'''// union __attribute__((packed)) is only a comment
const char *s = "union __attribute__((packed))";
typedef union /* note */ __attribute__(
    (aligned(1 << (2 + 1)), packed)
) __attribute__((may_alias)) {
    struct __attribute__((packed)) { int member; } inner;
    int value;
} Nested;
typedef struct __attribute__((aligned(8))) Tagged { int x; } Tagged;
typedef union { int x; } Plain;
'''
    masked = _mask_aggregate_attributes(source)
    assert len(masked) == len(source)
    assert [i for i, c in enumerate(masked) if c == 10] == [i for i, c in enumerate(source) if c == 10]
    assert masked.splitlines()[:2] == source.splitlines()[:2]
    chunks, _ = extract_chunks_for_record(_record(), source)
    found = {c.primary_symbol: c for c in chunks if c.chunk_kind == ChunkKind.C_TYPE_DEF}
    assert {"Nested", "Tagged", "Plain"} <= found.keys()
    assert found["Nested"].content == b'\n'.join(source.splitlines()[2:8]).decode()
    assert "aligned(1 << (2 + 1))" in found["Nested"].content
    assert "__attribute__((packed))" in found["Nested"].content
    assert found["Tagged"].content == source.splitlines()[8].decode()


def test_unterminated_attribute_is_not_masked():
    source = b'typedef union __attribute__((packed) { int x; } Broken;\n'
    assert _mask_aggregate_attributes(source) == source


def test_unterminated_literals_comments_and_spliced_line_comment_are_not_masked():
    samples = (
        b'/* unterminated union __attribute__((packed))',
        b'"unterminated union __attribute__((packed))',
        b"'unterminated union __attribute__((packed))",
        b'// comment \\\nunion __attribute__((packed))\n',
    )
    for source in samples:
        assert _mask_aggregate_attributes(source) == source
