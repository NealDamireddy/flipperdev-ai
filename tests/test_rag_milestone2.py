"""Comprehensive Milestone 2 verification suite covering all 10 revised acceptance criteria."""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

import numpy as np
import pytest

from flipperdev.config import load_firmware_pin
from flipperdev.data_pipeline.audit_and_extract import CorpusRecord
from flipperdev.rag.benchmark import (
    BENCHMARK_QUERIES,
    QueryCategory,
    audit_hits_provenance,
    evaluate_retriever,
    is_hit_relevant,
    validate_benchmark_queries_against_db,
)
from flipperdev.rag.hybrid_index import (
    CANDIDATE_EMBEDDING_MODELS,
    DenseVectorIndex,
    HybridRetriever,
    assemble_context,
    estimate_tokens,
)
from flipperdev.rag.lexical_index import (
    DEFAULT_SQLITE_PATH,
    LexicalRetriever,
    RetrievedHit,
    is_sdk_compatible,
)
from flipperdev.rag.schemas import (
    ChunkKind,
    ExportStatus,
    ResolutionStatus,
)
from flipperdev.rag.structural_chunker import (
    CORPUS_DIR,
    DEFAULT_RAG_DIR,
    extract_chunks_for_record,
    parse_api_symbols_csv,
    resolve_symbols_and_enrich_chunks,
    validate_manifest_records_against_pin,
)


def test_stage1_structural_parsing_separates_from_stage2_resolution() -> None:
    """Criterion 1 & 3: Stage 1 extracts AST structure; Stage 2 links symbols or marks them UNRESOLVED."""
    hdr_rec = CorpusRecord(
        record_id="momentum@d3f89dfe:furi/core/sample.h",
        source_repo="Momentum-Firmware",
        repo_key="momentum",
        source_path="furi/core/sample.h",
        source_url="https://example.com/sample.h",
        git_commit="d3f89dfe2ef6b01839201598e9be1590cba80322",
        git_blob_sha="a" * 40,
        firmware_flavor="momentum",
        source_type="api_header",
        language="c",
        bucket="B",
        app_dir=None,
        size_bytes=200,
        line_count=12,
        sha256="b" * 64,
        utf8_valid=True,
        license="GPL-3.0",
        license_basis="repository_LICENSE",
        copyright_notice=None,
        validation_status="authoritative_pinned",
        pin_version=1,
        ingested_at="2026-10-28T00:00:00Z",
    )
    hdr_bytes = (
        b"/** Sample timer allocate */\n"
        b"FuriSample* furi_sample_alloc(uint32_t ticks);\n"
        b"void furi_sample_mystery_unimplemented(void);\n"
    )
    src_rec = hdr_rec.model_copy(
        update={
            "record_id": "momentum@d3f89dfe:furi/core/sample.c",
            "source_path": "furi/core/sample.c",
            "source_type": "api_implementation",
        }
    )
    src_bytes = (
        b'#include "sample.h"\n'
        b"FuriSample* furi_sample_alloc(uint32_t ticks) {\n"
        b"    return NULL;\n"
        b"}\n"
    )

    c1, _ = extract_chunks_for_record(hdr_rec, hdr_bytes)
    c2, _ = extract_chunks_for_record(src_rec, src_bytes)
    stage1 = c1 + c2

    # In Stage 1, resolution_status is still NOT_APPLICABLE because semantic resolution hasn't run yet.
    assert all(c.resolution_status is ResolutionStatus.NOT_APPLICABLE for c in stage1)

    csv_text = (
        "entry,status,name,type,params\n"
        "Version,+,87.1,,\n"
        "Header,+,furi/core/sample.h,,\n"
        "Function,+,furi_sample_alloc,FuriSample*,uint32_t\n"
        "Function,-,furi_sample_mystery_unimplemented,void,\n"
    )
    compat = parse_api_symbols_csv(csv_text)
    enriched, links, _ = resolve_symbols_and_enrich_chunks(stage1, compat)
    link_map = {l.symbol_name: l for l in links}

    # furi_sample_alloc has both header declaration and .c implementation -> RESOLVED_UNIQUE & EXPORTED
    alloc_link = link_map["furi_sample_alloc"]
    assert alloc_link.resolution_status is ResolutionStatus.RESOLVED_UNIQUE
    assert alloc_link.export_status is ExportStatus.EXPORTED
    assert "header_implementation_stem_match" in alloc_link.resolution_evidence
    assert "explicit_include_dependency_match" in alloc_link.resolution_evidence
    assert alloc_link.declaration_refs == ["furi/core/sample.h:L1-L2"]
    assert alloc_link.implementation_refs == ["furi/core/sample.c:L2-L4"]

    # furi_sample_mystery_unimplemented has a declaration but no implementation -> explicitly UNRESOLVED & PRIVATE
    mystery_link = link_map["furi_sample_mystery_unimplemented"]
    assert mystery_link.resolution_status is ResolutionStatus.UNRESOLVED
    assert mystery_link.export_status is ExportStatus.EXPLICITLY_PRIVATE
    assert mystery_link.implementation_refs == []


@pytest.mark.corpus
def test_chunker_summary_and_provenance_completeness() -> None:
    """Criterion 1, 2, 3, 4: All 2,619 eligible records processed; export status & resolution tracked."""
    summary_path = DEFAULT_RAG_DIR / "chunker_summary.json"
    assert summary_path.is_file(), "Run flipperdev-chunk first"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))

    assert summary["eligible_corpus_records"] == 2619
    assert summary["processed_corpus_records"] == 2619
    assert summary["unprocessed_corpus_records"] == 0
    assert summary["api_version"] == "87.1"
    assert summary["api_symbols_table_counts"]["exported"] == 3190
    assert summary["api_symbols_table_counts"]["private"] == 1149
    assert summary["symbol_resolution_counts"]["unresolved"] > 0
    assert summary["symbol_resolution_counts"]["resolved_unique"] > 10000
    assert summary["tree_sitter_error_files_count"] > 0


@pytest.mark.corpus
def test_benchmark_structure_and_splits() -> None:
    """Criterion 8: 50 dev queries + 10 held-out queries across all 4 categories."""
    dev_q = [q for q in BENCHMARK_QUERIES if q.split == "dev"]
    ho_q = [q for q in BENCHMARK_QUERIES if q.split == "held_out"]
    assert len(dev_q) == 50
    assert len(ho_q) == 10
    for cat in QueryCategory:
        assert sum(1 for q in dev_q if q.category is cat) >= 10
        assert sum(1 for q in ho_q if q.category is cat) >= 2


@pytest.mark.corpus
def test_lexical_baseline_and_firmware_integrity() -> None:
    """Criterion 5, 9, 10: Exact symbol + BM25 baseline operational, provenance verified, warm P95 < 50ms."""
    ret = LexicalRetriever(DEFAULT_SQLITE_PATH)
    try:
        ev = evaluate_retriever(lambda q, k: ret.search(q, top_k=k, mode="lexical_plus_exact"), split="dev")
        assert ev["firmware_integrity"]["passed_all_guarantees"] is True
        assert ev["firmware_integrity"]["provenance_complete_rate"] == 1.0
        assert ev["firmware_integrity"]["version_attribution_rate"] == 1.0
        assert ev["firmware_integrity"]["unapproved_revisions_count"] == 0
        assert ev["firmware_integrity"]["cross_firmware_code_substitutions"] == 0
        assert ev["by_category"]["exact_symbol"]["recall_at_1"] == 1.0
        assert ev["by_category"]["header_impl_discovery"]["both_decl_and_impl_rate_at_5"] == 1.0
        assert ev["latency_ms"]["warm_p95_ms"] < 50.0
    finally:
        ret.close()


@pytest.mark.corpus
def test_dense_and_hybrid_demonstrate_value_over_lexical_baseline() -> None:
    """Criterion 6, 7, 10: Dense and Hybrid RRF outperform lexical baseline on NL & Multi-Concept queries."""
    bench_file = DEFAULT_RAG_DIR / "milestone2_benchmark_results.json"
    if not bench_file.is_file():
        pytest.skip("milestone2_benchmark_results.json not generated yet")
    res = json.loads(bench_file.read_text(encoding="utf-8"))

    lex_r5 = res["lexical_baselines_dev"]["lexical_plus_exact"]["overall"]["recall_at_5"]
    selected = res["selected_model"]
    assert selected in CANDIDATE_EMBEDDING_MODELS

    hyb_dev = res["hybrid_candidates_dev"][selected]
    hyb_r5 = hyb_dev["hybrid_overall"]["recall_at_5"]
    assert hyb_r5 > lex_r5, f"Hybrid R@5 ({hyb_r5}) must exceed lexical baseline ({lex_r5})"
    assert hyb_dev["hybrid_firmware_integrity"]["passed_all_guarantees"] is True

    # Verify deterministic ranking & token-budgeted context assembly
    lex = LexicalRetriever(DEFAULT_SQLITE_PATH)
    try:
        dense = DenseVectorIndex(model_name=selected, db_path=DEFAULT_SQLITE_PATH, rag_dir=DEFAULT_RAG_DIR)
        dense.build_or_load()
        hybrid = HybridRetriever(lex, dense)

        q = "play a sound frequency tone on the internal piezo buzzer speaker"
        hits1 = hybrid.search_hybrid(q, top_k=5)
        hits2 = hybrid.search_hybrid(q, top_k=5)
        assert [h.chunk_id for h in hits1] == [h.chunk_id for h in hits2]

        pkg = assemble_context(hits1, query=q, max_tokens=1200)
        assert pkg.total_tokens_used <= 1200
        assert len(pkg.items) >= 1
        assert "[PROVENANCE]" in pkg.render_prompt_context()
    finally:
        lex.close()


@pytest.mark.corpus
def test_finding1_require_exported_excludes_private_apis_and_unexported_filenames() -> None:
    """Finding 1: Export-only retrieval must never return explicitly private symbols or unexported headers."""
    assert is_sdk_compatible("private", "c_function_decl", True) is False
    assert is_sdk_compatible("unlisted", "c_function_decl", True) is False
    assert is_sdk_compatible("unlisted", "c_type_def", True) is True

    ret = LexicalRetriever(DEFAULT_SQLITE_PATH)
    try:
        for mode in ("exact", "bm25", "lexical_plus_exact"):
            for priv_q in ("storage_dir_rewind", "vsnprintf"):
                hits_priv = ret.search(priv_q, top_k=10, mode=mode, require_exported=True)
                assert all(h.primary_symbol != priv_q for h in hits_priv)
                assert all(priv_q not in h.defined_symbols for h in hits_priv)
                assert all(is_sdk_compatible(h.export_status, h.chunk_kind, h.header_exported_in_sdk) for h in hits_priv)

            hits_file = ret.search("subghz_i.h", top_k=10, mode=mode, require_exported=True)
            assert all(h.source_path != "applications/main/subghz/subghz_i.h" for h in hits_file)
            assert all(is_sdk_compatible(h.export_status, h.chunk_kind, h.header_exported_in_sdk) for h in hits_file)

        dense = DenseVectorIndex(db_path=DEFAULT_SQLITE_PATH, rag_dir=DEFAULT_RAG_DIR)
        dense.build_or_load(strict_cache=True)
        hyb = HybridRetriever(ret, dense)
        for fn in (hyb.search_dense, hyb.search_hybrid):
            for q in ("storage_dir_rewind", "subghz_i.h"):
                hits = fn(q, top_k=10, require_exported=True)
                assert all(h.primary_symbol != "storage_dir_rewind" for h in hits)
                assert all(is_sdk_compatible(h.export_status, h.chunk_kind, h.header_exported_in_sdk) for h in hits)
    finally:
        ret.close()


@pytest.mark.corpus
def test_finding2_rejects_unapproved_manifest_revisions_and_stale_sqlite(tmp_path: Path) -> None:
    """Finding 2: Chunker and lexical index reject unapproved revisions, pin versions, and blob SHAs."""
    manifest_lines = (CORPUS_DIR / "manifest.jsonl").read_text(encoding="utf-8").splitlines()[:2]
    recs = [CorpusRecord.model_validate_json(line) for line in manifest_lines]

    with pytest.raises(ValueError, match="pin_version"):
        validate_manifest_records_against_pin(
            [r.model_copy(update={"git_commit": "0" * 40, "pin_version": 999}) for r in recs]
        )

    with pytest.raises(ValueError, match="unapproved momentum commit"):
        validate_manifest_records_against_pin([r.model_copy(update={"git_commit": "0" * 40}) for r in recs])

    with pytest.raises(ValueError, match="blob SHA mismatch"):
        validate_manifest_records_against_pin([recs[0].model_copy(update={"git_blob_sha": "f" * 40})])

    bad_db = tmp_path / "stale.sqlite"
    con = sqlite3.connect(str(bad_db))
    con.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    con.executemany(
        "INSERT INTO meta VALUES (?,?)",
        [
            ("pin_version", "1"),
            ("momentum_commit", "0" * 40),
            ("ofw_commit", load_firmware_pin().ofw.git_commit),
            ("sdk_api_version", "87.1"),
            ("chunks_digest", "deadbeef"),
        ],
    )
    con.commit()
    con.close()
    with pytest.raises(ValueError, match="momentum_commit"):
        LexicalRetriever(bad_db)


@pytest.mark.corpus
def test_finding3_dense_cache_rejects_missing_db_and_stale_fingerprint(tmp_path: Path) -> None:
    """Finding 3: Dense vector cache verifies backing SQLite database and corpus/pin/model fingerprint."""
    fake_npz = tmp_path / "dense_BAAI__bge_small_en_v1.5.npz"
    np.savez_compressed(
        fake_npz,
        chunk_ids=np.asarray(["obsolete_chunk_id"]),
        embeddings=np.ones((1, 384), dtype=np.float32),
    )
    idx_missing_db = DenseVectorIndex(db_path=tmp_path / "nonexistent.sqlite", rag_dir=tmp_path)
    with pytest.raises(FileNotFoundError):
        idx_missing_db.build_or_load()

    idx_stale = DenseVectorIndex(db_path=DEFAULT_SQLITE_PATH, rag_dir=tmp_path)
    with pytest.raises(ValueError, match="stale or mismatched"):
        idx_stale.build_or_load(strict_cache=True)


def test_finding4_header_export_requires_verified_sdk_path_not_basename() -> None:
    """Finding 4: Header export status requires exact path or verified SDK include root, never basename."""
    csv_text = (
        "entry,status,name,type,params\n"
        "Version,+,87.1,,\n"
        "Header,+,subghz/blocks/math.h,,\n"
        "Header,+,nfc/protocols/emv/emv.h,,\n"
        "Header,-,furi/core/private_hdr.h,,\n"
    )
    compat = parse_api_symbols_csv(csv_text)
    assert compat.is_header_exported("lib/subghz/blocks/math.h") is True
    assert compat.is_header_exported("lib/nfc/protocols/emv/emv.h") is True
    assert compat.is_header_exported("applications/debug/subghz_test/protocol/math.h") is False
    assert compat.is_header_exported("applications/main/nfc/helpers/protocol_support/emv/emv.h") is False
    assert compat.is_header_exported("furi/core/private_hdr.h") is False


@pytest.mark.corpus
def test_finding5_benchmark_relevance_rejects_wrong_symbol_from_same_file() -> None:
    """Finding 5: Exact-symbol and discovery queries must match the requested symbol, not just the file."""
    ret = LexicalRetriever(DEFAULT_SQLITE_PATH)
    try:
        ex01 = next(q for q in BENCHMARK_QUERIES if q.query_id == "EX_01")
        wrong_hits = [h for h in ret.search("furi_timer_free", top_k=5, mode="exact") if h.primary_symbol == "furi_timer_free"]
        assert wrong_hits
        assert all(not is_hit_relevant(h, ex01) for h in wrong_hits)

        right_hits = [h for h in ret.search("furi_timer_alloc", top_k=5, mode="exact") if h.primary_symbol == "furi_timer_alloc"]
        assert right_hits and is_hit_relevant(right_hits[0], ex01)
    finally:
        ret.close()


@pytest.mark.corpus
def test_finding6_all_benchmark_ground_truth_paths_and_symbols_exist_in_corpus() -> None:
    """Finding 6: All 60 benchmark queries have ground-truth paths and symbols verified in the corpus."""
    validate_benchmark_queries_against_db(DEFAULT_SQLITE_PATH, BENCHMARK_QUERIES)
    bad_query = BENCHMARK_QUERIES[0].model_copy(update={"relevant_paths": ["nonexistent/path.h"]})
    with pytest.raises(AssertionError, match="missing_paths"):
        validate_benchmark_queries_against_db(DEFAULT_SQLITE_PATH, [bad_query])


def test_finding7_extern_variables_and_variable_symbol_kinds() -> None:
    """Finding 7: Extern declarations without definitions stay UNRESOLVED; variables keep symbol_kind='variable'."""
    hdr_rec = CorpusRecord(
        record_id="momentum@d3f89dfe:targets/f7/furi_hal/sample_res.h",
        source_repo="Momentum-Firmware",
        repo_key="momentum",
        source_path="targets/f7/furi_hal/sample_res.h",
        source_url="https://example.com/sample_res.h",
        git_commit="d3f89dfe2ef6b01839201598e9be1590cba80322",
        git_blob_sha="a" * 40,
        firmware_flavor="momentum",
        source_type="api_header",
        language="c",
        bucket="B",
        app_dir=None,
        size_bytes=200,
        line_count=10,
        sha256="b" * 64,
        utf8_valid=True,
        license="GPL-3.0",
        license_basis="repository_LICENSE",
        copyright_notice=None,
        validation_status="authoritative_pinned",
        pin_version=1,
        ingested_at="2026-10-28T00:00:00Z",
    )
    src_rec = hdr_rec.model_copy(
        update={
            "record_id": "momentum@d3f89dfe:targets/f7/furi_hal/sample_res.c",
            "source_path": "targets/f7/furi_hal/sample_res.c",
            "source_type": "api_implementation",
        }
    )
    hdr_bytes = (
        b"extern int only_declared;\n"
        b"extern const GpioPin gpio_ext_pa7;\n"
        b"static const int header_static_var = 42;\n"
    )
    src_bytes = b'#include "sample_res.h"\nconst GpioPin gpio_ext_pa7 = {0};\n'
    c1, _ = extract_chunks_for_record(hdr_rec, hdr_bytes)
    c2, _ = extract_chunks_for_record(src_rec, src_bytes)
    compat = parse_api_symbols_csv(
        "entry,status,name,type,params\n"
        "Version,+,87.1,,\n"
        "Header,+,furi_hal/sample_res.h,,\n"
        "Variable,+,gpio_ext_pa7,const GpioPin,\n"
    )
    enriched, links, _ = resolve_symbols_and_enrich_chunks(c1 + c2, compat)
    link_map = {l.symbol_name: l for l in links}
    chunk_by_sym = {c.primary_symbol: c for c in enriched if c.source_path.endswith(".h")}

    assert chunk_by_sym["only_declared"].is_extern is True
    assert chunk_by_sym["only_declared"].symbol_kind == "variable"
    assert link_map["only_declared"].resolution_status is ResolutionStatus.UNRESOLVED

    assert link_map["gpio_ext_pa7"].symbol_kind == "variable"
    assert link_map["gpio_ext_pa7"].export_status is ExportStatus.EXPORTED
    assert link_map["gpio_ext_pa7"].resolution_status is ResolutionStatus.RESOLVED_UNIQUE
    assert chunk_by_sym["gpio_ext_pa7"].symbol_kind == "variable"

    assert link_map["header_static_var"].resolution_status is ResolutionStatus.HEADER_ONLY_INLINE


def test_finding8_markdown_non_overlapping_line_ranges_and_context_assembly() -> None:
    """Finding 8: Adjacent Markdown sections have strictly non-overlapping line ranges and both assemble."""
    md_rec = CorpusRecord(
        record_id="momentum@d3f89dfe:applications/ReadMe.md",
        source_repo="Momentum-Firmware",
        repo_key="momentum",
        source_path="applications/ReadMe.md",
        source_url="https://example.com/ReadMe.md",
        git_commit="d3f89dfe2ef6b01839201598e9be1590cba80322",
        git_blob_sha="a" * 40,
        firmware_flavor="momentum",
        source_type="documentation",
        language="markdown",
        bucket="C",
        app_dir=None,
        size_bytes=500,
        line_count=90,
        sha256="b" * 64,
        utf8_valid=True,
        license="GPL-3.0",
        license_basis="repository_LICENSE",
        copyright_notice=None,
        validation_status="authoritative_pinned",
        pin_version=1,
        ingested_at="2026-10-28T00:00:00Z",
    )
    md_lines = [
        "# Structure",
        "",
        "## debug",
        *(f"Debug line {i}" for i in range(1, 45)),
        "",
        "## main",
        *(f"Main line {i}" for i in range(1, 45)),
    ]
    md_bytes = ("\n".join(md_lines) + "\n").encode("utf-8")
    chunks, _ = extract_chunks_for_record(md_rec, md_bytes)
    assert len(chunks) == 3
    for a, b in zip(chunks, chunks[1:]):
        assert a.end_line < b.start_line

    hits = [
        RetrievedHit(
            chunk_id=c.chunk_id,
            score=10.0 - idx,
            rank=idx + 1,
            retrieval_channel="test",
            source_path=c.source_path,
            repo_key=c.repo_key,
            git_commit=c.git_commit,
            firmware_flavor=c.firmware_flavor,
            is_ofw_backfill=c.is_ofw_backfill,
            bucket=c.bucket,
            source_type=c.source_type,
            chunk_kind=c.chunk_kind.value,
            start_line=c.start_line,
            end_line=c.end_line,
            primary_symbol=c.primary_symbol,
            defined_symbols=c.defined_symbols,
            signature=c.signature,
            doxygen_comment=c.doxygen_comment,
            export_status=c.export_status.value,
            header_exported_in_sdk=c.header_exported_in_sdk,
            resolution_status=c.resolution_status.value,
            declaration_refs=c.declaration_refs,
            implementation_refs=c.implementation_refs,
            usage_example_refs=c.usage_example_refs,
            content=c.content,
        )
        for idx, c in enumerate(chunks[:2])
    ]
    pkg = assemble_context(hits, query="structure debug", max_tokens=20000, deduplicate_overlapping_lines=True)
    assert len(pkg.items) == 2


def test_finding9_macro_coalescing_respects_preprocessor_branches() -> None:
    """Finding 9: Macros in mutually exclusive #ifdef/#elif/#else branches are never coalesced."""
    hdr_rec = CorpusRecord(
        record_id="momentum@d3f89dfe:furi/core/guards.h",
        source_repo="Momentum-Firmware",
        repo_key="momentum",
        source_path="furi/core/guards.h",
        source_url="https://example.com/guards.h",
        git_commit="d3f89dfe2ef6b01839201598e9be1590cba80322",
        git_blob_sha="a" * 40,
        firmware_flavor="momentum",
        source_type="api_header",
        language="c",
        bucket="B",
        app_dir=None,
        size_bytes=200,
        line_count=10,
        sha256="b" * 64,
        utf8_valid=True,
        license="GPL-3.0",
        license_basis="repository_LICENSE",
        copyright_notice=None,
        validation_status="authoritative_pinned",
        pin_version=1,
        ingested_at="2026-10-28T00:00:00Z",
    )
    code = (
        b"#ifdef FOO\n"
        b"#define X 1\n"
        b"#define X2 2\n"
        b"#elif defined(BAR)\n"
        b"#define Z 3\n"
        b"#else\n"
        b"#define Y 2\n"
        b"#endif\n"
    )
    chunks, _ = extract_chunks_for_record(hdr_rec, code)
    macro_chunks = [c for c in chunks if c.chunk_kind is ChunkKind.C_MACRO_GROUP]
    assert [c.defined_symbols for c in macro_chunks] == [["X", "X2"], ["Z"], ["Y"]]
    assert len({tuple(c.conditional_guards) for c in macro_chunks}) == 3
    for mc in macro_chunks:
        assert "#else" not in mc.content
        assert "#elif" not in mc.content
        assert "#endif" not in mc.content


def test_finding10_context_assembly_strict_token_budgets_and_separators() -> None:
    """Finding 10: Context assembly respects small and large token budgets including separators and markers."""
    dummy_hits = [
        RetrievedHit(
            chunk_id=f"c_{i}",
            score=10.0 - i,
            rank=i + 1,
            retrieval_channel="test",
            source_path=f"furi/core/test_{i}.h",
            repo_key="momentum",
            git_commit="d3f89dfe2ef6b01839201598e9be1590cba80322",
            firmware_flavor="momentum",
            is_ofw_backfill=False,
            bucket="B",
            source_type="api_header",
            chunk_kind="c_function_decl",
            start_line=1,
            end_line=4,
            primary_symbol=f"furi_test_{i}",
            defined_symbols=[f"furi_test_{i}"],
            signature=f"void furi_test_{i}(uint32_t value);",
            doxygen_comment="Test doc",
            export_status="exported",
            header_exported_in_sdk=True,
            resolution_status="resolved_unique",
            declaration_refs=[f"furi/core/test_{i}.h:L1-L4"],
            implementation_refs=[f"furi/core/test_{i}.c:L10-L20"],
            usage_example_refs=[],
            content=f"void furi_test_{i}(uint32_t value);\n" * 4,
        )
        for i in range(3)
    ]

    for b in (-5, 0):
        pkg = assemble_context(dummy_hits, query="test", max_tokens=b)
        assert pkg.total_tokens_used == 0
        assert pkg.items == []
        assert pkg.render_prompt_context() == ""

    for b in (1, 2, 7, 8, 9, 10, 25, 100, 300):
        pkg = assemble_context(dummy_hits, query="test", max_tokens=b)
        rendered = pkg.render_prompt_context()
        assert pkg.total_tokens_used <= b
        assert estimate_tokens(rendered) == pkg.total_tokens_used
        assert estimate_tokens(rendered) <= b


@pytest.mark.corpus
def test_finding11_cold_start_callback_is_timed_in_first_query_latency() -> None:
    """Finding 11: Cold-start measurement includes fresh initializer time before first query."""
    state = {"initialized": False}

    def _cold_init() -> None:
        time.sleep(0.015)
        state["initialized"] = True

    ret = LexicalRetriever(DEFAULT_SQLITE_PATH)
    try:
        ev = evaluate_retriever(
            lambda q, k: ret.search(q, top_k=k, mode="exact"),
            queries=list(BENCHMARK_QUERIES[:2]),
            split="all",
            cold_start_fn=_cold_init,
        )
        assert state["initialized"] is True
        assert ev["latency_ms"]["cold_start_first_query_ms"] >= 15.0
        assert ev["latency_ms"]["cold_start_first_query_ms"] > ev["latency_ms"]["warm_mean_ms"]
    finally:
        ret.close()

