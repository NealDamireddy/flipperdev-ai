"""Stage 1 Structural Chunker & Stage 2 Evidence-Backed Symbol Resolver (Milestone 2).

Follows the two-stage design principle:
1. **Stage 1 (Structural Extraction)**:
   - Uses ``tree-sitter-c`` (including descending through ``#ifdef __cplusplus`` / ``extern "C"``
     wrappers while preserving conditional compilation guards) to extract C functions, declarations,
     typedefs/structs/enums, macro groups, Doxygen comments, ``#include`` directives, and exact
     1-based line ranges.
   - Extracts ``application.fam`` manifests, Markdown sections, JavaScript/TypeScript modules,
     and the ``api_symbols.csv`` compatibility table.
   - Explicitly records any structural parse errors rather than hiding them.
2. **Stage 2 (Symbol Resolution & API Export Compatibility)**:
   - Parses ``targets/f7/api_symbols.csv`` into an authoritative export table (`ExportStatus.EXPORTED`,
     `EXPLICITLY_PRIVATE`, `NOT_IN_SYMBOL_TABLE`), stored separately from declaration existence.
   - Links declarations, implementations, and application usage examples using explicit evidence
     (`exact_symbol_match`, `header_stem_match`, `include_dependency_match`).
   - Keeps unresolved or ambiguous relationships explicitly marked (`ResolutionStatus.UNRESOLVED` /
     `RESOLVED_AMBIGUOUS`) rather than guessing.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import posixpath
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import tree_sitter
import tree_sitter_c

from flipperdev.config import PROJECT_ROOT, load_firmware_pin
from flipperdev.data_pipeline.audit_and_extract import (
    DEFAULT_OUT_DIR as CORPUS_DIR,
    CorpusRecord,
    read_blobs,
)
from flipperdev.data_pipeline.fam_parser import parse_fam_source
from flipperdev.rag.schemas import (
    ApiSymbolEntry,
    ChunkKind,
    ExportStatus,
    KnowledgeChunk,
    ResolutionStatus,
    SymbolResolutionLink,
)

DEFAULT_RAG_DIR = PROJECT_ROOT / "data" / "rag"
_C_LANGUAGE = tree_sitter.Language(tree_sitter_c.language())
_C_PARSER = tree_sitter.Parser(_C_LANGUAGE)

_INCLUDE_RE = re.compile(r'^\s*#\s*include\s+[<"]([^>"]+)[>"]', re.MULTILINE)
_FURI_RECORD_RE = re.compile(r"\b(RECORD_[A-Z0-9_]+)\b")
_C_IDENT_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]{2,})\b")
_MD_HEADING_RE = re.compile(r"^(#{1,3})\s+(.+?)\s*$", re.MULTILINE)

# Common C keywords and primitive types excluded from symbol call-site tracking
_C_STOPWORDS = frozenset(
    {
        "auto", "bool", "break", "case", "char", "const", "continue", "default", "do",
        "double", "else", "enum", "extern", "false", "float", "for", "goto", "if",
        "inline", "int", "int8_t", "int16_t", "int32_t", "int64_t", "long", "NULL",
        "register", "restrict", "return", "short", "signed", "sizeof", "size_t",
        "ssize_t", "static", "struct", "switch", "true", "typedef", "uint8_t",
        "uint16_t", "uint32_t", "uint64_t", "union", "unsigned", "void", "volatile",
        "while", "UNUSED", "furi_check", "furi_assert", "furi_crash", "TAG",
    }
)


# ---------------------------------------------------------------------------
# API Symbol Compatibility Table Parser (targets/f7/api_symbols.csv)
# ---------------------------------------------------------------------------


@dataclass
class ApiCompatibilityTable:
    api_version: str
    symbols: dict[str, ApiSymbolEntry]
    exported_headers: set[str]
    private_headers: set[str]

    def get_symbol_status(self, name: str | None) -> ExportStatus:
        if not name or name not in self.symbols:
            return ExportStatus.NOT_IN_SYMBOL_TABLE
        return self.symbols[name].status

    def is_header_exported(self, path: str) -> bool:
        if path in self.exported_headers:
            return True
        # Public headers in furi/ and targets/furi_hal_include/ are re-exported
        base = posixpath.basename(path)
        return any(posixpath.basename(h) == base for h in self.exported_headers)


def parse_api_symbols_csv(csv_text: str) -> ApiCompatibilityTable:
    api_version = "unknown"
    symbols: dict[str, ApiSymbolEntry] = {}
    exported_headers: set[str] = set()
    private_headers: set[str] = set()

    reader = csv.DictReader(io.StringIO(csv_text))
    for row in reader:
        entry = (row.get("entry") or "").strip()
        status_raw = (row.get("status") or "").strip()
        name = (row.get("name") or "").strip()
        typ = (row.get("type") or "").strip()
        params = (row.get("params") or "").strip()
        if not entry or not name:
            continue
        status = ExportStatus.EXPORTED if status_raw == "+" else ExportStatus.EXPLICITLY_PRIVATE
        if entry == "Version":
            api_version = name
        elif entry == "Header":
            if status is ExportStatus.EXPORTED:
                exported_headers.add(name)
            else:
                private_headers.add(name)
        elif entry in ("Function", "Variable"):
            symbols[name] = ApiSymbolEntry(
                entry_kind=entry,
                status=status,
                name=name,
                return_or_var_type=typ,
                params=params,
                api_version=api_version,
            )
    return ApiCompatibilityTable(
        api_version=api_version,
        symbols=symbols,
        exported_headers=exported_headers,
        private_headers=private_headers,
    )


# ---------------------------------------------------------------------------
# Stage 1: Tree-Sitter C Structural Extraction
# ---------------------------------------------------------------------------


def _node_text(code: bytes, node: tree_sitter.Node) -> str:
    return code[node.start_byte : node.end_byte].decode("utf-8", errors="replace")


def _extract_declarator_identifier(code: bytes, node: tree_sitter.Node | None) -> str | None:
    """Recursively unwrap pointer/function/array/parenthesized declarators to find the identifier."""
    if node is None:
        return None
    if node.type in ("identifier", "field_identifier", "type_identifier"):
        return _node_text(code, node)
    if node.type == "function_declarator":
        return _extract_declarator_identifier(code, node.child_by_field_name("declarator"))
    if node.type in ("pointer_declarator", "array_declarator", "parenthesized_declarator", "init_declarator"):
        inner = node.child_by_field_name("declarator")
        if inner is not None:
            return _extract_declarator_identifier(code, inner)
    for child in node.children:
        if child.type in (
            "identifier",
            "type_identifier",
            "function_declarator",
            "pointer_declarator",
            "array_declarator",
            "parenthesized_declarator",
        ):
            found = _extract_declarator_identifier(code, child)
            if found:
                return found
    return None


def _has_function_declarator(node: tree_sitter.Node) -> bool:
    if node.type == "function_declarator":
        return True
    return any(_has_function_declarator(c) for c in node.children)


def _extract_enum_constants(code: bytes, node: tree_sitter.Node) -> list[str]:
    names: list[str] = []
    for child in node.children:
        if child.type == "enumerator":
            name_node = child.child_by_field_name("name")
            if name_node is not None:
                names.append(_node_text(code, name_node))
        else:
            names.extend(_extract_enum_constants(code, child))
    return names


def _extract_type_symbols(code: bytes, node: tree_sitter.Node) -> tuple[str | None, list[str]]:
    """Extract primary type name and auxiliary symbols (e.g. enum constants) from a type/struct/enum node."""
    defined: list[str] = []
    primary: str | None = None

    if node.type == "type_definition":
        decl = node.child_by_field_name("declarator")
        primary = _extract_declarator_identifier(code, decl)
        if primary:
            defined.append(primary)
        type_node = node.child_by_field_name("type")
        if type_node is not None:
            tag_name = type_node.child_by_field_name("name")
            if tag_name is not None:
                tag = _node_text(code, tag_name)
                if tag not in defined:
                    defined.append(tag)
            if type_node.type == "enum_specifier":
                for c_name in _extract_enum_constants(code, type_node):
                    if c_name not in defined:
                        defined.append(c_name)
    elif node.type in ("struct_specifier", "union_specifier", "enum_specifier"):
        tag_name = node.child_by_field_name("name")
        if tag_name is not None:
            primary = _node_text(code, tag_name)
            defined.append(primary)
        if node.type == "enum_specifier":
            for c_name in _extract_enum_constants(code, node):
                if c_name not in defined:
                    defined.append(c_name)
        if primary is None and defined:
            primary = defined[0]

    return primary, defined


def _extract_referenced_identifiers(text: str, defined: Iterable[str]) -> list[str]:
    defined_set = set(defined)
    seen: list[str] = []
    seen_set: set[str] = set()
    for m in _C_IDENT_RE.finditer(text):
        ident = m.group(1)
        if ident in _C_STOPWORDS or ident in defined_set or ident in seen_set:
            continue
        if ident.isupper() and len(ident) < 5:
            continue
        seen.append(ident)
        seen_set.add(ident)
    return seen[:60]


@dataclass
class _RawCItem:
    kind: ChunkKind
    start_line: int
    end_line: int
    start_byte: int
    end_byte: int
    primary_symbol: str | None
    defined_symbols: list[str]
    doxygen_comment: str | None
    signature: str | None
    guards: list[str]


def _collect_c_items(
    code: bytes,
    container: tree_sitter.Node,
    guards: list[str],
    out: list[_RawCItem],
) -> None:
    """Walk container children, descending into ``#ifdef`` / ``extern "C"`` blocks while tracking guards."""
    pending_comment: tree_sitter.Node | None = None

    for child in container.children:
        ctype = child.type

        if ctype == "comment":
            text = _node_text(code, child).strip()
            if text.startswith(("/**", "/*!", "///")):
                if pending_comment is not None and child.start_point[0] <= pending_comment.end_point[0] + 2:
                    # Merge adjacent doc comment lines
                    pass
                else:
                    pending_comment = child
            continue

        # Descend through preprocessor conditional wrappers and extern "C" linkage blocks
        if ctype in ("preproc_ifdef", "preproc_if", "preproc_elif", "preproc_else"):
            cond_text = ""
            if ctype == "preproc_ifdef":
                name_node = child.child_by_field_name("name")
                cond_text = _node_text(code, name_node) if name_node else ""
            elif ctype in ("preproc_if", "preproc_elif"):
                cond_node = child.child_by_field_name("condition")
                cond_text = _node_text(code, cond_node).strip() if cond_node else ""
            else:
                cond_text = "else"

            next_guards = guards if cond_text == "__cplusplus" else [*guards, f"{ctype}:{cond_text}"]
            _collect_c_items(code, child, next_guards, out)
            pending_comment = None
            continue

        if ctype in ("linkage_specification", "declaration_list"):
            _collect_c_items(code, child, guards, out)
            pending_comment = None
            continue

        # Attach preceding Doxygen comment if within 2 lines
        doc_text: str | None = None
        start_line = child.start_point[0] + 1
        start_byte = child.start_byte
        if pending_comment is not None and (child.start_point[0] - pending_comment.end_point[0]) <= 2:
            doc_text = _node_text(code, pending_comment).strip()
            start_line = pending_comment.start_point[0] + 1
            start_byte = pending_comment.start_byte

        end_line = child.end_point[0] + 1
        end_byte = child.end_byte

        if ctype == "function_definition":
            decl = child.child_by_field_name("declarator")
            fn_name = _extract_declarator_identifier(code, decl)
            body = child.child_by_field_name("body")
            sig_end = body.start_byte if body is not None else child.end_byte
            sig = code[child.start_byte : sig_end].decode("utf-8", errors="replace").strip()
            out.append(
                _RawCItem(
                    kind=ChunkKind.C_FUNCTION_DEF,
                    start_line=start_line,
                    end_line=end_line,
                    start_byte=start_byte,
                    end_byte=end_byte,
                    primary_symbol=fn_name,
                    defined_symbols=[fn_name] if fn_name else [],
                    doxygen_comment=doc_text,
                    signature=re.sub(r"\s+", " ", sig),
                    guards=list(guards),
                )
            )
            pending_comment = None

        elif ctype == "declaration":
            decl = child.child_by_field_name("declarator")
            sym = _extract_declarator_identifier(code, decl)
            is_fn_proto = _has_function_declarator(child)
            full_decl = _node_text(code, child).strip()
            out.append(
                _RawCItem(
                    kind=ChunkKind.C_FUNCTION_DECL if is_fn_proto else ChunkKind.C_GLOBAL_VAR,
                    start_line=start_line,
                    end_line=end_line,
                    start_byte=start_byte,
                    end_byte=end_byte,
                    primary_symbol=sym,
                    defined_symbols=[sym] if sym else [],
                    doxygen_comment=doc_text,
                    signature=re.sub(r"\s+", " ", full_decl.rstrip(";")) if is_fn_proto else None,
                    guards=list(guards),
                )
            )
            pending_comment = None

        elif ctype in ("type_definition", "struct_specifier", "union_specifier", "enum_specifier"):
            primary, defined = _extract_type_symbols(code, child)
            if defined or (end_line - start_line >= 1):
                out.append(
                    _RawCItem(
                        kind=ChunkKind.C_TYPE_DEF,
                        start_line=start_line,
                        end_line=end_line,
                        start_byte=start_byte,
                        end_byte=end_byte,
                        primary_symbol=primary,
                        defined_symbols=defined,
                        doxygen_comment=doc_text,
                        signature=f"type {primary}" if primary else None,
                        guards=list(guards),
                    )
                )
            pending_comment = None

        elif ctype in ("preproc_def", "preproc_function_def"):
            name_node = child.child_by_field_name("name")
            mname = _node_text(code, name_node).strip() if name_node else None
            if mname and not mname.endswith(("_H", "_H_", "_HPP", "_I_H")):
                out.append(
                    _RawCItem(
                        kind=ChunkKind.C_MACRO_GROUP,
                        start_line=start_line,
                        end_line=end_line,
                        start_byte=start_byte,
                        end_byte=end_byte,
                        primary_symbol=mname,
                        defined_symbols=[mname],
                        doxygen_comment=doc_text,
                        signature=None,
                        guards=list(guards),
                    )
                )
            pending_comment = None


def _coalesce_small_c_items(items: list[_RawCItem], code: bytes) -> list[_RawCItem]:
    """Merge consecutive 1-line `#define` macros or adjacent forward declarations so chunks stay meaningful."""
    if not items:
        return []
    merged: list[_RawCItem] = []
    for item in items:
        if (
            merged
            and item.kind is ChunkKind.C_MACRO_GROUP
            and merged[-1].kind is ChunkKind.C_MACRO_GROUP
            and (item.start_line - merged[-1].end_line) <= 3
            and (item.end_byte - merged[-1].start_byte) <= 2048
        ):
            prev = merged[-1]
            combined_syms = prev.defined_symbols + [s for s in item.defined_symbols if s not in prev.defined_symbols]
            merged[-1] = _RawCItem(
                kind=ChunkKind.C_MACRO_GROUP,
                start_line=prev.start_line,
                end_line=item.end_line,
                start_byte=prev.start_byte,
                end_byte=item.end_byte,
                primary_symbol=prev.primary_symbol,
                defined_symbols=combined_syms,
                doxygen_comment=prev.doxygen_comment,
                signature=None,
                guards=prev.guards,
            )
        else:
            merged.append(item)
    return merged


def _make_chunk_id(rec: CorpusRecord, kind: ChunkKind, start_line: int, end_line: int, idx: int) -> str:
    slug = re.sub(r"[^A-Za-z0-9_]+", "_", rec.source_path).strip("_")
    return f"{rec.repo_key}_{rec.git_commit[:8]}_{slug}_L{start_line}_{end_line}_{idx:03d}"


def extract_chunks_for_record(rec: CorpusRecord, raw_bytes: bytes) -> tuple[list[KnowledgeChunk], dict[str, int]]:
    """Stage 1: Extract syntax-aligned chunks from a single CorpusRecord."""
    text = raw_bytes.decode("utf-8", errors="replace")
    lines = text.splitlines()
    total_lines = max(len(lines), 1)
    is_ofw_backfill = rec.repo_key == "ofw"
    stats: dict[str, int] = {"parse_error_nodes": 0}

    # 1. C / C++ Headers & Implementation Files
    if rec.language in ("c", "cpp"):
        tree = _C_PARSER.parse(raw_bytes)
        if tree.root_node.has_error:
            stats["parse_error_nodes"] = 1

        includes = _INCLUDE_RE.findall(text)
        raw_items: list[_RawCItem] = []
        _collect_c_items(raw_bytes, tree.root_node, [], raw_items)
        coalesced = _coalesce_small_c_items(raw_items, raw_bytes)

        chunks: list[KnowledgeChunk] = []
        for idx, item in enumerate(coalesced):
            snippet = raw_bytes[item.start_byte : item.end_byte].decode("utf-8", errors="replace").strip()
            if not snippet:
                continue
            furi_recs = sorted(set(_FURI_RECORD_RE.findall(snippet)))
            refs = _extract_referenced_identifiers(snippet, item.defined_symbols)
            chunks.append(
                KnowledgeChunk(
                    chunk_id=_make_chunk_id(rec, item.kind, item.start_line, item.end_line, idx),
                    record_id=rec.record_id,
                    source_repo=rec.source_repo,
                    repo_key=rec.repo_key,
                    source_path=rec.source_path,
                    source_url=rec.source_url,
                    git_commit=rec.git_commit,
                    git_blob_sha=rec.git_blob_sha,
                    firmware_flavor=rec.firmware_flavor,
                    is_ofw_backfill=is_ofw_backfill,
                    bucket=rec.bucket,
                    source_type=rec.source_type,
                    language=rec.language,
                    license=rec.license,
                    chunk_kind=item.kind,
                    start_line=item.start_line,
                    end_line=item.end_line,
                    primary_symbol=item.primary_symbol,
                    defined_symbols=item.defined_symbols,
                    referenced_symbols=refs,
                    includes=includes,
                    furi_records_used=furi_recs,
                    conditional_guards=item.guards,
                    doxygen_comment=item.doxygen_comment,
                    signature=item.signature,
                    content=snippet,
                )
            )

        # Fallback: if a header/source consists purely of include-umbrella or assembly/tables with 0 AST items,
        # emit a file-level overview chunk so 100% of eligible corpus records are represented.
        if not chunks:
            furi_recs = sorted(set(_FURI_RECORD_RE.findall(text)))
            chunks.append(
                KnowledgeChunk(
                    chunk_id=_make_chunk_id(rec, ChunkKind.C_HEADER_OVERVIEW, 1, total_lines, 0),
                    record_id=rec.record_id,
                    source_repo=rec.source_repo,
                    repo_key=rec.repo_key,
                    source_path=rec.source_path,
                    source_url=rec.source_url,
                    git_commit=rec.git_commit,
                    git_blob_sha=rec.git_blob_sha,
                    firmware_flavor=rec.firmware_flavor,
                    is_ofw_backfill=is_ofw_backfill,
                    bucket=rec.bucket,
                    source_type=rec.source_type,
                    language=rec.language,
                    license=rec.license,
                    chunk_kind=ChunkKind.C_HEADER_OVERVIEW if rec.source_path.endswith((".h", ".hpp")) else ChunkKind.C_FILE_FRAGMENT,
                    start_line=1,
                    end_line=total_lines,
                    primary_symbol=posixpath.splitext(posixpath.basename(rec.source_path))[0],
                    defined_symbols=[],
                    referenced_symbols=_extract_referenced_identifiers(text, []),
                    includes=includes,
                    furi_records_used=furi_recs,
                    content=text[:8192],
                )
            )
        return chunks, stats

    # 2. Flipper Application Manifests (application.fam)
    if rec.source_type == "app_manifest":
        apps = parse_fam_source(text, rec.source_path)
        appids = [a.appid for a in apps]
        entry_points = [a.entry_point for a in apps if a.entry_point]
        requires = sorted({req for a in apps for req in a.requires})
        return [
            KnowledgeChunk(
                chunk_id=_make_chunk_id(rec, ChunkKind.APP_MANIFEST, 1, total_lines, 0),
                record_id=rec.record_id,
                source_repo=rec.source_repo,
                repo_key=rec.repo_key,
                source_path=rec.source_path,
                source_url=rec.source_url,
                git_commit=rec.git_commit,
                git_blob_sha=rec.git_blob_sha,
                firmware_flavor=rec.firmware_flavor,
                is_ofw_backfill=is_ofw_backfill,
                bucket=rec.bucket,
                source_type=rec.source_type,
                language=rec.language,
                license=rec.license,
                chunk_kind=ChunkKind.APP_MANIFEST,
                start_line=1,
                end_line=total_lines,
                primary_symbol=appids[0] if appids else None,
                defined_symbols=appids,
                referenced_symbols=entry_points + requires,
                content=text,
            )
        ], stats

    # 3. Markdown Documentation (split by H1/H2/H3 sections with exact line ranges)
    if rec.language == "markdown":
        matches = list(_MD_HEADING_RE.finditer(text))
        if not matches or total_lines <= 80:
            title = matches[0].group(2).strip() if matches else posixpath.basename(rec.source_path)
            return [
                KnowledgeChunk(
                    chunk_id=_make_chunk_id(rec, ChunkKind.MARKDOWN_SECTION, 1, total_lines, 0),
                    record_id=rec.record_id,
                    source_repo=rec.source_repo,
                    repo_key=rec.repo_key,
                    source_path=rec.source_path,
                    source_url=rec.source_url,
                    git_commit=rec.git_commit,
                    git_blob_sha=rec.git_blob_sha,
                    firmware_flavor=rec.firmware_flavor,
                    is_ofw_backfill=is_ofw_backfill,
                    bucket=rec.bucket,
                    source_type=rec.source_type,
                    language=rec.language,
                    license=rec.license,
                    chunk_kind=ChunkKind.MARKDOWN_SECTION,
                    start_line=1,
                    end_line=total_lines,
                    primary_symbol=title,
                    defined_symbols=[],
                    referenced_symbols=_extract_referenced_identifiers(text, []),
                    content=text,
                )
            ], stats

        md_chunks: list[KnowledgeChunk] = []
        for idx, m in enumerate(matches):
            sec_start_byte = m.start() if idx > 0 else 0
            sec_end_byte = matches[idx + 1].start() if (idx + 1) < len(matches) else len(text)
            sec_text = text[sec_start_byte:sec_end_byte].strip()
            if not sec_text:
                continue
            start_ln = text.count("\n", 0, sec_start_byte) + 1
            end_ln = text.count("\n", 0, sec_end_byte) + 1
            heading = m.group(2).strip()
            md_chunks.append(
                KnowledgeChunk(
                    chunk_id=_make_chunk_id(rec, ChunkKind.MARKDOWN_SECTION, start_ln, end_ln, idx),
                    record_id=rec.record_id,
                    source_repo=rec.source_repo,
                    repo_key=rec.repo_key,
                    source_path=rec.source_path,
                    source_url=rec.source_url,
                    git_commit=rec.git_commit,
                    git_blob_sha=rec.git_blob_sha,
                    firmware_flavor=rec.firmware_flavor,
                    is_ofw_backfill=is_ofw_backfill,
                    bucket=rec.bucket,
                    source_type=rec.source_type,
                    language=rec.language,
                    license=rec.license,
                    chunk_kind=ChunkKind.MARKDOWN_SECTION,
                    start_line=start_ln,
                    end_line=end_ln,
                    primary_symbol=heading,
                    defined_symbols=[],
                    referenced_symbols=_extract_referenced_identifiers(sec_text, []),
                    content=sec_text,
                )
            )
        return md_chunks, stats

    # 4. JavaScript / TypeScript SDK Modules & Examples
    if rec.language in ("javascript", "typescript"):
        mod_name = posixpath.splitext(posixpath.basename(rec.source_path))[0]
        return [
            KnowledgeChunk(
                chunk_id=_make_chunk_id(rec, ChunkKind.JS_MODULE, 1, total_lines, 0),
                record_id=rec.record_id,
                source_repo=rec.source_repo,
                repo_key=rec.repo_key,
                source_path=rec.source_path,
                source_url=rec.source_url,
                git_commit=rec.git_commit,
                git_blob_sha=rec.git_blob_sha,
                firmware_flavor=rec.firmware_flavor,
                is_ofw_backfill=is_ofw_backfill,
                bucket=rec.bucket,
                source_type=rec.source_type,
                language=rec.language,
                license=rec.license,
                chunk_kind=ChunkKind.JS_MODULE,
                start_line=1,
                end_line=total_lines,
                primary_symbol=mod_name,
                defined_symbols=[mod_name],
                referenced_symbols=_extract_referenced_identifiers(text, [mod_name]),
                content=text,
            )
        ], stats

    # 5. API Symbol Table CSV Summary Chunk
    return [
        KnowledgeChunk(
            chunk_id=_make_chunk_id(rec, ChunkKind.API_SYMBOL_TABLE_SUMMARY, 1, total_lines, 0),
            record_id=rec.record_id,
            source_repo=rec.source_repo,
            repo_key=rec.repo_key,
            source_path=rec.source_path,
            source_url=rec.source_url,
            git_commit=rec.git_commit,
            git_blob_sha=rec.git_blob_sha,
            firmware_flavor=rec.firmware_flavor,
            is_ofw_backfill=is_ofw_backfill,
            bucket=rec.bucket,
            source_type=rec.source_type,
            language=rec.language,
            license=rec.license,
            chunk_kind=ChunkKind.API_SYMBOL_TABLE_SUMMARY,
            start_line=1,
            end_line=min(total_lines, 50),
            primary_symbol="api_symbols.csv",
            defined_symbols=["api_symbols_v87_1"],
            referenced_symbols=[],
            content="\n".join(lines[:50]),
        )
    ], stats


# ---------------------------------------------------------------------------
# Stage 2: Evidence-Backed Symbol Resolver
# ---------------------------------------------------------------------------


def resolve_symbols_and_enrich_chunks(
    stage1_chunks: list[KnowledgeChunk],
    compat_table: ApiCompatibilityTable,
) -> tuple[list[KnowledgeChunk], list[SymbolResolutionLink], dict[str, int]]:
    """Stage 2: Resolve declarations, implementations, and app usage sites without guessing."""
    decl_by_sym: dict[str, list[KnowledgeChunk]] = defaultdict(list)
    impl_by_sym: dict[str, list[KnowledgeChunk]] = defaultdict(list)
    type_or_macro_by_sym: dict[str, list[KnowledgeChunk]] = defaultdict(list)
    app_usage_by_sym: dict[str, list[str]] = defaultdict(list)

    for ch in stage1_chunks:
        is_header = ch.source_path.endswith((".h", ".hpp"))
        loc = ch.location_ref
        if ch.chunk_kind is ChunkKind.C_FUNCTION_DECL:
            for s in ch.defined_symbols:
                decl_by_sym[s].append(ch)
        elif ch.chunk_kind is ChunkKind.C_FUNCTION_DEF:
            for s in ch.defined_symbols:
                if is_header and "static" in (ch.signature or ""):
                    decl_by_sym[s].append(ch)
                else:
                    impl_by_sym[s].append(ch)
        elif ch.chunk_kind in (ChunkKind.C_TYPE_DEF, ChunkKind.C_MACRO_GROUP, ChunkKind.C_GLOBAL_VAR):
            for s in ch.defined_symbols:
                if is_header:
                    type_or_macro_by_sym[s].append(ch)
                else:
                    impl_by_sym[s].append(ch)

        # Collect usage call-sites from Bucket A native applications
        if ch.bucket == "A" and ch.chunk_kind is ChunkKind.C_FUNCTION_DEF:
            for ref_sym in ch.referenced_symbols:
                app_usage_by_sym[ref_sym].append(loc)

    all_candidate_symbols = sorted(
        set(decl_by_sym) | set(impl_by_sym) | set(type_or_macro_by_sym) | set(compat_table.symbols)
    )

    symbol_links: dict[str, SymbolResolutionLink] = {}
    res_counter: Counter = Counter()

    for sym in all_candidate_symbols:
        decls = decl_by_sym.get(sym, [])
        impls = impl_by_sym.get(sym, [])
        types_macros = type_or_macro_by_sym.get(sym, [])
        usages = app_usage_by_sym.get(sym, [])

        export_status = compat_table.get_symbol_status(sym)
        api_entry = compat_table.symbols.get(sym)
        api_sig = (
            f"{api_entry.return_or_var_type} {sym}({api_entry.params})".strip()
            if api_entry and api_entry.entry_kind == "Function"
            else (api_entry.return_or_var_type if api_entry else None)
        )

        decl_refs = [c.location_ref for c in decls] or [c.location_ref for c in types_macros]
        impl_refs = [c.location_ref for c in impls]
        header_in_table = any(compat_table.is_header_exported(c.source_path) for c in (decls + types_macros))

        evidence: list[str] = []
        if api_entry is not None:
            evidence.append(f"api_symbols_csv:{export_status.value}")

        # Determine resolution status strictly from structural evidence
        if decls and impls:
            evidence.append("exact_symbol_name_match")
            decl_stems = {posixpath.splitext(posixpath.basename(c.source_path))[0] for c in decls}
            impl_stems = {posixpath.splitext(posixpath.basename(c.source_path))[0] for c in impls}
            if decl_stems & impl_stems:
                evidence.append("header_implementation_stem_match")
            decl_basenames = {posixpath.basename(c.source_path) for c in decls}
            if any(inc in decl_basenames or posixpath.basename(inc) in decl_basenames for c in impls for inc in c.includes):
                evidence.append("explicit_include_dependency_match")
            if any(c.conditional_guards for c in (decls + impls)):
                evidence.append("conditional_compilation_guarded")

            if len(decls) == 1 and len(impls) == 1:
                status = ResolutionStatus.RESOLVED_UNIQUE
            else:
                status = ResolutionStatus.RESOLVED_AMBIGUOUS
        elif types_macros and not impls:
            evidence.append("header_defined_type_or_macro")
            status = ResolutionStatus.HEADER_ONLY_INLINE
        elif decls and not impls:
            if any("static" in (c.signature or "") and "inline" in (c.signature or "") for c in decls):
                evidence.append("static_inline_header_function")
                status = ResolutionStatus.HEADER_ONLY_INLINE
            else:
                evidence.append("declaration_without_corpus_implementation")
                status = ResolutionStatus.UNRESOLVED
        elif impls and not decls:
            if len(impls) == 1:
                evidence.append("file_local_or_unexported_implementation")
                status = ResolutionStatus.RESOLVED_UNIQUE
            else:
                evidence.append("multiple_implementations_without_header")
                status = ResolutionStatus.RESOLVED_AMBIGUOUS
        else:
            evidence.append("symbol_only_in_api_csv_table")
            status = ResolutionStatus.UNRESOLVED

        if sym in compat_table.symbols and sym not in decl_by_sym and sym not in impl_by_sym and sym not in type_or_macro_by_sym:
            kind = compat_table.symbols[sym].entry_kind.lower()
        elif decls or impls:
            kind = "function"
        elif types_macros:
            k0 = types_macros[0].chunk_kind
            kind = "macro" if k0 is ChunkKind.C_MACRO_GROUP else ("variable" if k0 is ChunkKind.C_GLOBAL_VAR else "type")
        else:
            kind = "unknown"

        res_counter[status.value] += 1
        symbol_links[sym] = SymbolResolutionLink(
            symbol_name=sym,
            symbol_kind=kind,
            export_status=export_status,
            export_header_in_table=header_in_table,
            api_signature_in_table=api_sig,
            declaration_refs=decl_refs[:10],
            implementation_refs=impl_refs[:10],
            usage_example_refs=usages[:10],
            total_usage_count=len(usages),
            resolution_status=status,
            resolution_evidence=evidence,
        )

    # Enrich Stage 1 chunks with Stage 2 resolution & API export metadata
    enriched_chunks: list[KnowledgeChunk] = []
    for ch in stage1_chunks:
        header_exp = compat_table.is_header_exported(ch.source_path) if ch.source_path.endswith((".h", ".hpp")) else False
        primary = ch.primary_symbol
        link = symbol_links.get(primary) if primary else None

        if link is not None and ch.language in ("c", "cpp"):
            enriched_chunks.append(
                ch.model_copy(
                    update={
                        "export_status": link.export_status,
                        "header_exported_in_sdk": header_exp or link.export_header_in_table,
                        "resolution_status": link.resolution_status,
                        "declaration_refs": link.declaration_refs,
                        "implementation_refs": link.implementation_refs,
                        "usage_example_refs": link.usage_example_refs,
                        "resolution_evidence": link.resolution_evidence,
                    }
                )
            )
        else:
            enriched_chunks.append(
                ch.model_copy(
                    update={
                        "header_exported_in_sdk": header_exp,
                    }
                )
            )

    return enriched_chunks, list(symbol_links.values()), dict(sorted(res_counter.items()))


# ---------------------------------------------------------------------------
# End-to-End Pipeline Runner
# ---------------------------------------------------------------------------


@dataclass
class ChunkerRunResult:
    chunks: list[KnowledgeChunk]
    symbol_links: list[SymbolResolutionLink]
    summary: dict


def run_two_stage_chunker(
    corpus_dir: Path = CORPUS_DIR,
    out_dir: Path = DEFAULT_RAG_DIR,
) -> ChunkerRunResult:
    manifest_path = corpus_dir / "manifest.jsonl"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Corpus manifest not found at {manifest_path}; run flipperdev-audit first.")

    records = [
        CorpusRecord.model_validate_json(line)
        for line in manifest_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    pin = load_firmware_pin()
    by_repo: dict[str, list[CorpusRecord]] = defaultdict(list)
    for r in records:
        by_repo[r.repo_key].append(r)

    blobs_by_key: dict[tuple[str, str], bytes] = {}
    for repo_key, repo_recs in by_repo.items():
        repo_pin = pin.momentum if repo_key == "momentum" else pin.ofw
        repo_path = repo_pin.resolve_path(PROJECT_ROOT)
        shas = list({r.git_blob_sha for r in repo_recs})
        raw_map = read_blobs(repo_path, shas)
        for sha, data in raw_map.items():
            blobs_by_key[(repo_key, sha)] = data

    # Load api_symbols.csv first
    api_csv_rec = next((r for r in records if r.source_path == "targets/f7/api_symbols.csv"), None)
    if api_csv_rec is None:
        raise RuntimeError("targets/f7/api_symbols.csv missing from corpus manifest")
    compat_table = parse_api_symbols_csv(
        blobs_by_key[(api_csv_rec.repo_key, api_csv_rec.git_blob_sha)].decode("utf-8")
    )

    # Stage 1: Structural extraction across all 2,619 records
    stage1_chunks: list[KnowledgeChunk] = []
    parse_error_files: list[str] = []
    processed_records = 0

    for rec in records:
        raw_bytes = blobs_by_key[(rec.repo_key, rec.git_blob_sha)]
        rec_chunks, rec_stats = extract_chunks_for_record(rec, raw_bytes)
        if rec_stats.get("parse_error_nodes", 0) > 0:
            parse_error_files.append(rec.source_path)
        stage1_chunks.extend(rec_chunks)
        processed_records += 1

    # Stage 2: Evidence-backed symbol resolution & API compatibility tagging
    enriched_chunks, symbol_links, resolution_counts = resolve_symbols_and_enrich_chunks(
        stage1_chunks, compat_table
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "chunks.jsonl").open("w", encoding="utf-8") as fh:
        for ch in enriched_chunks:
            fh.write(ch.model_dump_json() + "\n")

    with (out_dir / "symbols.jsonl").open("w", encoding="utf-8") as fh:
        for link in symbol_links:
            fh.write(link.model_dump_json() + "\n")

    digest_hasher = hashlib.sha256()
    for ch in enriched_chunks:
        digest_hasher.update(ch.chunk_id.encode("utf-8") + b":" + ch.git_blob_sha.encode("utf-8") + b"\n")

    summary = {
        "eligible_corpus_records": len(records),
        "processed_corpus_records": processed_records,
        "unprocessed_corpus_records": len(records) - processed_records,
        "total_chunks": len(enriched_chunks),
        "total_symbol_links": len(symbol_links),
        "api_version": compat_table.api_version,
        "api_symbols_table_counts": dict(
            sorted(Counter(e.status.value for e in compat_table.symbols.values()).items())
        ),
        "exported_headers_in_sdk": len(compat_table.exported_headers),
        "chunks_by_kind": dict(sorted(Counter(c.chunk_kind.value for c in enriched_chunks).items())),
        "chunks_by_bucket": dict(sorted(Counter(c.bucket for c in enriched_chunks).items())),
        "chunks_by_export_status": dict(sorted(Counter(c.export_status.value for c in enriched_chunks).items())),
        "ofw_backfill_chunks": sum(1 for c in enriched_chunks if c.is_ofw_backfill),
        "momentum_chunks": sum(1 for c in enriched_chunks if not c.is_ofw_backfill),
        "symbol_resolution_counts": resolution_counts,
        "tree_sitter_error_files_count": len(parse_error_files),
        "tree_sitter_error_files_sample": parse_error_files[:25],
        "chunks_digest": digest_hasher.hexdigest(),
    }
    (out_dir / "chunker_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return ChunkerRunResult(enriched_chunks, symbol_links, summary)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run Stage 1 structural chunker and Stage 2 symbol resolver.")
    ap.add_argument("--corpus-dir", type=Path, default=CORPUS_DIR)
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_RAG_DIR)
    args = ap.parse_args(argv)

    res = run_two_stage_chunker(corpus_dir=args.corpus_dir, out_dir=args.out_dir)
    print(json.dumps(res.summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
