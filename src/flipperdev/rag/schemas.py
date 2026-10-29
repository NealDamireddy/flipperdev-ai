"""Schemas for two-stage syntax-aware chunking, API export compatibility, and symbol resolution (Milestone 2)."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ExportStatus(str, Enum):
    """Compatibility status in ``targets/f7/api_symbols.csv`` (kept separate from declaration existence)."""

    EXPORTED = "exported"              # Marked '+' in api_symbols.csv (accessible to external .fap)
    EXPLICITLY_PRIVATE = "private"     # Marked '-' in api_symbols.csv (firmware-internal only)
    NOT_IN_SYMBOL_TABLE = "unlisted"   # Not listed in api_symbols.csv (types, macros, app-local functions, docs)


class ResolutionStatus(str, Enum):
    """Explicit state of cross-file symbol resolution (never guessed)."""

    RESOLVED_UNIQUE = "resolved_unique"
    RESOLVED_AMBIGUOUS = "resolved_ambiguous"   # Multiple candidate definitions (e.g. #ifdef branches or same name)
    HEADER_ONLY_INLINE = "header_only_inline"   # Static inline / macro / type defined directly in header
    UNRESOLVED = "unresolved"                   # No matching declaration/implementation found in corpus
    NOT_APPLICABLE = "not_applicable"           # Markdown / manifest / script chunk without C linkage


class ChunkKind(str, Enum):
    C_FUNCTION_DEF = "c_function_def"
    C_FUNCTION_DECL = "c_function_decl"
    C_TYPE_DEF = "c_type_def"
    C_MACRO_GROUP = "c_macro_group"
    C_GLOBAL_VAR = "c_global_var"
    C_HEADER_OVERVIEW = "c_header_overview"
    C_FILE_FRAGMENT = "c_file_fragment"
    APP_MANIFEST = "app_manifest"
    JS_MODULE = "js_module"
    MARKDOWN_SECTION = "markdown_section"
    API_SYMBOL_TABLE_SUMMARY = "api_symbol_table_summary"


class ApiSymbolEntry(BaseModel):
    """One row from ``targets/f7/api_symbols.csv``."""

    model_config = ConfigDict(frozen=True)

    entry_kind: str        # "Function" | "Variable" | "Header" | "Version"
    status: ExportStatus
    name: str
    return_or_var_type: str = ""
    params: str = ""
    api_version: str = "87.1"


class SymbolResolutionLink(BaseModel):
    """Evidence-backed link between a symbol's declaration, implementation, and usage sites."""

    model_config = ConfigDict(frozen=True)

    symbol_name: str
    symbol_kind: str                              # "function" | "type" | "variable" | "macro" | "record"
    export_status: ExportStatus
    export_header_in_table: bool = False          # True if declaring header is marked Header,+ in api_symbols.csv
    api_signature_in_table: str | None = None     # Return type + params from api_symbols.csv if present
    declaration_refs: list[str] = Field(default_factory=list)     # e.g. ["furi/core/timer.h:L45-L52"]
    implementation_refs: list[str] = Field(default_factory=list)  # e.g. ["furi/core/timer.c:L112-L148"]
    usage_example_refs: list[str] = Field(default_factory=list)   # Up to 10 verified app call-site refs
    total_usage_count: int = 0
    resolution_status: ResolutionStatus
    resolution_evidence: list[str] = Field(default_factory=list)  # e.g. ["exact_symbol_match", "header_stem_match"]


class KnowledgeChunk(BaseModel):
    """A provenance-pinned, syntax-aware knowledge chunk ready for indexing."""

    model_config = ConfigDict(frozen=True)

    chunk_id: str
    record_id: str
    source_repo: str
    repo_key: str
    source_path: str
    source_url: str
    git_commit: str
    git_blob_sha: str
    firmware_flavor: str
    is_ofw_backfill: bool = False                 # Explicit flag for the 15 OFW documentation files
    bucket: str
    source_type: str
    language: str
    license: str
    chunk_kind: ChunkKind
    start_line: int
    end_line: int

    # Structural extraction (Stage 1)
    primary_symbol: str | None = None
    symbol_kind: str | None = None
    is_extern: bool = False
    defined_symbols: list[str] = Field(default_factory=list)
    referenced_symbols: list[str] = Field(default_factory=list)
    includes: list[str] = Field(default_factory=list)
    furi_records_used: list[str] = Field(default_factory=list)
    conditional_guards: list[str] = Field(default_factory=list)
    doxygen_comment: str | None = None
    signature: str | None = None
    content: str

    # Semantic resolution & API compatibility (Stage 2 - populated by symbol_resolver)
    export_status: ExportStatus = ExportStatus.NOT_IN_SYMBOL_TABLE
    header_exported_in_sdk: bool = False
    resolution_status: ResolutionStatus = ResolutionStatus.NOT_APPLICABLE
    declaration_refs: list[str] = Field(default_factory=list)
    implementation_refs: list[str] = Field(default_factory=list)
    usage_example_refs: list[str] = Field(default_factory=list)
    resolution_evidence: list[str] = Field(default_factory=list)

    @property
    def conditional_guard(self) -> str | None:
        return " / ".join(self.conditional_guards) if self.conditional_guards else None

    @property
    def location_ref(self) -> str:
        return f"{self.source_path}:L{self.start_line}-L{self.end_line}"

    def to_summary_dict(self) -> dict[str, Any]:
        return self.model_dump()
