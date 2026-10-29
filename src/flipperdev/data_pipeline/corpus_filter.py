"""Pure, side-effect-free corpus selection rules.

Kept separate from the git/IO code in :mod:`audit_and_extract` so the rules can
be unit tested exhaustively and re-used as an *independent* oracle when testing
the generated manifest (the test re-applies these rules to every record).
"""

from __future__ import annotations

import posixpath
from dataclasses import dataclass
from enum import Enum

from flipperdev.config import CorpusFilter, RepoFilter


class Decision(str, Enum):
    INCLUDED = "included"
    NOT_IN_INCLUDE_SCOPE = "not_in_include_scope"
    EXCLUDED_PREFIX = "excluded_prefix"
    DENIED_EXTENSION = "denied_extension"
    EXTENSION_NOT_ALLOWED = "extension_not_allowed"
    TOO_LARGE = "too_large"
    BINARY_CONTENT = "binary_content"
    SUBMODULE_GITLINK = "submodule_gitlink"
    NOT_MISSING_FROM_PRIMARY = "not_missing_from_primary"


@dataclass(frozen=True)
class PathDecision:
    decision: Decision
    detail: str = ""

    @property
    def included(self) -> bool:
        return self.decision is Decision.INCLUDED


def extension_of(path: str) -> str:
    return posixpath.splitext(path)[1].lower()


def decide_path(path: str, size_bytes: int, repo: RepoFilter, rules: CorpusFilter) -> PathDecision:
    """Decide whether a repo-relative POSIX path belongs in the corpus (metadata only).

    Content-dependent checks (binary detection) happen in :func:`decide_content`.
    """
    if path.startswith("/") or ".." in path.split("/"):
        raise ValueError(f"path must be repo-relative and normalized: {path!r}")

    explicit = path in repo.include_files
    if not explicit and not any(path.startswith(p) for p in repo.include_prefixes):
        return PathDecision(Decision.NOT_IN_INCLUDE_SCOPE)

    for prefix in repo.exclude_prefixes:
        if path.startswith(prefix):
            return PathDecision(Decision.EXCLUDED_PREFIX, prefix)

    ext = extension_of(path)
    if ext in rules.denied_extensions:
        return PathDecision(Decision.DENIED_EXTENSION, ext)
    if ext not in rules.allowed_extensions:
        return PathDecision(Decision.EXTENSION_NOT_ALLOWED, ext or "<none>")

    if size_bytes > rules.max_file_bytes:
        return PathDecision(Decision.TOO_LARGE, str(size_bytes))

    return PathDecision(Decision.INCLUDED)


def looks_binary(content: bytes) -> bool:
    return b"\x00" in content[:8192]


def decide_content(content: bytes) -> PathDecision:
    if looks_binary(content):
        return PathDecision(Decision.BINARY_CONTENT)
    return PathDecision(Decision.INCLUDED)


# --- classification -----------------------------------------------------------

LANGUAGE_BY_EXT = {
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".hpp": "cpp",
    ".fam": "python-fam",
    ".js": "javascript",
    ".ts": "typescript",
    ".md": "markdown",
    ".csv": "csv",
}

_JS_APP_PREFIX = "applications/system/js_app/"


def classify(path: str) -> tuple[str, str]:
    """Return ``(source_type, bucket)`` for an included path.

    Buckets follow IMPLEMENTATION_PLAN.md section 4.1:
    A = native C apps, B = Furi OS + HAL APIs, C = protocol libs, JS SDK, docs.
    """
    ext = extension_of(path)
    name = posixpath.basename(path)

    if name == "application.fam":
        return "app_manifest", "A"
    if path == "targets/f7/api_symbols.csv":
        return "api_symbol_table", "B"
    if ext == ".md":
        return "documentation", "C"
    if path.startswith(_JS_APP_PREFIX):
        if ext == ".js":
            return "js_script", "C"
        if ext == ".ts":
            return "js_type_definition", "C"
        return ("js_binding_header" if ext in (".h", ".hpp") else "js_binding_source"), "C"
    if path.startswith("applications/"):
        return ("app_header" if ext in (".h", ".hpp") else "app_source"), "A"
    if path.startswith(("furi/", "targets/")):
        return ("api_header" if ext in (".h", ".hpp") else "api_implementation"), "B"
    if path.startswith("lib/"):
        return ("library_header" if ext in (".h", ".hpp") else "library_implementation"), "C"
    return "other", "C"
