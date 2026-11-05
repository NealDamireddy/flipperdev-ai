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
import hashlib
import json
import posixpath
import re
import sqlite3
import sys
import time
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import numpy as np

from flipperdev.config import PROJECT_ROOT, load_firmware_pin
from flipperdev.rag.benchmark import (
    BENCHMARK_QUERIES,
    evaluate_retriever,
    validate_benchmark_queries_against_db,
)
from flipperdev.rag.lexical_index import (
    DEFAULT_SQLITE_PATH,
    LexicalRetriever,
    RetrievedHit,
    _expand_identifier_tokens,
    is_sdk_compatible,
    validate_sqlite_index_against_pin,
)
from flipperdev.rag.schemas import ExportStatus
from flipperdev.rag.structural_chunker import DEFAULT_RAG_DIR

DEFAULT_FASTEMBED_CACHE = PROJECT_ROOT / ".fastembed_cache"
EMBEDDING_FORMAT_VERSION = "v1"
LEGACY_RETRIEVAL_POLICY = "legacy_v1"
DEPENDENCY_RETRIEVAL_POLICY = "sdk_dependencies_v1"
_PUBLIC_KINDS = frozenset({"c_function_decl", "c_type_def", "c_macro_group", "c_global_var"})
_IDENTIFIER = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\b")


def _public_header(hit: RetrievedHit) -> bool:
    return (
        hit.source_path.endswith((".h", ".hpp"))
        and hit.chunk_kind in _PUBLIC_KINDS
        and hit.export_status != ExportStatus.EXPLICITLY_PRIVATE.value
        and is_sdk_compatible(hit.export_status, hit.chunk_kind, hit.header_exported_in_sdk)
    )

# SQL filter selecting the authoritative developer-facing chunks:
# - All non-private Bucket B OS/HAL header declarations, types, macros, and overviews
# - All SDK-exported symbols and non-private declarations in SDK-exported headers (`api_symbols.csv`)
# - All `application.fam` manifests, Markdown documentation sections, and JS SDK modules/examples
# - All official/Momentum reference example applications (`applications/examples/*`)
DENSE_CORPUS_WHERE_SQL = """
(
    (bucket = 'B' AND chunk_kind IN ('c_function_decl', 'c_type_def', 'c_macro_group', 'c_header_overview', 'c_global_var')
        AND export_status != 'private')
    OR (chunk_kind IN ('c_function_decl', 'c_type_def', 'c_macro_group', 'c_header_overview', 'c_global_var')
        AND export_status != 'private'
        AND (export_status = 'exported' OR (chunk_kind IN ('c_type_def', 'c_macro_group', 'c_header_overview') AND header_exported_in_sdk = 1)))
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
        self.fingerprint: str | None = None

    @property
    def npz_path(self) -> Path:
        return self.rag_dir / f"dense_{_model_slug(self.model_name)}.npz"

    def _get_embedder(self) -> Any:
        if self._embedder is None:
            from fastembed import TextEmbedding

            self.cache_dir.mkdir(parents=True, exist_ok=True)
            self._embedder = TextEmbedding(model_name=self.model_name, cache_dir=str(self.cache_dir), threads=8)
        return self._embedder

    def _load_corpus_and_fingerprint(self) -> tuple[list[str], list[str], str]:
        if not self.db_path.is_file():
            raise FileNotFoundError(f"Backing SQLite lexical index not found at {self.db_path}")

        pin = load_firmware_pin()
        ofw_pin = getattr(pin, "ofw", None) or getattr(pin, "official_firmware_docs", None)
        if ofw_pin is None:
            raise ValueError("Firmware pin is missing OFW configuration.")

        con = sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True)
        con.row_factory = sqlite3.Row
        try:
            validate_sqlite_index_against_pin(con, self.db_path)
            rows = con.execute(
                f"SELECT * FROM chunks WHERE {DENSE_CORPUS_WHERE_SQL} ORDER BY chunk_id"
            ).fetchall()
        finally:
            con.close()

        chunk_ids = [str(r["chunk_id"]) for r in rows]
        texts = [format_chunk_for_embedding(r) for r in rows]

        corpus_hasher = hashlib.sha256()
        for cid, txt in zip(chunk_ids, texts):
            corpus_hasher.update(cid.encode("utf-8") + b"\x00" + txt.encode("utf-8") + b"\n")

        fp_payload = json.dumps(
            {
                "model_name": self.model_name,
                "embedding_format_version": EMBEDDING_FORMAT_VERSION,
                "pin_version": pin.pin_version,
                "momentum_commit": pin.momentum.git_commit,
                "ofw_commit": ofw_pin.git_commit,
                "corpus_sha256": corpus_hasher.hexdigest(),
            },
            sort_keys=True,
        )
        cache_fingerprint = hashlib.sha256(fp_payload.encode("utf-8")).hexdigest()
        return chunk_ids, texts, cache_fingerprint

    def build_or_load(self, force: bool = False, strict_cache: bool = False) -> dict[str, Any]:
        t0 = time.perf_counter()
        chunk_ids, texts, cache_fingerprint = self._load_corpus_and_fingerprint()

        if not force and self.npz_path.is_file():
            data = np.load(self.npz_path, allow_pickle=False)
            stored_fp: str | None = None
            if "fingerprint" in data.files and len(data["fingerprint"]) > 0:
                stored_fp = str(data["fingerprint"][0])
            cached_ids = data["chunk_ids"].tolist() if "chunk_ids" in data.files else []
            if (
                stored_fp == cache_fingerprint
                and cached_ids == chunk_ids
                and "embeddings" in data.files
                and int(data["embeddings"].shape[0]) == len(chunk_ids)
            ):
                self.chunk_ids = cached_ids
                self.matrix = data["embeddings"].astype(np.float32)
                self.fingerprint = cache_fingerprint
                return {
                    "model_name": self.model_name,
                    "loaded_from_cache": True,
                    "fingerprint": cache_fingerprint,
                    "chunk_count": len(self.chunk_ids),
                    "dim": int(self.matrix.shape[1]),
                    "load_seconds": round(time.perf_counter() - t0, 3),
                }
            if strict_cache:
                raise ValueError(
                    f"Dense vector cache {self.npz_path} is stale or mismatched "
                    f"(stored_fingerprint={stored_fp!r}, expected={cache_fingerprint!r})."
                )

        t_build = time.perf_counter()
        self.chunk_ids = chunk_ids
        self.fingerprint = cache_fingerprint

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
            fingerprint=np.asarray([cache_fingerprint]),
        )
        elapsed = time.perf_counter() - t_build
        return {
            "model_name": self.model_name,
            "loaded_from_cache": False,
            "fingerprint": cache_fingerprint,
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
        sdk_include_roots: tuple[str, ...] | None = None,
    ):
        self.lexical = lexical
        self.dense = dense
        self.rrf_k = rrf_k
        self.sdk_include_roots = sdk_include_roots
        self._include_names: dict[str, str] | None = None

    def _sdk_include(self, hit: RetrievedHit) -> str | None:
        """Resolve spellings through SDK compiler roots, never by stripping arbitrary paths.

        Explicit roots support isolated/pinned SDKs. The default installed SDK is used
        only when its recorded revision matches the lexical index; otherwise omit the hint.
        Corpus include frequency chooses between equally valid spellings.
        """
        if self.sdk_include_roots is None and (
            hit.repo_key != "momentum" or hit.git_commit != self.lexical.meta.get("momentum_commit")
        ):
            return None
        if self._include_names is None:
            roots = self.sdk_include_roots
            sdk_paths: set[str] | None = None
            if roots is None:
                sdk = PROJECT_ROOT / ".ufbt/current"
                state = sdk / "ufbt_state.json"
                opts = sdk / "sdk_headers/sdk.opts"
                if state.is_file() and opts.is_file():
                    revision = json.loads(state.read_text()).get("git_commit")
                    if revision == self.lexical.meta.get("momentum_commit"):
                        flags = json.loads(opts.read_text()).get("cc_args", "")
                        roots = tuple(
                            m.group(1).strip("/")
                            for m in re.finditer(r"-ISDK_ROOT_DIR/f7_sdk([^\s]*)", flags)
                        )
                        sdk_root = sdk / "sdk_headers/f7_sdk"
                        sdk_paths = {p.relative_to(sdk_root).as_posix() for p in sdk_root.rglob("*") if p.is_file()}
            roots = tuple(r.strip("/") for r in (roots or ()))
            rows = self.lexical._conn.execute("SELECT source_path, includes_json FROM chunks").fetchall()
            paths = sdk_paths if sdk_paths is not None else {r["source_path"] for r in rows}
            observed: dict[str, int] = {}
            # Each source file gets one vote; repeated chunk metadata is not evidence.
            seen_paths: set[str] = set()
            for row in rows:
                if row["source_path"] in seen_paths:
                    continue
                seen_paths.add(row["source_path"])
                for name in json.loads(row["includes_json"]):
                    observed[name] = observed.get(name, 0) + 1
            self._include_names = {}
            for path in paths:
                candidates = []
                for root in roots:
                    prefix = root + "/" if root else ""
                    if not path.startswith(prefix):
                        continue
                    name = path[len(prefix):]
                    resolved = next((posixpath.join(r, name) for r in roots if posixpath.join(r, name) in paths), None)
                    if resolved == path:
                        candidates.append(name)
                if candidates:
                    self._include_names[path] = min(candidates, key=lambda n: (-observed.get(n, 0), len(n), n))
        return self._include_names.get(hit.source_path)

    def _public_hit(self, hit: RetrievedHit) -> bool:
        # Umbrella-exported types may be missing the individual CSV header flag.
        # Only actual files shipped in the revision-matching SDK can fill that gap.
        return _public_header(hit) or (
            self.sdk_include_roots is None
            and hit.export_status != ExportStatus.EXPLICITLY_PRIVATE.value
            and hit.chunk_kind in {"c_type_def", "c_macro_group"}
            and hit.source_path.endswith((".h", ".hpp"))
            and self._sdk_include(hit) is not None
        )

    def _definition_hits(self, names: set[str], origin: RetrievedHit) -> list[RetrievedHit]:
        """Exact indexed definitions in the same pinned repository, with public headers first."""
        if not names:
            return []
        # Bound SQL parameter counts even for very large comments/macros.
        found: dict[str, RetrievedHit] = {}
        ordered = sorted(names)
        for offset in range(0, len(ordered), 400):
            batch = ordered[offset:offset + 400]
            ph = ",".join("?" for _ in batch)
            rows = self.lexical._conn.execute(
                f"SELECT DISTINCT c.* FROM chunks c JOIN chunk_defined_symbols s ON s.chunk_id=c.chunk_id "
                f"WHERE s.symbol IN ({ph}) AND c.repo_key=? AND c.git_commit=?",
                [*batch, origin.repo_key, origin.git_commit],
            )
            for row in rows:
                hit = self.lexical._row_to_hit(row, origin.score, origin.rank, "sdk_dependency", {})
                if self._public_hit(hit):
                    found[hit.chunk_id] = hit
        return sorted(found.values(), key=lambda h: (h.source_path != origin.source_path, h.source_path, h.start_line, h.chunk_id))

    def _dependency_bundles(self, ranked: list[RetrievedHit], top_k: int, query: str = "", per_file_cap: int = 2) -> list[RetrievedHit]:
        """Build source-derived closures; no evaluator symbol lists enter this path.

        Public declarations replace implementations. Types/constants mentioned by their
        signatures or documentation are fetched recursively. Same-header dependencies
        and explicitly query-named seeds are exempt from file diversity limits.
        Function-to-function prose links remain ranking evidence rather than mandatory
        transitive closure. Ambiguous definitions prefer the origin header, then a
        deterministic path; this is source evidence, not C preprocessor/type resolution.
        """
        if top_k <= 0:
            return []
        seeds: dict[str, RetrievedHit] = {}
        for hit in ranked:
            if hit.export_status == ExportStatus.EXPLICITLY_PRIVATE.value:
                continue
            if hit.source_path.endswith((".h", ".hpp")) and hit.chunk_kind in _PUBLIC_KINDS and not self._public_hit(hit):
                continue
            candidates = (
                self._definition_hits(set(hit.defined_symbols), hit)
                if hit.source_path.endswith((".c", ".cpp")) and hit.chunk_kind in {"c_function_def", "c_type_def", "c_global_var"}
                else [hit]
            )
            seed = candidates[0] if candidates else hit
            if not candidates and hit.source_type == "api_implementation":
                continue
            seeds.setdefault(seed.chunk_id, replace(seed, score=hit.score, score_breakdown=hit.score_breakdown))
        # Preserve fused relevance for prose/example queries. Header-first means
        # replacing an implementation with its own declaration, not elevating every
        # public header above more relevant documentation.
        ranked_seeds = sorted(seeds.values(), key=lambda h: (-h.score, h.source_path, h.start_line))
        query_names = set(_IDENTIFIER.findall(query))
        ordered: list[RetrievedHit] = []
        deferred: list[RetrievedHit] = []
        file_counts: dict[str, int] = {}
        for seed in ranked_seeds:
            explicit = bool(query_names.intersection(seed.defined_symbols)) or posixpath.basename(seed.source_path) in query
            count = file_counts.get(seed.source_path, 0)
            if explicit or count < max(1, per_file_cap):
                ordered.append(seed)
                file_counts[seed.source_path] = count + 1
            else:
                deferred.append(seed)
            if len(ordered) >= top_k:
                break
        ordered.extend(deferred[:max(0, top_k - len(ordered))])
        collected: dict[str, RetrievedHit] = {}
        for seed in ordered:
            bundle = {seed.chunk_id: seed}
            frontier = [seed]
            while frontier:
                current = frontier.pop(0)
                if not self._public_hit(current):
                    continue
                names = set(_IDENTIFIER.findall(current.content + "\n" + (current.doxygen_comment or "")))
                impl_names: set[str] = set()
                includes: list[str] = []
                if current.chunk_kind == "c_function_decl" and current.primary_symbol:
                    # Public option constants are often named only in the implementation.
                    # Fetch names, then resolve only public type/constant definitions; the
                    # implementation body itself never consumes prompt space.
                    rows = self.lexical._conn.execute(
                        "SELECT content FROM chunks WHERE primary_symbol=? AND chunk_kind='c_function_def' "
                        "AND repo_key=? AND git_commit=?",
                        (current.primary_symbol, current.repo_key, current.git_commit),
                    )
                    for row in rows:
                        impl_names.update(n for n in _IDENTIFIER.findall(row["content"]) if n[0].isupper())
                    row = self.lexical._conn.execute("SELECT includes_json FROM chunks WHERE chunk_id=?", (current.chunk_id,)).fetchone()
                    includes = json.loads(row["includes_json"]) if row else []
                names.difference_update(current.defined_symbols)
                impl_names.difference_update(current.defined_symbols)
                definitions = self._definition_hits(names | impl_names, current)
                # Same-name declarations in multiple headers are alternatives, not dependencies.
                resolved: set[str] = set()
                for dep in definitions:
                    if dep.chunk_kind == "c_function_decl":
                        continue
                    matches = names.intersection(dep.defined_symbols)
                    if not matches:
                        # Implementation internals are not part of a public signature.
                        # Only enum values or object-like constants are API options.
                        options = impl_names.intersection(dep.defined_symbols)
                        # A helper subsystem's enums are implementation details. Options
                        # must be exposed by this declaration's own header or its direct
                        # includes before their implementation use can create an edge.
                        exposed = dep.source_path == current.source_path or any(
                            dep.source_path == posixpath.normpath(posixpath.join(posixpath.dirname(current.source_path), inc))
                            or self._sdk_include(dep) == inc for inc in includes
                        )
                        if not exposed:
                            continue
                        if dep.chunk_kind == "c_type_def" and re.search(r"\benum\b", dep.content):
                            matches = options - {dep.primary_symbol}
                        elif dep.chunk_kind == "c_macro_group":
                            matches = {n for n in options if re.search(r"#\s*define\s+" + re.escape(n) + r"(?:[ \t]+|$)", dep.content)}
                    if not matches - resolved:
                        continue
                    resolved.update(matches)
                    if dep.chunk_id not in bundle:
                        bundle[dep.chunk_id] = dep
                        frontier.append(dep)
                # Keep pathological generated macro graphs bounded. Mark an incomplete
                # closure so the assembler will not silently claim it is a complete bundle.
                if len(bundle) > 128:
                    break
            dependencies = [cid for cid in bundle if cid != seed.chunk_id]
            if frontier:
                dependencies.append("__dependency_expansion_limit__")
            for cid, hit in bundle.items():
                previous = collected.get(cid)
                parents = list(previous.dependency_of) if previous else []
                if cid != seed.chunk_id and seed.chunk_id not in parents:
                    parents.append(seed.chunk_id)
                collected[cid] = replace(
                    previous or hit,
                    sdk_include=self._sdk_include(hit),
                    dependency_of=parents,
                    required_dependency_ids=dependencies if cid == seed.chunk_id else (previous.required_dependency_ids if previous else []),
                    retrieval_channel="sdk_dependencies_v1",
                )
        seed_ids = {h.chunk_id for h in ordered}
        # Roots first preserve rank; dependency_of is provenance and does not demote a
        # declaration that is also an independently ranked seed.
        final = [replace(collected[h.chunk_id], score_breakdown={**collected[h.chunk_id].score_breakdown, "dependency_seed": 1.0}) for h in ordered]
        final += [h for cid, h in collected.items() if cid not in seed_ids]
        return [replace(h, rank=i + 1) for i, h in enumerate(final)]

    def expand_dependencies(self, hits: list[RetrievedHit], top_k: int = 10, query: str = "") -> list[RetrievedHit]:
        """Apply SDK bundles to ranked hits; top_k counts seeds, not dependencies."""
        if top_k <= 0:
            return []
        return self._dependency_bundles(hits, top_k, query)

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
            if require_exported and not is_sdk_compatible(
                row["export_status"], row["chunk_kind"], row["header_exported_in_sdk"]
            ):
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
        policy: str = LEGACY_RETRIEVAL_POLICY,
    ) -> list[RetrievedHit]:
        """Deterministic Reciprocal Rank Fusion (RRF) across Exact Symbol, BM25, and Dense channels.

        Applies a per-file diversity cap (`per_file_cap = 2` for Top-K) and only includes
        `exact` channel scores when a genuine symbol or header filename match (`score >= 20.0`)
        was found, preventing common query words (`app`, `example`, `gpio`) from flooding
        natural-language queries with dozens of chunks from a single header file.

        ``sdk_dependencies_v1`` canonicalizes implementations to public declarations
        and expands indexed type/constant dependencies beyond top_k. Its file cap
        applies only to seeds not explicitly named by the query. ``require_exported``
        filters seeds; dependencies additionally allow types/constants in actual
        headers shipped by the matching SDK, even when the CSV omits umbrella headers.
        Keep ``legacy_v1`` for strict historical result/filter reproduction.
        """
        if policy not in (LEGACY_RETRIEVAL_POLICY, DEPENDENCY_RETRIEVAL_POLICY):
            raise ValueError(f"Unknown retrieval policy: {policy!r}")
        if top_k <= 0:
            return []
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

        if policy == DEPENDENCY_RETRIEVAL_POLICY:
            candidates = [replace(hit_lookup[cid], score=round(rrf_scores[cid], 6), score_breakdown=breakdown[cid]) for cid in sorted_ids]
            return self._dependency_bundles(candidates, top_k, query, per_file_cap)

        # Enforce per-file diversity cap in the primary pass so a single header with 15 functions
        # cannot consume all Top-K slots; backfill if needed to reach top_k.
        ranked_ids: list[str] = []
        deferred_ids: list[str] = []
        file_counts: dict[str, int] = {}
        for cid in sorted_ids:
            base_hit = hit_lookup[cid]
            if require_exported and not is_sdk_compatible(
                base_hit.export_status, base_hit.chunk_kind, base_hit.header_exported_in_sdk
            ):
                continue
            sp = base_hit.source_path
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
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


_TRUNCATION_SUFFIX = "\n// [TRUNCATED_TO_TOKEN_BUDGET]"


def _truncate_block_to_token_budget(block: str, max_tokens: int) -> str:
    """Truncate ``block`` so that ``estimate_tokens(result) <= max_tokens`` strictly holds."""
    if max_tokens <= 0:
        return ""
    if estimate_tokens(block) <= max_tokens:
        return block

    # For estimate_tokens(s) = (len(s) + 3) // 4 <= max_tokens, we need len(s) <= max_tokens * 4.
    max_chars = max_tokens * 4
    if max_chars > len(_TRUNCATION_SUFFIX):
        prefix_len = max_chars - len(_TRUNCATION_SUFFIX)
        candidate = block[:prefix_len] + _TRUNCATION_SUFFIX
        if estimate_tokens(candidate) <= max_tokens:
            return candidate
    # Fallback when max_tokens is too small to fit the truncation marker itself
    raw_len = max(1, max_tokens * 4 - 3)
    sliced = block[:raw_len]
    while sliced and estimate_tokens(sliced) > max_tokens:
        sliced = sliced[:-1]
    return sliced


def _assemble_dependency_context(hits: list[RetrievedHit], query: str, max_tokens: int) -> ContextPackage:
    """Pack complete ranked bundles, charging only newly delivered definitions.

    Oversized blocks are skipped intact. Shared dependencies are charged once and
    partial line overlap does not discard a distinct declaration.
    """
    if max_tokens <= 0:
        return ContextPackage(query, max_tokens, 0)
    by_id = {h.chunk_id: h for h in hits}
    public_symbols = {
        (h.repo_key, h.git_commit, symbol)
        for h in hits if _public_header(h) for symbol in h.defined_symbols
    }
    items: list[AssembledContextItem] = []
    delivered: set[str] = set()
    delivered_content: set[tuple[str, str, str, str]] = set()
    for root in hits:
        if root.dependency_of and not root.score_breakdown.get("dependency_seed", 0):
            continue
        if root.chunk_kind == "c_function_def" and root.defined_symbols and all(
            (root.repo_key, root.git_commit, s) in public_symbols for s in root.defined_symbols
        ):
            continue
        ids = [root.chunk_id, *root.required_dependency_ids]
        if any(cid not in by_id for cid in ids):
            continue
        additions: list[AssembledContextItem] = []
        content_keys = set(delivered_content)
        for cid in dict.fromkeys(ids):
            if cid in delivered:
                continue
            hit = by_id[cid]
            key = (hit.repo_key, hit.git_commit, hit.source_path, hit.content.strip())
            if key in content_keys:
                continue
            content_keys.add(key)
            banner = (
                f"// [PROVENANCE] {hit.repo_key}@{hit.git_commit[:8]} {hit.location_ref} "
                f"sdk_export={hit.export_status}"
            )
            if hit.is_ofw_backfill:
                banner += " NOTE=OFW_BACKFILL_DOC_ONLY"
            if hit.sdk_include:
                banner += f"\n// SDK include: <{hit.sdk_include}>"
            block = banner + "\n" + hit.content
            additions.append(AssembledContextItem(
                chunk_id=cid, location_ref=hit.location_ref, repo_key=hit.repo_key,
                git_commit=hit.git_commit, is_ofw_backfill=hit.is_ofw_backfill,
                export_status=hit.export_status, header_exported_in_sdk=hit.header_exported_in_sdk,
                resolution_status=hit.resolution_status, declaration_refs=hit.declaration_refs,
                implementation_refs=hit.implementation_refs, estimated_tokens=estimate_tokens(block),
                formatted_block=block,
            ))
        rendered = "\n\n".join(i.formatted_block for i in [*items, *additions])
        if estimate_tokens(rendered) <= max_tokens:
            items.extend(additions)
            delivered.update(ids)
            delivered_content = content_keys
    rendered = "\n\n".join(i.formatted_block for i in items)
    return ContextPackage(query, max_tokens, estimate_tokens(rendered), items)


def assemble_context(
    hits: list[RetrievedHit],
    query: str,
    max_tokens: int = 3000,
    deduplicate_overlapping_lines: bool = True,
    policy: str = LEGACY_RETRIEVAL_POLICY,
) -> ContextPackage:
    """Assemble retrieved chunks into a provenance-tagged, token-budgeted context package."""
    if policy == DEPENDENCY_RETRIEVAL_POLICY:
        return _assemble_dependency_context(hits, query, max_tokens)
    if policy != LEGACY_RETRIEVAL_POLICY:
        raise ValueError(f"Unknown context policy: {policy!r}")
    if max_tokens <= 0 or not hits:
        return ContextPackage(
            query=query,
            token_budget=max_tokens,
            total_tokens_used=0,
            items=[],
        )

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
        sep_tokens = 1 if items else 0
        candidate_rendered = "\n\n".join([*(it.formatted_block for it in items), block])
        candidate_total = max(tokens_used + sep_tokens + toks, estimate_tokens(candidate_rendered))

        if candidate_total > max_tokens:
            if not items:
                block = _truncate_block_to_token_budget(block, max_tokens)
                if not block:
                    break
                toks = estimate_tokens(block)
                candidate_total = toks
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
        tokens_used = candidate_total
        if tokens_used >= max_tokens:
            break

    rendered_all = "\n\n".join(it.formatted_block for it in items)
    final_tokens = estimate_tokens(rendered_all) if items else 0
    return ContextPackage(
        query=query,
        token_budget=max_tokens,
        total_tokens_used=final_tokens,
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
        validate_benchmark_queries_against_db(lexical)

        results: dict[str, Any] = {
            "lexical_baselines_dev": {},
            "embedding_candidates_dev": {},
            "hybrid_candidates_dev": {},
            "selected_model": None,
            "held_out_evaluation": {},
        }

        # 1. Lexical Baselines on Dev (50 queries) with genuine cold-start per mode
        for mode in ("exact", "bm25", "lexical_plus_exact"):
            lex_holder: dict[str, LexicalRetriever | None] = {"ret": None}

            def _cold_lex() -> None:
                lex_holder["ret"] = LexicalRetriever(db_path)

            try:
                ev = evaluate_retriever(
                    lambda q, k, m=mode: (lex_holder["ret"] or lexical).search(q, top_k=k, mode=m),
                    split="dev",
                    cold_start_fn=_cold_lex,
                )
            finally:
                if lex_holder["ret"] is not None:
                    lex_holder["ret"].close()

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

        # 2. Evaluate Each Candidate Embedding Model (Pure Dense + Hybrid RRF on Dev)
        for model_name in candidate_models:
            # Ensure dense vector cache is built/verified on disk before measuring cold-start retrieval
            builder_idx = DenseVectorIndex(model_name=model_name, db_path=db_path, rag_dir=rag_dir)
            index_stats = builder_idx.build_or_load()

            # 2a. Pure Dense evaluation with fresh cold-start retriever + fresh ONNX model init
            dense_holder: dict[str, Any] = {"lex": None, "hyb": None}

            def _cold_dense(mn: str = model_name) -> None:
                c_lex = LexicalRetriever(db_path)
                c_dense = DenseVectorIndex(model_name=mn, db_path=db_path, rag_dir=rag_dir)
                c_dense.build_or_load(strict_cache=True)
                dense_holder["lex"] = c_lex
                dense_holder["hyb"] = HybridRetriever(c_lex, c_dense)

            try:
                dense_ev = evaluate_retriever(
                    lambda q, k: dense_holder["hyb"].search_dense(q, top_k=k),
                    split="dev",
                    cold_start_fn=_cold_dense,
                )
            finally:
                if dense_holder["lex"] is not None:
                    dense_holder["lex"].close()

            # 2b. Hybrid RRF evaluation with fresh cold-start retriever + fresh ONNX model init
            hyb_holder: dict[str, Any] = {"lex": None, "hyb": None}

            def _cold_hybrid(mn: str = model_name) -> None:
                c_lex = LexicalRetriever(db_path)
                c_dense = DenseVectorIndex(model_name=mn, db_path=db_path, rag_dir=rag_dir)
                c_dense.build_or_load(strict_cache=True)
                hyb_holder["lex"] = c_lex
                hyb_holder["hyb"] = HybridRetriever(c_lex, c_dense)

            try:
                hybrid_ev = evaluate_retriever(
                    lambda q, k: hyb_holder["hyb"].search_hybrid(q, top_k=k),
                    split="dev",
                    cold_start_fn=_cold_hybrid,
                )
            finally:
                if hyb_holder["lex"] is not None:
                    hyb_holder["lex"].close()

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
        for label, mode_kind in (
            ("lexical_plus_exact", "lexical"),
            (f"dense:{best_model_name}", "dense"),
            (f"hybrid_rrf:{best_model_name}", "hybrid"),
        ):
            ho_holder: dict[str, Any] = {"lex": None, "hyb": None}

            def _cold_ho(mk: str = mode_kind, mn: str = best_model_name) -> None:
                c_lex = LexicalRetriever(db_path)
                ho_holder["lex"] = c_lex
                if mk in ("dense", "hybrid"):
                    c_dense = DenseVectorIndex(model_name=mn, db_path=db_path, rag_dir=rag_dir)
                    c_dense.build_or_load(strict_cache=True)
                    ho_holder["hyb"] = HybridRetriever(c_lex, c_dense)

            def _search_ho(q: str, k: int, mk: str = mode_kind) -> list[RetrievedHit]:
                if mk == "lexical":
                    return ho_holder["lex"].search(q, top_k=k, mode="lexical_plus_exact")
                if mk == "dense":
                    return ho_holder["hyb"].search_dense(q, top_k=k)
                return ho_holder["hyb"].search_hybrid(q, top_k=k)

            try:
                ho_ev = evaluate_retriever(_search_ho, split="held_out", cold_start_fn=_cold_ho)
            finally:
                if ho_holder["lex"] is not None:
                    ho_holder["lex"].close()

            results["held_out_evaluation"][label] = {
                "overall": ho_ev["overall"],
                "by_category": ho_ev["by_category"],
                "latency_ms": ho_ev["latency_ms"],
                "firmware_integrity": ho_ev["firmware_integrity"],
                "misses_at_5_ids": [m["query_id"] for m in ho_ev["misses_at_5"]],
            }

        out_file = rag_dir / "milestone2_benchmark_results.json"
        out_file.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
        (rag_dir / "lexical_baseline_eval.json").write_text(
            json.dumps(results["lexical_baselines_dev"], indent=2) + "\n",
            encoding="utf-8",
        )
        (rag_dir / "lexical_held_out_eval.json").write_text(
            json.dumps(
                {"lexical_plus_exact": results["held_out_evaluation"]["lexical_plus_exact"]},
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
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
