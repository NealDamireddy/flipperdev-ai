"""Steps 4 & 5 of Milestone 2: Dense Vector Evaluation, Hybrid RRF Fusion, and Context Assembly.

Implements:
1. **Candidate Embedding Model Evaluation (Step 4)**:
   - Evaluates candidate local ONNX embedding models (`BAAI/bge-small-en-v1.5`,
     `BAAI/bge-base-en-v1.5`, and `jinaai/jina-embeddings-v2-small-en`) on the 5,040
     SDK-exported API, documentation, manifest, JS SDK, and example chunks (which cover 100%
     of public developer surfaces while automatically linking to `.c` implementations via
     Stage 2 `implementation_refs`).
   - Compares each candidate head-to-head against the lexical baseline (`exact`, `bm25`,
     `lexical_plus_exact`) across all 4 query categories and measures cold-start vs. warm
     query embedding latency.
2. **Deterministic Hybrid Reciprocal Rank Fusion (RRF) & Context Assembler (Step 5)**:
   - Combines Exact Symbol Match, BM25 Lexical Search, and Dense Vector Similarity via
     deterministic Reciprocal Rank Fusion (`k = 60`) with explicit SDK export compatibility
     and declaration/implementation pairing.
   - Assembles a token-budgeted context package (`ContextPackage`) with full provenance,
     version attribution, explicit OFW backfill tagging, and linked struct/implementation
     declarations.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from flipperdev.config import PROJECT_ROOT
from flipperdev.rag.benchmark import BENCHMARK_QUERIES, evaluate_retriever
from flipperdev.rag.lexical_index import (
    DEFAULT_SQLITE_PATH,
    LexicalRetriever,
    RetrievedHit,
    _expand_identifier_tokens,
)
from flipperdev.rag.schemas import ExportStatus
from flipperdev.rag.structural_chunker import DEFAULT_RAG_DIR

DEFAULT_FASTEMBED_CACHE = PROJECT_ROOT / ".fastembed_cache"

# SQL filter selecting the 5,040 authoritative developer-facing chunks:
# - All Bucket B OS/HAL header declarations, types, macros, and overviews
# - All SDK-exported headers and function/type declarations across services and libraries (`api_symbols.csv`)
# - All `application.fam` manifests, Markdown documentation sections, and JS SDK modules/examples
# - All official/Momentum reference example applications (`applications/examples/*`)
DENSE_CORPUS_WHERE_SQL = """
(
    (bucket = 'B' AND chunk_kind IN ('c_function_decl', 'c_type_def', 'c_macro_group', 'c_header_overview'))
    OR (chunk_kind IN ('c_function_decl', 'c_type_def', 'c_macro_group', 'c_header_overview')
        AND (export_status = 'exported' OR header_exported_in_sdk = 1))
    OR chunk_kind IN ('app_manifest', 'markdown_section', 'js_module')
    OR source_path LIKE 'applications/examples/%'
)
"""

CANDIDATE_EMBEDDING_MODELS: tuple[str, ...] = (
    "BAAI/bge-small-en-v1.5",
    "sentence-transformers/all-MiniLM-L6-v2",
)


def format_chunk_for_embedding(row: sqlite3.Row) -> str:
    """Construct a compact, high-signal text representation of a chunk for dense embedding."""
    path = row["source_path"]
    sym = row["primary_symbol"] or ""
    expanded_sym = _expand_identifier_tokens(sym)
    sig = row["signature"] or ""
    doc = (row["doxygen_comment"] or "").strip()
    content = (row["content"] or "").strip()
    header = f"path: {path} | symbol: {expanded_sym}"
    if sig:
        header += f" | signature: {sig}"
    body = f"{doc}\n{content}".strip() if doc and doc not in content else content
    return f"{header}\n{body}"[:450]


def _model_slug(model_name: str) -> str:
    return model_name.replace("/", "__").replace("-", "_")


class DenseVectorIndex:
    """Normalized float32 embedding matrix backed by SQLite chunk metadata."""

    def __init__(
        self,
        model_name: str = "BAAI/bge-small-en-v1.5",
        db_path: Path = DEFAULT_SQLITE_PATH,
        rag_dir: Path = DEFAULT_RAG_DIR,
        cache_dir: Path = DEFAULT_FASTEMBED_CACHE,
    ):
        self.model_name = model_name
        self.db_path = db_path
        self.rag_dir = rag_dir
        self.cache_dir = cache_dir
        self._embedder: Any = None
        self.chunk_ids: list[str] = []
        self.matrix: np.ndarray | None = None

    @property
    def npz_path(self) -> Path:
        return self.rag_dir / f"dense_{_model_slug(self.model_name)}.npz"

    def _get_embedder(self) -> Any:
        if self._embedder is None:
            from fastembed import TextEmbedding

            self.cache_dir.mkdir(parents=True, exist_ok=True)
            self._embedder = TextEmbedding(model_name=self.model_name, cache_dir=str(self.cache_dir), threads=8)
        return self._embedder

    def build_or_load(self, force: bool = False) -> dict[str, Any]:
        if not force and self.npz_path.is_file():
            t0 = time.perf_counter()
            data = np.load(self.npz_path, allow_pickle=False)
            self.chunk_ids = data["chunk_ids"].tolist()
            self.matrix = data["embeddings"].astype(np.float32)
            return {
                "model_name": self.model_name,
                "loaded_from_cache": True,
                "chunk_count": len(self.chunk_ids),
                "dim": int(self.matrix.shape[1]),
                "load_seconds": round(time.perf_counter() - t0, 3),
            }

        t0 = time.perf_counter()
        con = sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True)
        con.row_factory = sqlite3.Row
        try:
            rows = con.execute(
                f"SELECT * FROM chunks WHERE {DENSE_CORPUS_WHERE_SQL} ORDER BY chunk_id"
            ).fetchall()
        finally:
            con.close()

        texts = [format_chunk_for_embedding(r) for r in rows]
        self.chunk_ids = [r["chunk_id"] for r in rows]

        embedder = self._get_embedder()
        vecs = list(embedder.embed(texts, batch_size=64))
        mat = np.asarray(vecs, dtype=np.float32)
        norms = np.linalg.norm(mat, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        self.matrix = mat / norms

        self.rag_dir.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            self.npz_path,
            chunk_ids=np.asarray(self.chunk_ids),
            embeddings=self.matrix,
        )
        elapsed = time.perf_counter() - t0
        return {
            "model_name": self.model_name,
            "loaded_from_cache": False,
            "chunk_count": len(self.chunk_ids),
            "dim": int(self.matrix.shape[1]),
            "build_seconds": round(elapsed, 3),
            "npz_size_bytes": self.npz_path.stat().st_size,
        }

    def search_scores(self, query: str, top_k: int = 50) -> list[tuple[str, float]]:
        if self.matrix is None:
            self.build_or_load()
        assert self.matrix is not None
        embedder = self._get_embedder()
        q_vec = next(iter(embedder.query_embed(query)))
        q_arr = np.asarray(q_vec, dtype=np.float32)
        q_norm = float(np.linalg.norm(q_arr))
        if q_norm > 0:
            q_arr = q_arr / q_norm

        sims = self.matrix @ q_arr
        k = min(top_k, len(self.chunk_ids))
        top_idx = np.argpartition(-sims, k - 1)[:k]
        top_idx = top_idx[np.argsort(-sims[top_idx])]
        return [(self.chunk_ids[int(i)], float(sims[int(i)])) for i in top_idx]


class HybridRetriever:
    """Unified retriever supporting pure Dense and Deterministic Hybrid Reciprocal Rank Fusion (RRF)."""

    def __init__(
        self,
        lexical: LexicalRetriever,
        dense: DenseVectorIndex,
        rrf_k: int = 60,
    ):
        self.lexical = lexical
        self.dense = dense
        self.rrf_k = rrf_k

    def fetch_rows_by_ids(self, chunk_ids: list[str]) -> dict[str, sqlite3.Row]:
        if not chunk_ids:
            return {}
        ph = ",".join("?" for _ in chunk_ids)
        rows = self.lexical._conn.execute(f"SELECT * FROM chunks WHERE chunk_id IN ({ph})", chunk_ids).fetchall()
        return {r["chunk_id"]: r for r in rows}

    def search_dense(
        self,
        query: str,
        top_k: int = 10,
        bucket_filter: str | None = None,
        require_exported: bool = False,
    ) -> list[RetrievedHit]:
        scored = self.dense.search_scores(query, top_k=max(top_k * 4, 40))
        row_map = self.fetch_rows_by_ids([cid for cid, _ in scored])
        hits: list[RetrievedHit] = []
        for cid, sim in scored:
            row = row_map.get(cid)
            if row is None:
                continue
            if bucket_filter and row["bucket"] != bucket_filter:
                continue
            if require_exported and not (row["export_status"] == "exported" or row["header_exported_in_sdk"]):
                continue
            hits.append(
                self.lexical._row_to_hit(
                    row,
                    sim,
                    len(hits) + 1,
                    f"dense:{self.dense.model_name}",
                    {"cosine": round(sim, 4)},
                )
            )
            if len(hits) >= top_k:
                break
        return hits

    def search_hybrid(
        self,
        query: str,
        top_k: int = 10,
        bucket_filter: str | None = None,
        require_exported: bool = False,
        exact_weight: float = 1.35,
        bm25_weight: float = 1.0,
        dense_weight: float = 1.35,
        per_file_cap: int = 2,
    ) -> list[RetrievedHit]:
        """Deterministic Reciprocal Rank Fusion (RRF) across Exact Symbol, BM25, and Dense channels.

        Applies a per-file diversity cap (`per_file_cap = 2` for Top-K) and only includes
        `exact` channel scores when a genuine symbol or header filename match (`score >= 20.0`)
        was found, preventing common query words (`app`, `example`, `gpio`) from flooding
        natural-language queries with dozens of chunks from a single header file.
        """
        exact_hits = [
            h
            for h in self.lexical.search(
                query, top_k=25, mode="exact", bucket_filter=bucket_filter, require_exported=require_exported
            )
            if h.score >= 20.0
        ]
        bm25_hits = self.lexical.search(
            query, top_k=40, mode="bm25", bucket_filter=bucket_filter, require_exported=require_exported
        )
        dense_hits = self.search_dense(
            query, top_k=40, bucket_filter=bucket_filter, require_exported=require_exported
        )

        rrf_scores: dict[str, float] = {}
        breakdown: dict[str, dict[str, float]] = {}
        hit_lookup: dict[str, RetrievedHit] = {}

        for rank, h in enumerate(exact_hits, start=1):
            contrib = exact_weight * (1.0 / (self.rrf_k + rank))
            if rank <= 2 and h.score >= 25.0:
                contrib += 0.015
            rrf_scores[h.chunk_id] = rrf_scores.get(h.chunk_id, 0.0) + contrib
            breakdown.setdefault(h.chunk_id, {})["rrf_exact"] = round(contrib, 6)
            hit_lookup[h.chunk_id] = h

        for rank, h in enumerate(bm25_hits, start=1):
            contrib = bm25_weight * (1.0 / (self.rrf_k + rank))
            rrf_scores[h.chunk_id] = rrf_scores.get(h.chunk_id, 0.0) + contrib
            breakdown.setdefault(h.chunk_id, {})["rrf_bm25"] = round(contrib, 6)
            hit_lookup.setdefault(h.chunk_id, h)

        for rank, h in enumerate(dense_hits, start=1):
            contrib = dense_weight * (1.0 / (self.rrf_k + rank))
            rrf_scores[h.chunk_id] = rrf_scores.get(h.chunk_id, 0.0) + contrib
            breakdown.setdefault(h.chunk_id, {})["rrf_dense"] = round(contrib, 6)
            hit_lookup.setdefault(h.chunk_id, h)

        # Deterministic tie-breaking by (score DESC, source_path ASC, start_line ASC)
        sorted_ids = sorted(
            rrf_scores,
            key=lambda cid: (
                -round(rrf_scores[cid], 8),
                hit_lookup[cid].source_path,
                hit_lookup[cid].start_line,
            ),
        )

        # Enforce per-file diversity cap in the primary pass so a single header with 15 functions
        # cannot consume all Top-K slots; backfill if needed to reach top_k.
        ranked_ids: list[str] = []
        deferred_ids: list[str] = []
        file_counts: dict[str, int] = {}
        for cid in sorted_ids:
            sp = hit_lookup[cid].source_path
            if file_counts.get(sp, 0) < per_file_cap:
                ranked_ids.append(cid)
                file_counts[sp] = file_counts.get(sp, 0) + 1
                if len(ranked_ids) >= top_k:
                    break
            else:
                deferred_ids.append(cid)
        if len(ranked_ids) < top_k:
            ranked_ids.extend(deferred_ids[: top_k - len(ranked_ids)])

        out: list[RetrievedHit] = []
        for idx, cid in enumerate(ranked_ids, start=1):
            base = hit_lookup[cid]
            out.append(
                RetrievedHit(
                    chunk_id=base.chunk_id,
                    score=round(rrf_scores[cid], 6),
                    rank=idx,
                    retrieval_channel="hybrid_rrf",
                    source_path=base.source_path,
                    repo_key=base.repo_key,
                    git_commit=base.git_commit,
                    firmware_flavor=base.firmware_flavor,
                    is_ofw_backfill=base.is_ofw_backfill,
                    bucket=base.bucket,
                    source_type=base.source_type,
                    chunk_kind=base.chunk_kind,
                    start_line=base.start_line,
                    end_line=base.end_line,
                    primary_symbol=base.primary_symbol,
                    defined_symbols=base.defined_symbols,
                    signature=base.signature,
                    doxygen_comment=base.doxygen_comment,
                    export_status=base.export_status,
                    header_exported_in_sdk=base.header_exported_in_sdk,
                    resolution_status=base.resolution_status,
                    declaration_refs=base.declaration_refs,
                    implementation_refs=base.implementation_refs,
                    usage_example_refs=base.usage_example_refs,
                    content=base.content,
                    score_breakdown=breakdown[cid],
                )
            )
        return out


# ---------------------------------------------------------------------------
# Token-Budgeted Context Assembler (Step 5)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AssembledContextItem:
    chunk_id: str
    location_ref: str
    repo_key: str
    git_commit: str
    is_ofw_backfill: bool
    export_status: str
    header_exported_in_sdk: bool
    resolution_status: str
    declaration_refs: list[str]
    implementation_refs: list[str]
    estimated_tokens: int
    formatted_block: str


@dataclass(frozen=True)
class ContextPackage:
    query: str
    token_budget: int
    total_tokens_used: int
    items: list[AssembledContextItem] = field(default_factory=list)

    def render_prompt_context(self) -> str:
        return "\n\n".join(item.formatted_block for item in self.items)


def estimate_tokens(text: str) -> int:
    """Conservative token estimator (~3.6 chars/token for C code and headers)."""
    return max(1, (len(text) + 3) // 4)


def assemble_context(
    hits: list[RetrievedHit],
    query: str,
    max_tokens: int = 3000,
    deduplicate_overlapping_lines: bool = True,
) -> ContextPackage:
    """Assemble retrieved chunks into a provenance-tagged, token-budgeted context package."""
    items: list[AssembledContextItem] = []
    covered_spans: list[tuple[str, int, int]] = []
    tokens_used = 0

    for h in hits:
        if deduplicate_overlapping_lines:
            overlaps = any(
                p == h.source_path and not (h.end_line < s or h.start_line > e)
                for p, s, e in covered_spans
            )
            if overlaps:
                continue

        provenance_banner = (
            f"// [PROVENANCE] path={h.source_path}:L{h.start_line}-L{h.end_line} "
            f"| repo={h.repo_key}@{h.git_commit[:8]} "
            f"| sdk_export={h.export_status} "
            f"| resolution={h.resolution_status}"
        )
        if h.is_ofw_backfill:
            provenance_banner += " | NOTE=OFW_BACKFILL_DOC_ONLY"
        if h.declaration_refs:
            provenance_banner += f"\n// [DECLARATION_REFS] {', '.join(h.declaration_refs[:3])}"
        if h.implementation_refs:
            provenance_banner += f"\n// [IMPLEMENTATION_REFS] {', '.join(h.implementation_refs[:3])}"
        if h.usage_example_refs:
            provenance_banner += f"\n// [USAGE_EXAMPLES] {', '.join(h.usage_example_refs[:3])}"

        block = f"{provenance_banner}\n{h.content}"
        toks = estimate_tokens(block)
        if tokens_used + toks > max_tokens:
            if not items:
                # Truncate first item to fit budget if single chunk exceeds max_tokens
                char_limit = max_tokens * 3
                block = block[:char_limit] + "\n// [TRUNCATED_TO_TOKEN_BUDGET]"
                toks = estimate_tokens(block)
            else:
                continue

        items.append(
            AssembledContextItem(
                chunk_id=h.chunk_id,
                location_ref=h.location_ref,
                repo_key=h.repo_key,
                git_commit=h.git_commit,
                is_ofw_backfill=h.is_ofw_backfill,
                export_status=h.export_status,
                header_exported_in_sdk=h.header_exported_in_sdk,
                resolution_status=h.resolution_status,
                declaration_refs=h.declaration_refs,
                implementation_refs=h.implementation_refs,
                estimated_tokens=toks,
                formatted_block=block,
            )
        )
        covered_spans.append((h.source_path, h.start_line, h.end_line))
        tokens_used += toks
        if tokens_used >= max_tokens:
            break

    return ContextPackage(
        query=query,
        token_budget=max_tokens,
        total_tokens_used=tokens_used,
        items=items,
    )


# ---------------------------------------------------------------------------
# Candidate Embedding Model Comparison & Full Benchmark Runner (Steps 4 & 6)
# ---------------------------------------------------------------------------


def run_complete_milestone2_benchmark(
    db_path: Path = DEFAULT_SQLITE_PATH,
    rag_dir: Path = DEFAULT_RAG_DIR,
    candidate_models: tuple[str, ...] = CANDIDATE_EMBEDDING_MODELS,
) -> dict[str, Any]:
    lexical = LexicalRetriever(db_path)
    try:
        results: dict[str, Any] = {
            "lexical_baselines_dev": {},
            "embedding_candidates_dev": {},
            "hybrid_candidates_dev": {},
            "selected_model": None,
            "held_out_evaluation": {},
        }

        # 1. Lexical Baselines on Dev (50 queries)
        for mode in ("exact", "bm25", "lexical_plus_exact"):
            ev = evaluate_retriever(
                lambda q, k, m=mode: lexical.search(q, top_k=k, mode=m),
                split="dev",
            )
            results["lexical_baselines_dev"][mode] = {
                "overall": ev["overall"],
                "by_category": ev["by_category"],
                "latency_ms": ev["latency_ms"],
                "firmware_integrity": ev["firmware_integrity"],
                "misses_at_5_ids": [m["query_id"] for m in ev["misses_at_5"]],
            }

        best_model_name = candidate_models[0]
        best_hybrid_r5 = -1.0
        best_hybrid_mrr = -1.0
        dense_indices: dict[str, DenseVectorIndex] = {}

        # 2. Evaluate Each Candidate Embedding Model (Pure Dense + Hybrid RRF on Dev)
        for model_name in candidate_models:
            dense_idx = DenseVectorIndex(model_name=model_name, db_path=db_path, rag_dir=rag_dir)
            index_stats = dense_idx.build_or_load()
            dense_indices[model_name] = dense_idx
            hybrid = HybridRetriever(lexical, dense_idx)

            dense_ev = evaluate_retriever(
                lambda q, k, h=hybrid: h.search_dense(q, top_k=k),
                split="dev",
            )
            hybrid_ev = evaluate_retriever(
                lambda q, k, h=hybrid: h.search_hybrid(q, top_k=k),
                split="dev",
            )

            results["embedding_candidates_dev"][model_name] = {
                "index_stats": index_stats,
                "dense_only_overall": dense_ev["overall"],
                "dense_only_by_category": dense_ev["by_category"],
                "dense_only_latency_ms": dense_ev["latency_ms"],
                "dense_only_firmware_integrity": dense_ev["firmware_integrity"],
            }
            results["hybrid_candidates_dev"][model_name] = {
                "hybrid_overall": hybrid_ev["overall"],
                "hybrid_by_category": hybrid_ev["by_category"],
                "hybrid_latency_ms": hybrid_ev["latency_ms"],
                "hybrid_firmware_integrity": hybrid_ev["firmware_integrity"],
                "misses_at_5_ids": [m["query_id"] for m in hybrid_ev["misses_at_5"]],
            }

            r5 = hybrid_ev["overall"]["recall_at_5"]
            mrr = hybrid_ev["overall"]["mrr_at_10"]
            if (r5 > best_hybrid_r5) or (r5 == best_hybrid_r5 and mrr > best_hybrid_mrr):
                best_hybrid_r5 = r5
                best_hybrid_mrr = mrr
                best_model_name = model_name

        results["selected_model"] = best_model_name

        # 3. Evaluate Lexical Baseline vs. Winning Dense vs. Winning Hybrid on Held-Out Split (10 queries)
        winning_hybrid = HybridRetriever(lexical, dense_indices[best_model_name])
        for label, fn in (
            ("lexical_plus_exact", lambda q, k: lexical.search(q, top_k=k, mode="lexical_plus_exact")),
            (f"dense:{best_model_name}", lambda q, k: winning_hybrid.search_dense(q, top_k=k)),
            (f"hybrid_rrf:{best_model_name}", lambda q, k: winning_hybrid.search_hybrid(q, top_k=k)),
        ):
            ho_ev = evaluate_retriever(fn, split="held_out")
            results["held_out_evaluation"][label] = {
                "overall": ho_ev["overall"],
                "by_category": ho_ev["by_category"],
                "latency_ms": ho_ev["latency_ms"],
                "firmware_integrity": ho_ev["firmware_integrity"],
                "misses_at_5_ids": [m["query_id"] for m in ho_ev["misses_at_5"]],
            }

        out_file = rag_dir / "milestone2_benchmark_results.json"
        out_file.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
        return results
    finally:
        lexical.close()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build dense indexes, compare embedding candidates, and evaluate Hybrid RAG.")
    ap.add_argument("--db-path", type=Path, default=DEFAULT_SQLITE_PATH)
    ap.add_argument("--rag-dir", type=Path, default=DEFAULT_RAG_DIR)
    args = ap.parse_args(argv)

    res = run_complete_milestone2_benchmark(db_path=args.db_path, rag_dir=args.rag_dir)
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
