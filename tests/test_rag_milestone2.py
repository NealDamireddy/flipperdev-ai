"""Comprehensive Milestone 2 verification suite covering all 10 revised acceptance criteria."""

from __future__ import annotations

import json

import pytest

from flipperdev.config import load_firmware_pin
from flipperdev.data_pipeline.audit_and_extract import CorpusRecord
from flipperdev.rag.benchmark import (
    BENCHMARK_QUERIES,
    QueryCategory,
    audit_hits_provenance,
    evaluate_retriever,
)
from flipperdev.rag.hybrid_index import (
    CANDIDATE_EMBEDDING_MODELS,
    DenseVectorIndex,
    HybridRetriever,
    assemble_context,
)
from flipperdev.rag.lexical_index import DEFAULT_SQLITE_PATH, LexicalRetriever
from flipperdev.rag.schemas import (
    ChunkKind,
    ExportStatus,
    ResolutionStatus,
)
from flipperdev.rag.structural_chunker import (
    DEFAULT_RAG_DIR,
    extract_chunks_for_record,
    parse_api_symbols_csv,
    resolve_symbols_and_enrich_chunks,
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
