"""Step 3 of Milestone 3: Flipper Zero Resource-Lifecycle Diagnostic Analyzer.

Per Architectural Revision 3, this module is explicitly framed as a **static resource-lifecycle
diagnostic analyzer**, not a formal memory-safety or ownership verifier.

Using ``tree-sitter-c``, it inspects Flipper C translation units and emits structured diagnostic
findings (:class:`ResourceFinding`) with explicit confidence levels (`HIGH`, `MEDIUM`, `LOW`),
supporting source locations, and remediation guidance across four targeted hazard classes:
1. ``FZ_RES_001`` (HIGH confidence): Unreleased Flipper OS/GUI/Storage resource across the
   application (e.g., ``furi_record_open(RECORD_GUI)`` with zero ``furi_record_close(RECORD_GUI)``
   calls, or ``view_port_alloc()`` with zero ``view_port_free()`` calls).
2. ``FZ_RES_002`` (MEDIUM confidence): Intra-procedural early-return leak hazard where a function
   acquires a resource at line ``L_acq`` and releases it at the bottom of the same function at
   ``L_rel``, but contains an intervening early ``return`` statement (``L_acq < L_ret < L_rel``)
   that bypasses cleanup.
3. ``FZ_RES_003`` (HIGH confidence): Blocking delay call (``furi_delay_ms``, ``furi_delay_us``,
   ``furi_delay_tick``) inside a GUI draw callback (identified by a ``Canvas*`` parameter), which
   freezes the Flipper ``Gui`` service thread.
4. ``FZ_RES_004`` (MEDIUM confidence): Asymmetric acquisition/release call count for paired
   Flipper APIs within the translation unit.
5. ``FZ_CB_001``: Known blocking waits, delays, or waits whose zero timeout cannot be
   established in an input callback or a reachable workspace helper.
"""

from __future__ import annotations

import os
import re
from enum import Enum
from pathlib import Path

import tree_sitter_c as tsc
from pydantic import BaseModel, ConfigDict, Field
from tree_sitter import Language, Node, Parser

C_LANGUAGE = Language(tsc.language())

# Paired Flipper Zero C SDK acquisition -> release functions
FLIPPER_LIFECYCLE_PAIRS: tuple[tuple[str, str, str], ...] = (
    ("view_dispatcher_alloc", "view_dispatcher_free", "ViewDispatcher instance"),
    ("view_port_alloc", "view_port_free", "ViewPort instance"),
    ("gui_add_view_port", "gui_remove_view_port", "Gui ViewPort registration"),
    ("view_dispatcher_add_view", "view_dispatcher_remove_view", "ViewDispatcher view registration"),
    ("furi_timer_alloc", "furi_timer_free", "FuriTimer OS timer"),
    ("furi_message_queue_alloc", "furi_message_queue_free", "FuriMessageQueue RTOS queue"),
    ("furi_mutex_alloc", "furi_mutex_free", "FuriMutex RTOS mutex"),
    ("furi_semaphore_alloc", "furi_semaphore_free", "FuriSemaphore RTOS semaphore"),
    ("furi_stream_buffer_alloc", "furi_stream_buffer_free", "FuriStreamBuffer"),
    ("furi_thread_alloc", "furi_thread_free", "FuriThread"),
    ("furi_thread_alloc_ex", "furi_thread_free", "FuriThread (extended)"),
    ("submenu_alloc", "submenu_free", "Submenu GUI module"),
    ("widget_alloc", "widget_free", "Widget GUI module"),
    ("popup_alloc", "popup_free", "Popup GUI module"),
    ("dialog_ex_alloc", "dialog_ex_free", "DialogEx GUI module"),
    ("text_input_alloc", "text_input_free", "TextInput GUI module"),
    ("variable_item_list_alloc", "variable_item_list_free", "VariableItemList GUI module"),
    ("byte_input_alloc", "byte_input_free", "ByteInput GUI module"),
    ("storage_file_alloc", "storage_file_free", "Storage File handle"),
    ("flipper_format_file_alloc", "flipper_format_free", "FlipperFormat handle"),
    ("furi_string_alloc", "furi_string_free", "FuriString dynamic string"),
)

DRAW_CALLBACK_BLOCKING_FUNCS: frozenset[str] = frozenset(
    {"furi_delay_ms", "furi_delay_us", "furi_delay_tick"}
)

# Zero is the SDK's nonblocking timeout. Expressions/macros are deliberately not
# evaluated: an unknown timeout is unverified, even if it might expand to zero.
INPUT_WAIT_TIMEOUT_ARGUMENT = {
    "furi_mutex_acquire": 1,
    "furi_semaphore_acquire": 1,
    "furi_message_queue_put": 2,
    "furi_message_queue_get": 2,
    "furi_stream_buffer_send": 3,
    "furi_stream_buffer_receive": 3,
    "furi_thread_flags_wait": 2,
    "furi_event_flag_wait": 3,
}


class DiagnosticConfidence(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class DiagnosticSeverity(str, Enum):
    ERROR = "ERROR"
    WARNING = "WARNING"
    INFO = "INFO"


class ResourceFinding(BaseModel):
    model_config = ConfigDict(frozen=True)

    rule_id: str
    severity: DiagnosticSeverity
    confidence: DiagnosticConfidence
    source_path: str
    function_name: str | None = None
    start_line: int
    end_line: int
    acquire_symbol: str
    release_symbol: str | None = None
    evidence: str
    remediation: str


class ResourceDiagnosticReport(BaseModel):
    """Structured output of the static resource-lifecycle diagnostic analyzer."""

    model_config = ConfigDict(frozen=True)

    analyzed_files: list[str]
    findings: list[ResourceFinding] = Field(default_factory=list)
    passed_under_assumptions: bool
    input_callback_check: str = "NOT_ESTABLISHED"
    documented_assumptions: list[str] = Field(
        default_factory=lambda: [
            "Every Flipper SDK resource acquired within the application workspace is released within the same application workspace.",
            "Single-function acquisition/release pairs without cleanup labels should not execute early return statements before releasing acquired resources.",
            "Functions accepting a 'Canvas*' parameter execute on the Flipper GUI render thread and must not block via furi_delay_*.",
            "InputEvent pointer parameters and direct view_port_input_callback_set/view_set_input_callback registrations identify input callbacks; reachable workspace helpers share their nonblocking requirement.",
        ]
    )
    documented_limitations: list[str] = Field(
        default_factory=lambda: [
            "This is a static AST diagnostic analyzer, not a full interprocedural control-flow or separation-logic verifier.",
            "It cannot prove absence of leaks across dynamic function pointers, complex state machines, or cross-module ownership transfers.",
            "Call-site presence of *_free() does not guarantee execution on all runtime branches if conditional guards are malformed.",
            "Input callback checks cover known SDK waits/delays and direct workspace calls only. They do not prove timing, absence of busy loops, macro expansion, external helper behavior, or dynamic function-pointer targets. NO_KNOWN_BLOCKING_CALLS is not proof of nonblocking compliance.",
        ]
    )


class _CallSite:
    __slots__ = ("func_name", "first_arg", "arguments", "line", "end_line", "enclosing_fn", "raw_text")

    def __init__(
        self,
        func_name: str,
        first_arg: str,
        line: int,
        end_line: int,
        enclosing_fn: str | None,
        raw_text: str,
        arguments: tuple[str, ...] = (),
    ):
        self.func_name = func_name
        self.first_arg = first_arg
        self.line = line
        self.end_line = end_line
        self.enclosing_fn = enclosing_fn
        self.raw_text = raw_text
        self.arguments = arguments


def _node_text(node: Node, src: bytes) -> str:
    return src[node.start_byte : node.end_byte].decode("utf-8", errors="replace")


def _extract_function_name(fn_node: Node, src: bytes) -> str:
    decl = fn_node.child_by_field_name("declarator")
    while decl is not None:
        if decl.type == "identifier":
            return _node_text(decl, src)
        next_decl = decl.child_by_field_name("declarator")
        if next_decl is not None:
            decl = next_decl
        else:
            break
    return "anonymous_fn"


def _has_canvas_parameter(fn_node: Node, src: bytes) -> bool:
    decl = fn_node.child_by_field_name("declarator")
    while decl is not None:
        params = decl.child_by_field_name("parameters")
        if params is not None:
            param_text = _node_text(params, src)
            return "Canvas*" in param_text or "Canvas *" in param_text
        decl = decl.child_by_field_name("declarator")
    return False


def _collect_ast_facts(
    root: Node, src: bytes
) -> tuple[list[_CallSite], dict[str, tuple[int, int, bool, list[int]]]]:
    """Return all function call sites and per-function metadata:
    ``fn_name -> (start_line, end_line, has_canvas_param, return_statement_lines)``.
    """
    calls: list[_CallSite] = []
    functions: dict[str, tuple[int, int, bool, list[int]]] = {}

    def walk(node: Node, current_fn: str | None) -> None:
        if node.type == "function_definition":
            fn_name = _extract_function_name(node, src)
            has_canvas = _has_canvas_parameter(node, src)
            ret_lines: list[int] = []
            functions[fn_name] = (
                node.start_point[0] + 1,
                node.end_point[0] + 1,
                has_canvas,
                ret_lines,
            )
            for child in node.children:
                walk(child, fn_name)
            return

        if node.type == "return_statement" and current_fn in functions:
            functions[current_fn][3].append(node.start_point[0] + 1)

        if node.type == "call_expression":
            fn_expr = node.child_by_field_name("function")
            args_node = node.child_by_field_name("arguments")
            if fn_expr is not None:
                callee = _node_text(fn_expr, src).strip()
                first_arg = ""
                arguments = ()
                if args_node is not None:
                    named_args = [c for c in args_node.named_children if c.type != "comment"]
                    arguments = tuple(_node_text(arg, src).strip() for arg in named_args)
                    if named_args:
                        first_arg = _node_text(named_args[0], src).strip()
                calls.append(
                    _CallSite(
                        func_name=callee,
                        first_arg=first_arg,
                        line=node.start_point[0] + 1,
                        end_line=node.end_point[0] + 1,
                        enclosing_fn=current_fn,
                        raw_text=_node_text(node, src).strip(),
                        arguments=arguments,
                    )
                )

        for child in node.children:
            walk(child, current_fn)

    walk(root, None)
    return calls, functions


def _input_parameter_functions(root: Node, src: bytes) -> set[str]:
    names = set()
    def walk(node):
        if node.type == "function_definition":
            declaration = node.child_by_field_name("declarator")
            if declaration is not None and re.search(r"\bInputEvent\s*\*", _node_text(declaration, src)):
                names.add(_extract_function_name(node, src))
        for child in node.children:
            walk(child)
    walk(root)
    return names


def _zero_timeout(expression: str) -> bool:
    # Parentheses and C integer suffixes do not change a literal zero.
    return bool(re.fullmatch(r"\(*\s*(?:0[xX]0+|0+)\s*[uUlL]*\s*\)*", expression))


def _input_findings(workspace_calls, input_functions):
    """Follow direct calls conservatively; never infer safety from model claims."""
    by_function = {}
    for rel, call in workspace_calls:
        if call.enclosing_fn:
            by_function.setdefault(call.enclosing_fn, []).append((rel, call))
    pending = list(input_functions)
    visited = set()
    findings = []
    while pending:
        name = pending.pop()
        if name in visited:
            continue
        visited.add(name)
        for rel, call in by_function.get(name, []):
            if call.func_name in by_function:
                pending.append(call.func_name)
            timeout_index = INPUT_WAIT_TIMEOUT_ARGUMENT.get(call.func_name)
            blocking = call.func_name in DRAW_CALLBACK_BLOCKING_FUNCS or call.func_name in {"furi_thread_join", "osDelay"}
            unknown = False
            if timeout_index is not None:
                timeout = call.arguments[timeout_index] if len(call.arguments) > timeout_index else ""
                blocking = not _zero_timeout(timeout)
                unknown = blocking and timeout != "FuriWaitForever" and not re.fullmatch(r"\d+[uUlL]*", timeout)
            if blocking:
                findings.append(ResourceFinding(
                    rule_id="FZ_CB_001", severity=DiagnosticSeverity.ERROR,
                    confidence=DiagnosticConfidence.MEDIUM if unknown else DiagnosticConfidence.HIGH,
                    source_path=rel, function_name=name, start_line=call.line, end_line=call.end_line,
                    acquire_symbol=call.func_name,
                    evidence=f"Input callback or reachable helper {name} invokes {call.raw_text}; " +
                        ("zero timeout cannot be established." if unknown else "this call may block the input thread."),
                    remediation="Queue input with a literal zero timeout and handle queue-full without waiting; process state and blocking work in the application loop. A zero-timeout mutex must also handle acquisition failure before accessing shared state.",
                ))
    return findings


def analyze_workspace_resources(
    workspace_root: Path,
    rel_path: str | None = None,
) -> ResourceDiagnosticReport:
    """Inspect C translation units in ``workspace_root`` for Flipper resource-lifecycle hazards."""
    workspace_root = Path(os.path.realpath(workspace_root))
    parser = Parser(C_LANGUAGE)

    if rel_path is not None:
        target = workspace_root / rel_path
        c_files = [target] if target.is_file() else []
    else:
        c_files = sorted(
            p
            for p in workspace_root.rglob("*")
            if p.is_file()
            and not p.is_symlink()
            and p.suffix.lower() in (".c", ".cpp", ".h")
            and not any(part in ("build", "dist", ".ufbt") for part in p.relative_to(workspace_root).parts)
        )

    analyzed_rels = [str(p.relative_to(workspace_root)) for p in c_files]
    all_calls_by_file: dict[str, list[_CallSite]] = {}
    all_fns_by_file: dict[str, dict[str, tuple[int, int, bool, list[int]]]] = {}
    input_functions: set[str] = set()

    for cf in c_files:
        rel = str(cf.relative_to(workspace_root))
        src_bytes = cf.read_bytes()
        tree = parser.parse(src_bytes)
        calls, fns = _collect_ast_facts(tree.root_node, src_bytes)
        all_calls_by_file[rel] = calls
        all_fns_by_file[rel] = fns
        input_functions.update(_input_parameter_functions(tree.root_node, src_bytes))

    # Aggregate workspace-wide calls for cross-function alloc/free pairing
    workspace_calls: list[tuple[str, _CallSite]] = [
        (rel, c) for rel, call_list in all_calls_by_file.items() for c in call_list
    ]

    findings: list[ResourceFinding] = []
    for rel, call in workspace_calls:
        if call.func_name in {"view_port_input_callback_set", "view_set_input_callback"} and len(call.arguments) > 1:
            callback = call.arguments[1].strip("&() ")
            if callback in {"NULL", "0"}:
                continue
            if re.fullmatch(r"[A-Za-z_]\w*", callback) and callback in {name for fns in all_fns_by_file.values() for name in fns}:
                input_functions.add(callback)
            else:
                findings.append(ResourceFinding(
                    rule_id="FZ_CB_002", severity=DiagnosticSeverity.ERROR, confidence=DiagnosticConfidence.MEDIUM,
                    source_path=rel, function_name=call.enclosing_fn, start_line=call.line, end_line=call.end_line,
                    acquire_symbol=call.func_name, evidence=f"Input callback target {callback} cannot be resolved to workspace source.",
                    remediation="Provide a direct workspace callback implementation for inspection; dynamic or external callback nonblocking behavior remains unverified.",
                ))
    findings.extend(_input_findings(workspace_calls, input_functions))

    # 1. Check furi_record_open(RECORD_*) <-> furi_record_close(RECORD_*) per record key
    opens_by_record: dict[str, list[tuple[str, _CallSite]]] = {}
    closes_by_record: dict[str, list[tuple[str, _CallSite]]] = {}
    for rel, c in workspace_calls:
        if c.func_name == "furi_record_open" and c.first_arg:
            opens_by_record.setdefault(c.first_arg, []).append((rel, c))
        elif c.func_name == "furi_record_close" and c.first_arg:
            closes_by_record.setdefault(c.first_arg, []).append((rel, c))

    for rec_key, open_sites in sorted(opens_by_record.items()):
        close_sites = closes_by_record.get(rec_key, [])
        if not close_sites:
            rel, first_open = open_sites[0]
            findings.append(
                ResourceFinding(
                    rule_id="FZ_RES_001",
                    severity=DiagnosticSeverity.ERROR,
                    confidence=DiagnosticConfidence.HIGH,
                    source_path=rel,
                    function_name=first_open.enclosing_fn,
                    start_line=first_open.line,
                    end_line=first_open.end_line,
                    acquire_symbol=f"furi_record_open({rec_key})",
                    release_symbol=f"furi_record_close({rec_key})",
                    evidence=(
                        f"Found {len(open_sites)} call(s) to furi_record_open({rec_key}) "
                        f"(first at {rel}:{first_open.line}) but 0 calls to furi_record_close({rec_key})."
                    ),
                    remediation=f"Call furi_record_close({rec_key}); during application teardown.",
                )
            )

    # 2. Check paired Flipper SDK allocators/registrations across the workspace
    for acq_fn, rel_fn, resource_label in FLIPPER_LIFECYCLE_PAIRS:
        acq_sites = [(rel, c) for rel, c in workspace_calls if c.func_name == acq_fn]
        if not acq_sites:
            continue
        rel_sites = [(rel, c) for rel, c in workspace_calls if c.func_name == rel_fn]
        if not rel_sites:
            rel, first_acq = acq_sites[0]
            findings.append(
                ResourceFinding(
                    rule_id="FZ_RES_001",
                    severity=DiagnosticSeverity.ERROR,
                    confidence=DiagnosticConfidence.HIGH,
                    source_path=rel,
                    function_name=first_acq.enclosing_fn,
                    start_line=first_acq.line,
                    end_line=first_acq.end_line,
                    acquire_symbol=acq_fn,
                    release_symbol=rel_fn,
                    evidence=(
                        f"Acquired {resource_label} via {acq_fn}() at {rel}:{first_acq.line}, "
                        f"but no matching {rel_fn}() call exists anywhere in the application."
                    ),
                    remediation=f"Release the {resource_label} by calling {rel_fn}() before exiting.",
                )
            )
        elif len(acq_sites) > len(rel_sites) and acq_fn not in ("view_dispatcher_add_view", "gui_add_view_port"):
            rel, first_acq = acq_sites[0]
            findings.append(
                ResourceFinding(
                    rule_id="FZ_RES_004",
                    severity=DiagnosticSeverity.WARNING,
                    confidence=DiagnosticConfidence.MEDIUM,
                    source_path=rel,
                    function_name=first_acq.enclosing_fn,
                    start_line=first_acq.line,
                    end_line=first_acq.end_line,
                    acquire_symbol=acq_fn,
                    release_symbol=rel_fn,
                    evidence=(
                        f"Call count asymmetry for {resource_label}: {len(acq_sites)} call(s) to "
                        f"{acq_fn}() vs. {len(rel_sites)} call(s) to {rel_fn}()."
                    ),
                    remediation=f"Verify that every {acq_fn}() instance is paired with {rel_fn}().",
                )
            )

    # 3. Check intra-procedural early-return leak hazard (FZ_RES_002) and GUI draw callback delays (FZ_RES_003)
    pair_map: dict[str, str] = {acq: rel for acq, rel, _ in FLIPPER_LIFECYCLE_PAIRS}
    pair_map["furi_record_open"] = "furi_record_close"

    for rel, fns in all_fns_by_file.items():
        file_calls = all_calls_by_file[rel]
        for fn_name, (_fn_start, _fn_end, has_canvas, ret_lines) in fns.items():
            fn_calls = [c for c in file_calls if c.enclosing_fn == fn_name]

            # FZ_RES_003: Blocking delay inside Canvas* draw callback
            if has_canvas:
                for c in fn_calls:
                    if c.func_name in DRAW_CALLBACK_BLOCKING_FUNCS:
                        findings.append(
                            ResourceFinding(
                                rule_id="FZ_RES_003",
                                severity=DiagnosticSeverity.ERROR,
                                confidence=DiagnosticConfidence.HIGH,
                                source_path=rel,
                                function_name=fn_name,
                                start_line=c.line,
                                end_line=c.end_line,
                                acquire_symbol=c.func_name,
                                release_symbol=None,
                                evidence=(
                                    f"GUI draw callback {fn_name}() (accepting Canvas*) invokes blocking delay "
                                    f"{c.raw_text} at {rel}:{c.line}."
                                ),
                                remediation=(
                                    "Remove furi_delay_* from the draw callback; use FuriTimer or main-loop "
                                    "event scheduling and call view_port_update() instead."
                                ),
                            )
                        )

            # FZ_RES_002: Early return between acquisition and release inside the same function
            if len(ret_lines) > 1:
                for c_acq in fn_calls:
                    expected_rel = pair_map.get(c_acq.func_name)
                    if expected_rel is None:
                        continue
                    matching_rels = [
                        c_rel
                        for c_rel in fn_calls
                        if c_rel.func_name == expected_rel
                        and (c_acq.func_name != "furi_record_open" or c_rel.first_arg == c_acq.first_arg)
                        and c_rel.line > c_acq.line
                    ]
                    if not matching_rels:
                        continue
                    first_rel_line = min(c_rel.line for c_rel in matching_rels)
                    intervening_returns = [
                        r_line for r_line in ret_lines if c_acq.line < r_line < first_rel_line
                    ]
                    if intervening_returns:
                        ret_line = intervening_returns[0]
                        findings.append(
                            ResourceFinding(
                                rule_id="FZ_RES_002",
                                severity=DiagnosticSeverity.WARNING,
                                confidence=DiagnosticConfidence.MEDIUM,
                                source_path=rel,
                                function_name=fn_name,
                                start_line=ret_line,
                                end_line=ret_line,
                                acquire_symbol=c_acq.func_name,
                                release_symbol=expected_rel,
                                evidence=(
                                    f"In {fn_name}(), resource acquired via {c_acq.func_name}() at line {c_acq.line} "
                                    f"is first released via {expected_rel}() at line {first_rel_line}, but an early "
                                    f"'return' statement at line {ret_line} precedes the release."
                                ),
                                remediation=(
                                    f"Ensure {expected_rel}() is executed before the early return at line {ret_line} "
                                    "or consolidate cleanup via a dedicated teardown helper."
                                ),
                            )
                        )

    has_blocking_errors = any(f.severity == DiagnosticSeverity.ERROR for f in findings)
    return ResourceDiagnosticReport(
        analyzed_files=analyzed_rels,
        findings=findings,
        passed_under_assumptions=not has_blocking_errors,
        input_callback_check=("BLOCKED_OR_UNVERIFIED" if any(f.rule_id.startswith("FZ_CB_") for f in findings)
                              else "NO_KNOWN_BLOCKING_CALLS" if input_functions else "NOT_ESTABLISHED"),
    )
