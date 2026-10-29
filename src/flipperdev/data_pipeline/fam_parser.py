"""Safe, ``exec``-free parser for Flipper ``application.fam`` manifests.

fbt loads manifests by ``exec``-ing them with ``App``, ``FlipperAppType``,
``Lib`` and ``ExtFile`` injected into the globals (see
``Momentum-Firmware/scripts/fbt/appmanifest.py``). Executing third-party
manifests is unacceptable for a pipeline that will later ingest community code,
so this module parses the file with :mod:`ast` and evaluates only a tiny,
whitelisted expression language:

* literals (str/int/float/bool/None), lists and tuples
* arithmetic on numbers: ``+ - * / // %`` and unary ``-``/``+`` (e.g. ``3 * 1024``)
* ``int(<expr>)`` (e.g. ``int(1.5 * 1024)``)
* ``FlipperAppType.<MEMBER>``
* ``Lib(...)`` / ``ExtFile(...)`` with keyword arguments of the above kinds

Anything else raises :class:`FamParseError` with the file and line number.

The field list and defaults intentionally mirror fbt's ``FlipperApplication``
dataclass at the pinned Momentum commit, so ``AppManifest`` reports the same
effective values fbt would compute (including the PLUGIN ``stack_size = 0``
override and ``fap_version`` tuple normalization).
"""

from __future__ import annotations

import ast
import operator
import re
from enum import Enum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class FamParseError(ValueError):
    """Raised when a manifest uses syntax outside the safe subset or is invalid."""

    def __init__(self, path: Path | str, lineno: int | None, message: str):
        self.path = str(path)
        self.lineno = lineno
        loc = f"{self.path}:{lineno}" if lineno is not None else self.path
        super().__init__(f"{loc}: {message}")


class FlipperAppType(str, Enum):
    """Mirror of fbt's ``FlipperAppType`` (member name -> fbt value)."""

    SERVICE = "Service"
    SYSTEM = "System"
    APP = "App"
    DEBUG = "Debug"
    ARCHIVE = "Archive"
    SETTINGS = "Settings"
    STARTUP = "StartupHook"
    EXTERNAL = "External"
    MENUEXTERNAL = "MenuExternal"
    METAPACKAGE = "Package"
    PLUGIN = "Plugin"


# Field name -> default, copied from fbt FlipperApplication (Momentum d3f89dfe).
# Mutable defaults are stored as tuples and copied into lists on use.
FBT_FIELD_DEFAULTS: dict[str, Any] = {
    "name": "",
    "entry_point": None,
    "flags": ("Default",),
    "cdefines": (),
    "requires": (),
    "conflicts": (),
    "provides": (),
    "stack_size": 2048,
    "icon": None,
    "order": 0,
    "sdk_headers": (),
    "targets": ("all",),
    "resources": None,
    "sources": ("*.c*",),
    "cflags": (),
    "fap_version": "0.1",
    "fap_icon": None,
    "fap_libs": (),
    "fap_category": "",
    "fap_description": "",
    "fap_author": "",
    "fap_weburl": "",
    "fap_icon_assets": None,
    "fap_icon_assets_symbol": None,
    "fap_extbuild": (),
    "fap_private_libs": (),
    "fap_file_assets": None,
    "fal_embedded": False,
}
REQUIRED_FIELDS = ("appid", "apptype")
KNOWN_FIELDS = frozenset(REQUIRED_FIELDS) | frozenset(FBT_FIELD_DEFAULTS)
APP_ID_REGEX = re.compile(r"^[a-z0-9_]+$")

_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
}
_UNARYOPS = {ast.USub: operator.neg, ast.UAdd: operator.pos}
_LIB_FIELDS = frozenset({"name", "fap_include_paths", "sources", "cflags", "cdefines", "cincludes"})
_EXTFILE_FIELDS = frozenset({"path", "command"})


class AppManifest(BaseModel):
    """One ``App(...)`` declaration with fbt-equivalent effective values."""

    model_config = ConfigDict(frozen=True)

    appid: str
    apptype: FlipperAppType
    name: str = ""
    entry_point: str | None = None
    flags: list[str]
    cdefines: list[str | tuple[str, str | int]]
    requires: list[str]
    conflicts: list[str]
    provides: list[str]
    stack_size: int
    icon: str | None = None
    order: int = 0
    sdk_headers: list[str]
    targets: list[str]
    resources: str | None = None
    sources: list[str]
    cflags: list[str]
    fap_version: tuple[int, ...]
    fap_icon: str | None = None
    fap_libs: list[str]
    fap_category: str = ""
    fap_description: str = ""
    fap_author: str = ""
    fap_weburl: str = ""
    fap_icon_assets: str | None = None
    fap_icon_assets_symbol: str | None = None
    fap_extbuild: list[dict[str, Any]]
    fap_private_libs: list[dict[str, Any]]
    fap_file_assets: str | None = None
    fal_embedded: bool = False

    # Provenance
    manifest_path: str
    lineno: int
    explicit_fields: list[str] = Field(
        description="Keyword arguments actually written in the manifest (vs. fbt defaults)."
    )

    @property
    def is_fap(self) -> bool:
        """True for app types that fbt builds as standalone .fap/.fal binaries."""
        return self.apptype in (
            FlipperAppType.EXTERNAL,
            FlipperAppType.MENUEXTERNAL,
            FlipperAppType.PLUGIN,
        )


class _SafeEvaluator:
    def __init__(self, path: Path | str):
        self.path = path

    def fail(self, node: ast.AST, msg: str) -> FamParseError:
        return FamParseError(self.path, getattr(node, "lineno", None), msg)

    def eval(self, node: ast.AST) -> Any:
        if isinstance(node, ast.Constant):
            if isinstance(node.value, (str, int, float, bool)) or node.value is None:
                return node.value
            raise self.fail(node, f"unsupported constant type {type(node.value).__name__}")
        if isinstance(node, (ast.List, ast.Tuple)):
            items = [self.eval(e) for e in node.elts]
            return items if isinstance(node, ast.List) else tuple(items)
        if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
            left, right = self.eval(node.left), self.eval(node.right)
            if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (left, right)):
                raise self.fail(node, "arithmetic is only allowed on numbers")
            return _BINOPS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARYOPS:
            val = self.eval(node.operand)
            if not isinstance(val, (int, float)) or isinstance(val, bool):
                raise self.fail(node, "unary arithmetic is only allowed on numbers")
            return _UNARYOPS[type(node.op)](val)
        if isinstance(node, ast.Attribute):
            if isinstance(node.value, ast.Name) and node.value.id == "FlipperAppType":
                try:
                    return FlipperAppType[node.attr]
                except KeyError:
                    raise self.fail(node, f"unknown FlipperAppType member {node.attr!r}") from None
            raise self.fail(node, f"unsupported attribute access {ast.unparse(node)!r}")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            fn = node.func.id
            if fn == "int":
                if len(node.args) != 1 or node.keywords:
                    raise self.fail(node, "int() takes exactly one positional argument here")
                val = self.eval(node.args[0])
                if not isinstance(val, (int, float)) or isinstance(val, bool):
                    raise self.fail(node, "int() argument must be numeric")
                return int(val)
            if fn in ("Lib", "ExtFile"):
                allowed = _LIB_FIELDS if fn == "Lib" else _EXTFILE_FIELDS
                if node.args:
                    raise self.fail(node, f"{fn}() must use keyword arguments only")
                out: dict[str, Any] = {"__kind__": fn}
                for kw in node.keywords:
                    if kw.arg not in allowed:
                        raise self.fail(node, f"{fn}() got unknown field {kw.arg!r}")
                    out[kw.arg] = self.eval(kw.value)
                return out
        raise self.fail(node, f"unsupported expression {ast.unparse(node)!r}")


def _normalize_fap_version(raw: Any, path: Path | str, lineno: int) -> tuple[int, ...]:
    """Replicates fbt's ``__post_init__`` handling of ``fap_version``."""
    if isinstance(raw, str):
        try:
            parts = tuple(int(v) for v in raw.split("."))
        except ValueError:
            raise FamParseError(path, lineno, f"invalid fap_version {raw!r}") from None
    elif isinstance(raw, (tuple, list)) and all(isinstance(v, int) for v in raw):
        parts = tuple(raw)
    else:
        raise FamParseError(path, lineno, f"invalid fap_version {raw!r}")
    if len(parts) < 2:
        raise FamParseError(path, lineno, f"fap_version {raw!r} needs at least major.minor")
    return parts


def _build_manifest(call: ast.Call, path: Path | str, ev: _SafeEvaluator) -> AppManifest:
    if call.args:
        raise ev.fail(call, "App() must use keyword arguments only")
    raw: dict[str, Any] = {}
    for kw in call.keywords:
        if kw.arg is None:
            raise ev.fail(call, "App(**kwargs) is not supported")
        if kw.arg not in KNOWN_FIELDS:
            raise ev.fail(kw.value, f"unknown App() field {kw.arg!r}")
        if kw.arg in raw:
            raise ev.fail(kw.value, f"duplicate App() field {kw.arg!r}")
        raw[kw.arg] = ev.eval(kw.value)

    for req in REQUIRED_FIELDS:
        if req not in raw:
            raise ev.fail(call, f"App() is missing required field {req!r}")
    if not isinstance(raw["apptype"], FlipperAppType):
        raise ev.fail(call, "apptype must be a FlipperAppType member")
    if not isinstance(raw["appid"], str) or not APP_ID_REGEX.match(raw["appid"]):
        raise ev.fail(call, f"invalid appid {raw['appid']!r} (must match {APP_ID_REGEX.pattern})")

    values: dict[str, Any] = {}
    for name, default in FBT_FIELD_DEFAULTS.items():
        val = raw.get(name, default)
        values[name] = list(val) if isinstance(val, tuple) and name != "fap_version" else val

    if raw["apptype"] is FlipperAppType.PLUGIN:
        values["stack_size"] = 0  # fbt __post_init__ override
    values["fap_version"] = _normalize_fap_version(values["fap_version"], path, call.lineno)

    return AppManifest(
        appid=raw["appid"],
        apptype=raw["apptype"],
        manifest_path=str(path),
        lineno=call.lineno,
        explicit_fields=sorted(raw),
        **values,
    )


def parse_fam_source(source: str, path: Path | str = "<string>") -> list[AppManifest]:
    """Parse manifest source text into a list of :class:`AppManifest`."""
    try:
        tree = ast.parse(source, filename=str(path))
    except SyntaxError as exc:
        raise FamParseError(path, exc.lineno, f"syntax error: {exc.msg}") from None

    ev = _SafeEvaluator(path)
    apps: list[AppManifest] = []
    for stmt in tree.body:
        if (
            isinstance(stmt, ast.Expr)
            and isinstance(stmt.value, ast.Call)
            and isinstance(stmt.value.func, ast.Name)
            and stmt.value.func.id == "App"
        ):
            apps.append(_build_manifest(stmt.value, path, ev))
        else:
            raise ev.fail(stmt, f"only top-level App(...) calls are allowed, got {type(stmt).__name__}")
    return apps


def parse_fam_file(path: Path, display_path: str | None = None) -> list[AppManifest]:
    """Parse an ``application.fam`` file. ``display_path`` is recorded as provenance."""
    return parse_fam_source(path.read_text(encoding="utf-8"), display_path or str(path))
