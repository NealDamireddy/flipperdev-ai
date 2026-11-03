"""Step 2 of Milestone 2: SQLite FTS5 Lexical & Exact-Symbol Baseline Retriever.

Stores two complementary lookup structures inside ``data/rag/lexical_index.sqlite``:
1. **Exact Symbol & Compatibility Tables (``chunks``, ``symbol_index``, ``api_exports``)**:
   - O(1) indexed lookup by exact C symbol name (`furi_timer_alloc`, `FuriHalSubGhzPreset`),
     `appid`, or header filename (`furi_hal_subghz.h`).
   - Preserves `export_status` (`exported` / `private` / `unlisted`), `header_exported_in_sdk`,
     `is_ofw_backfill`, `git_commit`, `start_line`, `end_line`, and Stage 2 resolution links.
2. **BM25 Full-Text Index (``chunks_fts``)**:
   - SQLite FTS5 virtual table with column weights favoring `primary_symbol` (10.0),
     `defined_symbols` (8.0), `signature` (5.0), `source_path` (4.0), `doxygen_comment` (3.0),
     and `content` (1.0).

Supports three deterministic retrieval modes for baseline comparison:
- ``exact``: Exact symbol/header lookup only
- ``bm25``: Pure FTS5 BM25 lexical ranking
- ``lexical_plus_exact``: Deterministic combination of exact symbol match + BM25 + SDK export
  compatibility prioritization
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
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from flipperdev.config import load_corpus_filter, load_firmware_pin
from flipperdev.rag.schemas import (
    ExportStatus,
    KnowledgeChunk,
    ResolutionStatus,
    SymbolResolutionLink,
)
from flipperdev.rag.structural_chunker import DEFAULT_RAG_DIR

DEFAULT_SQLITE_PATH = DEFAULT_RAG_DIR / "lexical_index.sqlite"

SDK_EXPORT_COMPATIBLE_SQL = (
    "(c.export_status != 'private' AND ("
    "c.export_status = 'exported' OR "
    "(c.chunk_kind IN ('c_type_def', 'c_macro_group', 'c_header_overview') AND c.header_exported_in_sdk = 1)"
    "))"
)


def is_sdk_compatible(
    export_status: str,
    chunk_kind: str,
    header_exported_in_sdk: bool | int,
) -> bool:
    """Canonical SDK compatibility rule when ``require_exported=True``."""
    if export_status == ExportStatus.EXPLICITLY_PRIVATE.value:
        return False
    if export_status == ExportStatus.EXPORTED.value:
        return True
    return bool(header_exported_in_sdk) and chunk_kind in (
        "c_type_def",
        "c_macro_group",
        "c_header_overview",
    )

_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|[0-9]+")
_QUERY_STOPWORDS = frozenset(
    {
        "a", "an", "and", "app", "application", "are", "as", "at", "be", "by", "c",
        "can", "code", "create", "do", "does", "example", "file", "files", "flipper",
        "for", "from", "function", "functions", "get", "how", "i", "in", "into", "is",
        "it", "momentum", "new", "of", "on", "or", "should", "struct", "that", "the",
        "to", "use", "using", "what", "when", "where", "which", "with", "write", "zero",
    }
)


@dataclass(frozen=True)
class RetrievedHit:
    chunk_id: str
    score: float
    rank: int
    retrieval_channel: str            # "exact_symbol" | "bm25" | "lexical_plus_exact" | "dense" | "hybrid_rrf"
    source_path: str
    repo_key: str
    git_commit: str
    firmware_flavor: str
    is_ofw_backfill: bool
    bucket: str
    source_type: str
    chunk_kind: str
    start_line: int
    end_line: int
    primary_symbol: str | None
    defined_symbols: list[str]
    signature: str | None
    doxygen_comment: str | None
    export_status: str
    header_exported_in_sdk: bool
    resolution_status: str
    declaration_refs: list[str]
    implementation_refs: list[str]
    usage_example_refs: list[str]
    content: str
    score_breakdown: dict[str, float] = field(default_factory=dict)
    # Optional retrieval-policy metadata; historical SQLite indexes remain readable.
    sdk_include: str | None = None
    dependency_of: list[str] = field(default_factory=list)
    required_dependency_ids: list[str] = field(default_factory=list)

    @property
    def location_ref(self) -> str:
        return f"{self.source_path}:L{self.start_line}-L{self.end_line}"


def build_lexical_sqlite_index(
    rag_dir: Path = DEFAULT_RAG_DIR,
    db_path: Path = DEFAULT_SQLITE_PATH,
) -> dict[str, Any]:
    """Build the SQLite FTS5 and exact-symbol index from ``chunks.jsonl`` and ``symbols.jsonl``."""
    t0 = time.perf_counter()
    chunks_path = rag_dir / "chunks.jsonl"
    symbols_path = rag_dir / "symbols.jsonl"
    if not chunks_path.is_file() or not symbols_path.is_file():
        raise FileNotFoundError(f"Missing {chunks_path} or {symbols_path}; run flipperdev-chunk first.")

    chunks = [
        KnowledgeChunk.model_validate_json(line)
        for line in chunks_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    symbols = [
        SymbolResolutionLink.model_validate_json(line)
        for line in symbols_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not chunks:
        raise ValueError(f"No chunks found in {chunks_path}.")

    pin = load_firmware_pin()
    cfilter = load_corpus_filter()
    ofw_pin = getattr(pin, "ofw", None) or getattr(pin, "official_firmware_docs", None)
    if ofw_pin is None:
        raise ValueError("Firmware pin is missing OFW configuration.")
    allowed_backfill = set(getattr(ofw_pin, "backfill_files", None) or cfilter.ofw.expected_backfill or [])

    digest_hasher = hashlib.sha256()
    for ch in chunks:
        if ch.repo_key == "momentum":
            if ch.git_commit != pin.momentum.git_commit or ch.is_ofw_backfill:
                raise ValueError(
                    f"Chunk {ch.chunk_id!r} has unapproved momentum commit/flag ({ch.git_commit!r}, is_ofw={ch.is_ofw_backfill})."
                )
        elif ch.repo_key in ("ofw", "official_firmware_docs"):
            if ch.git_commit != ofw_pin.git_commit or not ch.is_ofw_backfill or ch.source_path not in allowed_backfill:
                raise ValueError(
                    f"Chunk {ch.chunk_id!r} has unapproved OFW commit/path ({ch.git_commit!r}, path={ch.source_path!r})."
                )
        else:
            raise ValueError(f"Chunk {ch.chunk_id!r} has unapproved repo_key={ch.repo_key!r}.")
        digest_hasher.update(ch.chunk_id.encode("utf-8") + b":" + ch.git_blob_sha.encode("utf-8") + b"\n")

    chunks_digest = digest_hasher.hexdigest()
    sdk_api_version = str(pin.momentum.api_version or "87.1")
    summary_path = rag_dir / "chunker_summary.json"
    if summary_path.is_file():
        summary_data = json.loads(summary_path.read_text(encoding="utf-8"))
        if "chunks_digest" in summary_data and summary_data["chunks_digest"] != chunks_digest:
            raise ValueError(
                f"chunks.jsonl digest ({chunks_digest}) does not match chunker_summary.json ({summary_data['chunks_digest']})."
            )
        if "api_version" in summary_data:
            if pin.momentum.api_version and str(summary_data["api_version"]) != str(pin.momentum.api_version):
                raise ValueError(
                    f"chunker_summary.json api_version ({summary_data['api_version']!r}) != pinned {pin.momentum.api_version!r}."
                )
            sdk_api_version = str(summary_data["api_version"])

    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    con = sqlite3.connect(str(db_path))
    try:
        con.execute("PRAGMA journal_mode = WAL")
        con.execute("PRAGMA synchronous = NORMAL")

        con.executescript(
            """
            CREATE TABLE meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE chunks (
                chunk_id TEXT PRIMARY KEY,
                record_id TEXT NOT NULL,
                source_repo TEXT NOT NULL,
                repo_key TEXT NOT NULL,
                source_path TEXT NOT NULL,
                source_basename TEXT NOT NULL,
                source_url TEXT NOT NULL,
                git_commit TEXT NOT NULL,
                git_blob_sha TEXT NOT NULL,
                firmware_flavor TEXT NOT NULL,
                is_ofw_backfill INTEGER NOT NULL,
                bucket TEXT NOT NULL,
                source_type TEXT NOT NULL,
                language TEXT NOT NULL,
                license TEXT NOT NULL,
                chunk_kind TEXT NOT NULL,
                start_line INTEGER NOT NULL,
                end_line INTEGER NOT NULL,
                primary_symbol TEXT,
                defined_symbols_json TEXT NOT NULL,
                referenced_symbols_json TEXT NOT NULL,
                includes_json TEXT NOT NULL,
                furi_records_json TEXT NOT NULL,
                doxygen_comment TEXT,
                signature TEXT,
                content TEXT NOT NULL,
                export_status TEXT NOT NULL,
                header_exported_in_sdk INTEGER NOT NULL,
                resolution_status TEXT NOT NULL,
                declaration_refs_json TEXT NOT NULL,
                implementation_refs_json TEXT NOT NULL,
                usage_example_refs_json TEXT NOT NULL,
                resolution_evidence_json TEXT NOT NULL
            );

            CREATE INDEX idx_chunks_primary_symbol ON chunks(primary_symbol);
            CREATE INDEX idx_chunks_primary_symbol_lower ON chunks(LOWER(primary_symbol));
            CREATE INDEX idx_chunks_source_path ON chunks(source_path);
            CREATE INDEX idx_chunks_source_basename ON chunks(LOWER(source_basename));
            CREATE INDEX idx_chunks_bucket_type ON chunks(bucket, source_type);
            CREATE INDEX idx_chunks_export_status ON chunks(export_status);

            CREATE TABLE chunk_defined_symbols (
                symbol TEXT NOT NULL,
                symbol_lower TEXT NOT NULL,
                chunk_id TEXT NOT NULL,
                is_primary INTEGER NOT NULL,
                chunk_kind TEXT NOT NULL,
                source_type TEXT NOT NULL,
                export_status TEXT NOT NULL,
                header_exported_in_sdk INTEGER NOT NULL
            );

            CREATE INDEX idx_cds_symbol ON chunk_defined_symbols(symbol);
            CREATE INDEX idx_cds_symbol_lower ON chunk_defined_symbols(symbol_lower);

            CREATE TABLE symbol_links (
                symbol_name TEXT PRIMARY KEY,
                symbol_lower TEXT NOT NULL,
                symbol_kind TEXT NOT NULL,
                export_status TEXT NOT NULL,
                export_header_in_table INTEGER NOT NULL,
                api_signature_in_table TEXT,
                declaration_refs_json TEXT NOT NULL,
                implementation_refs_json TEXT NOT NULL,
                usage_example_refs_json TEXT NOT NULL,
                total_usage_count INTEGER NOT NULL,
                resolution_status TEXT NOT NULL,
                resolution_evidence_json TEXT NOT NULL
            );

            CREATE INDEX idx_symbol_links_lower ON symbol_links(symbol_lower);

            CREATE VIRTUAL TABLE chunks_fts USING fts5(
                chunk_id UNINDEXED,
                primary_symbol,
                defined_symbols,
                signature,
                source_path,
                doxygen_comment,
                content,
                tokenize = "unicode61 tokenchars '_'"
            );
            """
        )

        chunk_rows = []
        cds_rows = []
        fts_rows = []

        for ch in chunks:
            base = posixpath.basename(ch.source_path)
            chunk_rows.append(
                (
                    ch.chunk_id,
                    ch.record_id,
                    ch.source_repo,
                    ch.repo_key,
                    ch.source_path,
                    base,
                    ch.source_url,
                    ch.git_commit,
                    ch.git_blob_sha,
                    ch.firmware_flavor,
                    1 if ch.is_ofw_backfill else 0,
                    ch.bucket,
                    ch.source_type,
                    ch.language,
                    ch.license,
                    ch.chunk_kind.value,
                    ch.start_line,
                    ch.end_line,
                    ch.primary_symbol,
                    json.dumps(ch.defined_symbols),
                    json.dumps(ch.referenced_symbols),
                    json.dumps(ch.includes),
                    json.dumps(ch.furi_records_used),
                    ch.doxygen_comment,
                    ch.signature,
                    ch.content,
                    ch.export_status.value,
                    1 if ch.header_exported_in_sdk else 0,
                    ch.resolution_status.value,
                    json.dumps(ch.declaration_refs),
                    json.dumps(ch.implementation_refs),
                    json.dumps(ch.usage_example_refs),
                    json.dumps(ch.resolution_evidence),
                )
            )
            seen_syms: set[str] = set()
            if ch.primary_symbol:
                seen_syms.add(ch.primary_symbol)
                cds_rows.append(
                    (
                        ch.primary_symbol,
                        ch.primary_symbol.lower(),
                        ch.chunk_id,
                        1,
                        ch.chunk_kind.value,
                        ch.source_type,
                        ch.export_status.value,
                        1 if ch.header_exported_in_sdk else 0,
                    )
                )
            for s in ch.defined_symbols:
                if s not in seen_syms:
                    seen_syms.add(s)
                    cds_rows.append(
                        (
                            s,
                            s.lower(),
                            ch.chunk_id,
                            0,
                            ch.chunk_kind.value,
                            ch.source_type,
                            ch.export_status.value,
                            1 if ch.header_exported_in_sdk else 0,
                        )
                    )
            # Also split snake_case and CamelCase identifiers into space-separated words in FTS fields
            # so natural-language queries ("timer alloc", "view dispatcher") match `furi_timer_alloc`
            # and `ViewDispatcher` even though `_` is a tokenchar for exact C symbol matching.
            primary_expanded = _expand_identifier_tokens(ch.primary_symbol or "")
            defined_expanded = " ".join(_expand_identifier_tokens(s) for s in ch.defined_symbols)
            path_expanded = ch.source_path.replace("/", " ").replace(".", " ") + " " + _expand_identifier_tokens(base)

            fts_rows.append(
                (
                    ch.chunk_id,
                    primary_expanded,
                    defined_expanded,
                    ch.signature or "",
                    path_expanded,
                    ch.doxygen_comment or "",
                    ch.content,
                )
            )

        con.executemany(
            """
            INSERT INTO chunks VALUES (
                ?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?
            )
            """,
            chunk_rows,
        )
        con.executemany("INSERT INTO chunk_defined_symbols VALUES (?,?,?,?,?,?,?,?)", cds_rows)
        con.executemany("INSERT INTO chunks_fts VALUES (?,?,?,?,?,?,?)", fts_rows)

        sym_rows = [
            (
                s.symbol_name,
                s.symbol_name.lower(),
                s.symbol_kind,
                s.export_status.value,
                1 if s.export_header_in_table else 0,
                s.api_signature_in_table,
                json.dumps(s.declaration_refs),
                json.dumps(s.implementation_refs),
                json.dumps(s.usage_example_refs),
                s.total_usage_count,
                s.resolution_status.value,
                json.dumps(s.resolution_evidence),
            )
            for s in symbols
        ]
        con.executemany("INSERT INTO symbol_links VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", sym_rows)
        meta_rows = [
            ("pin_version", str(pin.pin_version)),
            ("momentum_commit", pin.momentum.git_commit),
            ("ofw_commit", ofw_pin.git_commit),
            ("sdk_api_version", sdk_api_version),
            ("chunks_digest", chunks_digest),
        ]
        con.executemany("INSERT INTO meta VALUES (?,?)", meta_rows)
        con.commit()
    finally:
        con.close()

    elapsed_s = time.perf_counter() - t0
    return {
        "db_path": str(db_path),
        "pin_version": pin.pin_version,
        "momentum_commit": pin.momentum.git_commit,
        "ofw_commit": ofw_pin.git_commit,
        "sdk_api_version": sdk_api_version,
        "chunks_digest": chunks_digest,
        "indexed_chunks": len(chunks),
        "indexed_symbol_defs": len(cds_rows),
        "indexed_symbol_links": len(symbols),
        "db_size_bytes": db_path.stat().st_size,
        "build_seconds": round(elapsed_s, 3),
    }


build_lexical_index = build_lexical_sqlite_index


def validate_sqlite_index_against_pin(con: sqlite3.Connection, db_path: Path | None = None) -> dict[str, str]:
    """Verify that the opened SQLite index matches the active firmware pin and revision metadata."""
    pin = load_firmware_pin()
    ofw_pin = getattr(pin, "ofw", None) or getattr(pin, "official_firmware_docs", None)
    if ofw_pin is None:
        raise ValueError("Firmware pin is missing OFW configuration.")

    try:
        rows = con.execute("SELECT key, value FROM meta").fetchall()
    except sqlite3.OperationalError as exc:
        raise ValueError("SQLite lexical index is missing required 'meta' table (stale or unverified index).") from exc

    meta = {str(r[0]): str(r[1]) for r in rows}
    required_keys = {"pin_version", "momentum_commit", "ofw_commit", "sdk_api_version", "chunks_digest"}
    missing = required_keys - set(meta)
    if missing:
        raise ValueError(f"SQLite lexical index 'meta' table is missing required keys: {sorted(missing)}")

    if int(meta["pin_version"]) != pin.pin_version:
        raise ValueError(
            f"SQLite index pin_version={meta['pin_version']} does not match active pin_version={pin.pin_version}."
        )
    if meta["momentum_commit"] != pin.momentum.git_commit:
        raise ValueError(
            f"SQLite index momentum_commit={meta['momentum_commit']!r} does not match pinned {pin.momentum.git_commit!r}."
        )
    if meta["ofw_commit"] != ofw_pin.git_commit:
        raise ValueError(
            f"SQLite index ofw_commit={meta['ofw_commit']!r} does not match pinned {ofw_pin.git_commit!r}."
        )
    if pin.momentum.api_version and meta["sdk_api_version"] != str(pin.momentum.api_version):
        raise ValueError(
            f"SQLite index sdk_api_version={meta['sdk_api_version']!r} does not match pinned {pin.momentum.api_version!r}."
        )

    if db_path is not None:
        summary_path = db_path.parent / "chunker_summary.json"
        if summary_path.is_file():
            summary_data = json.loads(summary_path.read_text(encoding="utf-8"))
            if "chunks_digest" in summary_data and summary_data["chunks_digest"] != meta["chunks_digest"]:
                raise ValueError(
                    f"SQLite index chunks_digest={meta['chunks_digest']!r} does not match chunker_summary.json ({summary_data['chunks_digest']!r})."
                )

    approved_pairs = {
        ("momentum", pin.momentum.git_commit),
        ("ofw", ofw_pin.git_commit),
        ("official_firmware_docs", ofw_pin.git_commit),
    }
    for r in con.execute("SELECT DISTINCT repo_key, git_commit FROM chunks"):
        pair = (str(r[0]), str(r[1]))
        if pair not in approved_pairs:
            raise ValueError(f"SQLite index contains unapproved chunk revision: repo_key={pair[0]!r}, git_commit={pair[1]!r}")

    return meta


def _expand_identifier_tokens(ident: str) -> str:
    """Return both the raw identifier and its snake_case / CamelCase sub-tokens."""
    if not ident:
        return ""
    camel_split = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", ident)
    snake_split = camel_split.replace("_", " ").replace("-", " ")
    return f"{ident} {snake_split}".strip()


def extract_query_tokens(query: str) -> tuple[list[str], list[str]]:
    """Return ``(candidate_symbols_or_filenames, content_keywords)``."""
    raw_tokens = _TOKEN_RE.findall(query)
    # Also capture explicit header filenames like `furi_hal_subghz.h` or `application.fam`
    header_names = re.findall(r"\b([A-Za-z0-9_]+\.(?:h|hpp|c|cpp|fam|js|md))\b", query)

    candidate_symbols: list[str] = list(header_names)
    keywords: list[str] = []

    for tok in raw_tokens:
        # C identifier shapes: contains underscore, or CamelCase, or ALL_CAPS >= 4 chars
        is_c_symbol_shape = (
            "_" in tok
            or (any(c.isupper() for c in tok[1:]) and any(c.islower() for c in tok))
            or (tok.isupper() and len(tok) >= 4)
        )
        if is_c_symbol_shape and tok not in candidate_symbols:
            candidate_symbols.append(tok)

        low = tok.lower()
        if low not in _QUERY_STOPWORDS and len(low) >= 2:
            if low not in keywords:
                keywords.append(low)
            # Also add split components of snake_case or CamelCase query tokens
            for sub in re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", tok).replace("_", " ").lower().split():
                if sub not in _QUERY_STOPWORDS and len(sub) >= 2 and sub not in keywords:
                    keywords.append(sub)

    return candidate_symbols, keywords


class LexicalRetriever:
    """Deterministic SQLite exact-symbol and BM25 retriever."""

    def __init__(self, db_path: Path = DEFAULT_SQLITE_PATH):
        if not db_path.is_file():
            raise FileNotFoundError(f"SQLite lexical index not found at {db_path}; run flipperdev-lexical-index first.")
        self.db_path = db_path
        self._conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        try:
            self.meta = validate_sqlite_index_against_pin(self._conn, self.db_path)
        except Exception:
            self._conn.close()
            raise

    def close(self) -> None:
        self._conn.close()

    def lookup_symbol_link(self, symbol_name: str) -> SymbolResolutionLink | None:
        row = self._conn.execute(
            "SELECT * FROM symbol_links WHERE symbol_name = ? OR symbol_lower = ? ORDER BY symbol_name = ? DESC LIMIT 1",
            (symbol_name, symbol_name.lower(), symbol_name),
        ).fetchone()
        if row is None:
            return None
        return SymbolResolutionLink(
            symbol_name=row["symbol_name"],
            symbol_kind=row["symbol_kind"],
            export_status=ExportStatus(row["export_status"]),
            export_header_in_table=bool(row["export_header_in_table"]),
            api_signature_in_table=row["api_signature_in_table"],
            declaration_refs=json.loads(row["declaration_refs_json"]),
            implementation_refs=json.loads(row["implementation_refs_json"]),
            usage_example_refs=json.loads(row["usage_example_refs_json"]),
            total_usage_count=row["total_usage_count"],
            resolution_status=ResolutionStatus(row["resolution_status"]),
            resolution_evidence=json.loads(row["resolution_evidence_json"]),
        )

    def _row_to_hit(
        self,
        row: sqlite3.Row,
        score: float,
        rank: int,
        channel: str,
        breakdown: dict[str, float],
    ) -> RetrievedHit:
        return RetrievedHit(
            chunk_id=row["chunk_id"],
            score=round(score, 6),
            rank=rank,
            retrieval_channel=channel,
            source_path=row["source_path"],
            repo_key=row["repo_key"],
            git_commit=row["git_commit"],
            firmware_flavor=row["firmware_flavor"],
            is_ofw_backfill=bool(row["is_ofw_backfill"]),
            bucket=row["bucket"],
            source_type=row["source_type"],
            chunk_kind=row["chunk_kind"],
            start_line=row["start_line"],
            end_line=row["end_line"],
            primary_symbol=row["primary_symbol"],
            defined_symbols=json.loads(row["defined_symbols_json"]),
            signature=row["signature"],
            doxygen_comment=row["doxygen_comment"],
            export_status=row["export_status"],
            header_exported_in_sdk=bool(row["header_exported_in_sdk"]),
            resolution_status=row["resolution_status"],
            declaration_refs=json.loads(row["declaration_refs_json"]),
            implementation_refs=json.loads(row["implementation_refs_json"]),
            usage_example_refs=json.loads(row["usage_example_refs_json"]),
            content=row["content"],
            score_breakdown=breakdown,
        )

    def _exact_candidates(
        self,
        query: str,
        bucket_filter: str | None = None,
        require_exported: bool = False,
        limit: int = 30,
    ) -> dict[str, tuple[sqlite3.Row, float]]:
        """Find chunks matching exact symbol names, enum constants, or header basenames in the query."""
        cand_syms, keywords = extract_query_tokens(query)
        probe_terms = list(dict.fromkeys([*cand_syms, *keywords]))
        if not probe_terms:
            return {}

        results: dict[str, tuple[sqlite3.Row, float]] = {}

        # 1. Check exact symbol matches in `chunk_defined_symbols`
        placeholders = ",".join("?" for _ in probe_terms)
        lower_terms = [t.lower() for t in probe_terms]
        sql = f"""
            SELECT c.*, cds.is_primary, cds.symbol AS matched_sym
            FROM chunk_defined_symbols cds
            JOIN chunks c ON c.chunk_id = cds.chunk_id
            WHERE cds.symbol_lower IN ({placeholders})
        """
        params: list[Any] = list(lower_terms)
        if bucket_filter:
            sql += " AND c.bucket = ?"
            params.append(bucket_filter)
        if require_exported:
            sql += f" AND {SDK_EXPORT_COMPATIBLE_SQL}"

        for row in self._conn.execute(sql, params):
            cid = row["chunk_id"]
            matched = row["matched_sym"]
            exact_case = matched in probe_terms
            base_score = 20.0 if exact_case else 12.0
            if row["is_primary"]:
                base_score += 5.0
            # Prefer authoritative declarations in Bucket B headers for API lookups
            if row["source_type"] == "api_header":
                base_score += 6.0
            elif row["chunk_kind"] in ("c_function_decl", "c_type_def"):
                base_score += 3.5
            if row["export_status"] == ExportStatus.EXPORTED.value:
                base_score += 4.0
            elif row["export_status"] == ExportStatus.EXPLICITLY_PRIVATE.value:
                base_score -= 2.0
            elif row["header_exported_in_sdk"]:
                base_score += 2.0

            prev = results.get(cid)
            if prev is None or base_score > prev[1]:
                results[cid] = (row, base_score)

        # 2. Check exact header/source filename matches (e.g. `furi_hal_subghz.h`)
        file_terms = [t.lower() for t in probe_terms if "." in t or "_" in t]
        if file_terms:
            stem_terms = [f"{t}.h" for t in file_terms if "." not in t]
            all_f_terms = file_terms + stem_terms
            all_f_ph = ",".join("?" for _ in all_f_terms)
            fsql = f"SELECT c.* FROM chunks c WHERE LOWER(c.source_basename) IN ({all_f_ph})"
            fparams: list[Any] = list(all_f_terms)
            if bucket_filter:
                fsql += " AND c.bucket = ?"
                fparams.append(bucket_filter)
            if require_exported:
                fsql += f" AND {SDK_EXPORT_COMPATIBLE_SQL}"
            for row in self._conn.execute(fsql + f" LIMIT {limit}", fparams):
                cid = row["chunk_id"]
                fscore = 14.0 if row["source_basename"].lower() in file_terms else 9.0
                if row["chunk_kind"] in ("c_function_decl", "c_type_def", "c_header_overview"):
                    fscore += 2.0
                if cid in results:
                    results[cid] = (results[cid][0], results[cid][1] + fscore * 0.5)
                else:
                    results[cid] = (row, fscore)

        return results

    _search_exact = _exact_candidates

    def _bm25_candidates(
        self,
        query: str,
        bucket_filter: str | None = None,
        require_exported: bool = False,
        limit: int = 50,
    ) -> dict[str, tuple[sqlite3.Row, float]]:
        cand_syms, keywords = extract_query_tokens(query)
        all_terms = list(dict.fromkeys([*(s.replace(".", " ") for s in cand_syms), *keywords]))
        safe_terms = [re.sub(r"[^A-Za-z0-9_]", "", t) for t in all_terms]
        safe_terms = [t for t in safe_terms if len(t) >= 2]
        if not safe_terms:
            return {}

        # Use OR query across sanitized terms; SQLite FTS5 bm25() naturally ranks documents
        # matching more query terms (and rarer query terms) much higher.
        fts_expr = " OR ".join(f'"{t}"' for t in safe_terms[:16])
        sql = """
            SELECT c.*,
                   -bm25(chunks_fts, 0.0, 10.0, 8.0, 5.0, 4.0, 3.0, 1.0) AS bm25_score
            FROM chunks_fts
            JOIN chunks c ON c.chunk_id = chunks_fts.chunk_id
            WHERE chunks_fts MATCH ?
        """
        params: list[Any] = [fts_expr]
        if bucket_filter:
            sql += " AND c.bucket = ?"
            params.append(bucket_filter)
        if require_exported:
            sql += f" AND {SDK_EXPORT_COMPATIBLE_SQL}"
        sql += " ORDER BY bm25_score DESC LIMIT ?"
        params.append(limit)

        out: dict[str, tuple[sqlite3.Row, float]] = {}
        for row in self._conn.execute(sql, params):
            out[row["chunk_id"]] = (row, float(row["bm25_score"]))
        return out

    _search_bm25 = _bm25_candidates

    def search(
        self,
        query: str,
        top_k: int = 10,
        mode: str = "lexical_plus_exact",
        bucket_filter: str | None = None,
        require_exported: bool = False,
    ) -> list[RetrievedHit]:
        """Execute deterministic retrieval in ``exact``, ``bm25``, or ``lexical_plus_exact`` mode."""
        if mode == "exact":
            exact_map = self._exact_candidates(query, bucket_filter, require_exported, limit=top_k * 3)
            ranked = sorted(
                exact_map.values(),
                key=lambda item: (-item[1], item[0]["source_path"], item[0]["start_line"]),
            )[:top_k]
            return [
                self._row_to_hit(row, score, idx + 1, "exact_symbol", {"exact": round(score, 4)})
                for idx, (row, score) in enumerate(ranked)
            ]

        if mode == "bm25":
            bm25_map = self._bm25_candidates(query, bucket_filter, require_exported, limit=top_k * 3)
            ranked = sorted(
                bm25_map.values(),
                key=lambda item: (-item[1], item[0]["source_path"], item[0]["start_line"]),
            )[:top_k]
            return [
                self._row_to_hit(row, score, idx + 1, "bm25", {"bm25": round(score, 4)})
                for idx, (row, score) in enumerate(ranked)
            ]

        if mode != "lexical_plus_exact":
            raise ValueError(f"Unsupported lexical search mode: {mode!r}")

        exact_map = self._exact_candidates(query, bucket_filter, require_exported, limit=50)
        bm25_map = self._bm25_candidates(query, bucket_filter, require_exported, limit=60)

        all_ids = set(exact_map) | set(bm25_map)
        combined: list[tuple[sqlite3.Row, float, dict[str, float]]] = []

        for cid in all_ids:
            row = exact_map[cid][0] if cid in exact_map else bm25_map[cid][0]
            ex_score = exact_map[cid][1] if cid in exact_map else 0.0
            bm_score = bm25_map[cid][1] if cid in bm25_map else 0.0

            compat_boost = 0.0
            if row["export_status"] == ExportStatus.EXPORTED.value:
                compat_boost += 3.0
            elif row["export_status"] == ExportStatus.EXPLICITLY_PRIVATE.value:
                compat_boost -= 2.0
            elif row["header_exported_in_sdk"]:
                compat_boost += 1.5

            total = ex_score + bm_score + compat_boost
            combined.append(
                (
                    row,
                    total,
                    {
                        "exact": round(ex_score, 4),
                        "bm25": round(bm_score, 4),
                        "compat_boost": round(compat_boost, 4),
                    },
                )
            )

        combined.sort(key=lambda item: (-item[1], item[0]["source_path"], item[0]["start_line"]))
        return [
            self._row_to_hit(row, total, idx + 1, "lexical_plus_exact", bdown)
            for idx, (row, total, bdown) in enumerate(combined[:top_k])
        ]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build and smoke-test the SQLite FTS5 + exact-symbol index.")
    ap.add_argument("--rag-dir", type=Path, default=DEFAULT_RAG_DIR)
    ap.add_argument("--db-path", type=Path, default=DEFAULT_SQLITE_PATH)
    ap.add_argument("--query", type=str, default=None)
    args = ap.parse_args(argv)

    if not args.db_path.is_file() or args.query is None:
        stats = build_lexical_sqlite_index(rag_dir=args.rag_dir, db_path=args.db_path)
        print(json.dumps(stats, indent=2))

    if args.query:
        ret = LexicalRetriever(args.db_path)
        hits = ret.search(args.query, top_k=5)
        for h in hits:
            print(f"[{h.rank}] {h.score:.2f} {h.location_ref} ({h.chunk_kind}, export={h.export_status}) sym={h.primary_symbol}")
        ret.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
