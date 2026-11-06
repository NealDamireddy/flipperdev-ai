"""Source-derived dependency closure and budget packing (no evaluator inputs)."""
from dataclasses import asdict, replace
import json
import sqlite3

import pytest

from flipperdev.rag.hybrid_index import (
    DEPENDENCY_RETRIEVAL_POLICY as POLICY,
    HybridRetriever,
    assemble_context,
    estimate_tokens,
)
from flipperdev.rag.lexical_index import LexicalRetriever, RetrievedHit


def hit(name, content, kind="c_function_decl", path="lib/sample/device.h", **changes):
    base = RetrievedHit(
        chunk_id=name, score=1.0, rank=1, retrieval_channel="test", source_path=path,
        repo_key="momentum", git_commit="a" * 40, firmware_flavor="momentum",
        is_ofw_backfill=False, bucket="B", source_type="api_header", chunk_kind=kind,
        start_line=10, end_line=12, primary_symbol=name, defined_symbols=[name],
        signature=content, doxygen_comment=None, export_status="exported",
        header_exported_in_sdk=True, resolution_status="resolved_unique",
        declaration_refs=[], implementation_refs=[], usage_example_refs=[], content=content,
    )
    return replace(base, **changes)


def retriever(hits, roots=("", "lib", "lib/sample")):
    """Real SQLite lookup/FTS; only the dense model is replaced with fixed fixture scores."""
    lexical = LexicalRetriever.__new__(LexicalRetriever)
    lexical._conn = sqlite3.connect(":memory:")
    lexical._conn.row_factory = sqlite3.Row
    lexical.meta = {"momentum_commit": "a" * 40}
    rows = []
    for h in hits:
        row = asdict(h)
        for key in ("defined_symbols", "declaration_refs", "implementation_refs", "usage_example_refs"):
            row[key + "_json"] = json.dumps(row.pop(key))
        for key in ("score_breakdown", "dependency_of", "required_dependency_ids"):
            row.pop(key)
        row["source_basename"] = h.source_path.rsplit("/", 1)[-1]
        row["includes_json"] = '["sample/device.h"]'
        rows.append(row)
    lexical._conn.execute("CREATE TABLE chunks (" + ",".join(rows[0]) + ")")
    lexical._conn.execute("CREATE TABLE chunk_defined_symbols (chunk_id,symbol,symbol_lower,is_primary)")
    lexical._conn.execute("CREATE VIRTUAL TABLE chunks_fts USING fts5(chunk_id UNINDEXED,primary_symbol,defined_symbols,signature,source_path,doxygen_comment,content)")
    for h, row in zip(hits, rows):
        lexical._conn.execute("INSERT INTO chunks VALUES (" + ",".join("?" for _ in row) + ")", list(row.values()))
        for symbol in h.defined_symbols:
            lexical._conn.execute("INSERT INTO chunk_defined_symbols VALUES (?,?,?,?)", (h.chunk_id, symbol, symbol.lower(), int(symbol == h.primary_symbol)))
        lexical._conn.execute("INSERT INTO chunks_fts VALUES (?,?,?,?,?,?,?)", (h.chunk_id, h.primary_symbol, " ".join(h.defined_symbols), h.signature, h.source_path, h.doxygen_comment or "", h.content))

    class Dense:
        model_name = "fixture"
        def search_scores(self, query, top_k=50):
            return [(h.chunk_id, 1 / (i + 1)) for i, h in enumerate(hits)][:top_k]

    return HybridRetriever(lexical, Dense(), sdk_include_roots=roots)


@pytest.fixture
def api():
    return [
        hit("device_run", "/** Pass ModeReady and DEVICE_LIMIT. */\nResult device_run(Device* device, Mode mode);"),
        hit("Device", "typedef struct Device Device;", "c_type_def", start_line=1, end_line=1),
        hit("Mode", "typedef enum { ModeReady, ModeDone } Mode;", "c_type_def", start_line=2, end_line=2, defined_symbols=["Mode", "ModeReady", "ModeDone"]),
        hit("Result", "typedef unsigned Result;", "c_type_def", path="lib/sample/result.h", start_line=1, end_line=1),
        hit("DEVICE_LIMIT", "#define DEVICE_LIMIT BASE_LIMIT", "c_macro_group", start_line=3, end_line=3),
        hit("BASE_LIMIT", "#define BASE_LIMIT 12", "c_macro_group", start_line=4, end_line=4),
    ]


def test_query_retrieves_same_header_and_transitive_dependencies(api):
    ret = retriever(api)
    results = ret.search_hybrid("device_run", top_k=1, per_file_cap=1, policy=POLICY)
    assert {h.chunk_id for h in results} == {h.chunk_id for h in api}
    root = results[0]
    assert set(root.required_dependency_ids) == {h.chunk_id for h in api[1:]}
    assert root.sdk_include == "sample/device.h"
    pkg = assemble_context(results, "device_run", max_tokens=2000, policy=POLICY)
    assert len(pkg.items) == 6
    assert "SDK include: <sample/device.h>" in pkg.render_prompt_context()


def test_implementation_is_replaced_with_public_header(api):
    impl = hit("implementation", "Result device_run(Device* device, Mode mode) { return 0; }", "c_function_def", path="lib/sample/device.c", defined_symbols=["device_run"], primary_symbol="device_run")
    ret = retriever([impl, *api])
    results = ret.expand_dependencies([impl], top_k=1)
    assert results[0].chunk_id == "device_run"
    assert not any(h.chunk_kind == "c_function_def" for h in results)


def test_private_or_other_revision_definition_never_enters_bundle(api):
    secret = hit("Secret", "typedef int Secret;", "c_type_def", export_status="private")
    stale = hit("Stale", "typedef int Stale;", "c_type_def", git_commit="b" * 40)
    root = replace(api[0], content="Secret device_run(Stale* value);")
    ret = retriever([root, secret, stale])
    assert [h.chunk_id for h in ret.expand_dependencies([root], 1)] == ["device_run"]


def test_shared_dependencies_pack_once_and_charge_separators(api):
    second = hit("device_stop", "Result device_stop(Device* device);", start_line=20, end_line=20, score=0.9)
    ret = retriever([*api, second])
    results = ret.expand_dependencies([api[0], second], 2)
    pkg = assemble_context(results, "device run stop", max_tokens=2000, policy=POLICY)
    ids = [i.chunk_id for i in pkg.items]
    assert ids.count("Device") == ids.count("Result") == 1
    assert "device_stop" in ids
    assert estimate_tokens(pkg.render_prompt_context()) == pkg.total_tokens_used
    exact = assemble_context(results, "device run stop", max_tokens=pkg.total_tokens_used, policy=POLICY)
    assert len(exact.items) == len(pkg.items)
    for budget in range(0, pkg.total_tokens_used, 13):
        packed = assemble_context(results, "device run stop", max_tokens=budget, policy=POLICY)
        assert packed.total_tokens_used <= budget
        assert "TRUNCATED" not in packed.render_prompt_context()
        delivered = {i.chunk_id for i in packed.items}
        for root in results:
            if root.chunk_id in delivered and root.required_dependency_ids:
                assert set(root.required_dependency_ids) <= delivered


def test_oversized_first_bundle_does_not_hide_small_result(api):
    large = replace(api[0], content="/**" + "x" * 8000 + "*/\n" + api[0].content)
    small = hit("small", "void small(void);", path="lib/other.h")
    ret = retriever([large, *api[1:], small])
    results = ret.expand_dependencies([large, small], 2)
    pkg = assemble_context(results, "run", max_tokens=120, policy=POLICY)
    assert [i.chunk_id for i in pkg.items] == ["small"]


def test_distinct_overlapping_declarations_and_revision_provenance_survive():
    first = hit("A", "typedef int A;", "c_type_def")
    second = hit("B", "typedef int B;", "c_type_def")
    other = replace(first, chunk_id="A_other", git_commit="b" * 40)
    pkg = assemble_context([first, second, other], "types", 1000, policy=POLICY)
    assert [i.chunk_id for i in pkg.items] == ["A", "B", "A_other"]


def test_missing_dependency_is_not_delivered_as_complete():
    root = hit("run", "void run(Missing* value);", required_dependency_ids=["missing"])
    assert not assemble_context([root], "run", 1000, policy=POLICY).items


def test_cycles_terminate_and_header_spelling_respects_root_order():
    a = hit("A", "typedef struct { B* other; } A;", "c_type_def", path="lib/deep/a.h")
    b = hit("B", "typedef struct { A* other; } B;", "c_type_def", path="lib/deep/b.h")
    collision = hit("Other", "typedef int Other;", "c_type_def", path="a.h")
    ret = retriever([a, b, collision], roots=("", "lib/deep"))
    results = ret.expand_dependencies([a], 1)
    assert {h.chunk_id for h in results} == {"A", "B"}
    assert results[0].sdk_include == "lib/deep/a.h"  # <a.h> resolves the wrong file.


def test_no_sdk_roots_means_no_invented_include(api):
    ret = retriever(api, roots=())
    assert all(h.sdk_include is None for h in ret.expand_dependencies([api[0]], 1))


def test_legacy_is_default_and_policy_names_are_checked(api):
    ret = retriever(api)
    implicit = ret.search_hybrid("device_run", top_k=2)
    explicit = ret.search_hybrid("device_run", top_k=2, policy="legacy_v1")
    assert implicit == explicit
    assert assemble_context(implicit, "run") == assemble_context(explicit, "run", policy="legacy_v1")
    assert len(implicit) == 2
    with pytest.raises(ValueError):
        ret.search_hybrid("device_run", policy="unknown")
    with pytest.raises(ValueError):
        assemble_context(api, "run", policy="unknown")


def test_implementation_options_exclude_function_macros_and_unrelated_subsystems(api):
    root = replace(api[0], content="Result device_run(Device* device);")
    impl = hit("implementation", "Result device_run(Device* d) { GuardCheck(d); return ModeReady | InternalReady; }", "c_function_def", path="lib/sample/device.c", primary_symbol="device_run", defined_symbols=["device_run"])
    internal = hit("InternalMode", "typedef enum { InternalReady } InternalMode;", "c_type_def", path="lib/other/internal.h", defined_symbols=["InternalMode", "InternalReady"])
    guard = hit("GuardCheck", "#define GuardCheck(x) something(x)", "c_macro_group")
    ret = retriever([root, *api[1:], impl, internal, guard])
    results = ret.expand_dependencies([root], 1)
    assert "Mode" in {h.chunk_id for h in results}
    assert not {"GuardCheck", "InternalMode"}.intersection(h.chunk_id for h in results)


def test_nonpublic_headers_do_not_become_sdk_seeds():
    internal = hit("Internal", "typedef int Internal;", "c_type_def", header_exported_in_sdk=False, export_status="unlisted", path="furi/core/internal_i.h")
    private = hit("Private", "typedef int Private;", "c_type_def", export_status="private")
    ret = retriever([internal, private])
    assert ret.expand_dependencies([internal, private], 5) == []


def test_relevant_documentation_is_not_demoted_by_unrelated_headers(api):
    doc = hit("docs", "Application manifest syntax and icon settings.", "markdown_section", path="docs/apps.md", defined_symbols=[], score=2.0)
    ret = retriever([doc, *api])
    assert ret.expand_dependencies([doc, api[0]], 1)[0].chunk_id == "docs"


def test_same_text_from_distinct_headers_retains_include_provenance():
    first = hit("first", "typedef int Value;", "c_type_def", path="lib/a.h", sdk_include="a.h")
    second = hit("second", first.content, "c_type_def", path="lib/b.h", sdk_include="b.h")
    pkg = assemble_context([first, second], "types", 1000, policy=POLICY)
    assert len(pkg.items) == 2
    assert "<a.h>" in pkg.render_prompt_context() and "<b.h>" in pkg.render_prompt_context()


def test_lexical_harness_delivers_bundles_without_embeddings(api, tmp_path, monkeypatch):
    from flipperdev.harness.sandbox_tools import HarnessToolExecutor
    from flipperdev.harness.model_contract import NormalizedToolCall
    from flipperdev.rag.hybrid_index import DenseVectorIndex

    def forbidden(*args, **kwargs):
        raise AssertionError("lexical mode must not call embeddings")

    monkeypatch.setattr(DenseVectorIndex, "search_scores", forbidden)
    # Do not let an optional host SDK influence this in-memory retrieval fixture.
    monkeypatch.setattr('flipperdev.rag.hybrid_index.PROJECT_ROOT', tmp_path)
    executor = HarnessToolExecutor(tmp_path, use_dense_rag=False)
    executor._lexical = retriever(api).lexical
    receipt = executor.execute_tool_call(NormalizedToolCall(
        call_id="dependency-test", tool_name="search_firmware_docs",
        arguments={"query": "device_run", "top_k": 1, "max_tokens": 2000},
    ))
    assert receipt.tool_result.success
    result = receipt.tool_result.output_json
    assert result["retrieval_policy"] == POLICY
    assert result["total_tokens_used"] <= 2000
    assert result["chunk_count"] == 6
    assert set(receipt.retrieved_chunk_ids) == {h.chunk_id for h in api}
    assert result["assembled_context"].startswith("<untrusted_context>")
    assert "typedef enum { ModeReady, ModeDone } Mode;" in result["assembled_context"]
    executor.close()


def test_seed_diversity_does_not_cap_dependencies_or_query_named_symbols(api):
    extra = [hit("run_two", "void run_two(Device* value);", score=0.9), hit("run_three", "void run_three(Device* value);", score=0.8)]
    docs = hit("guide", "A guide to device applications.", "markdown_section", path="docs/device.md", defined_symbols=[], score=0.7)
    ret = retriever([*api, *extra, docs])
    diverse = ret.expand_dependencies([api[0], *extra, docs], 3, query="device applications")
    assert [h.chunk_id for h in diverse[:3]] == ["device_run", "run_two", "guide"]
    assert {h.chunk_id for h in api[1:]} <= {h.chunk_id for h in diverse}
    explicit = ret.expand_dependencies([api[0], *extra, docs], 3, query="device_run run_two run_three")
    assert [h.chunk_id for h in explicit[:3]] == ["device_run", "run_two", "run_three"]


def test_umbrella_types_require_actual_revision_matching_sdk_files(tmp_path, monkeypatch):
    import flipperdev.rag.hybrid_index as module

    shipped = hit("PublicType", "typedef int PublicType;", "c_type_def", path="furi/core/base.h", export_status="unlisted", header_exported_in_sdk=False)
    internal = replace(shipped, chunk_id="Internal", source_path="furi/core/internal_i.h", primary_symbol="Internal", defined_symbols=["Internal"])
    sdk = tmp_path / ".ufbt/current"
    headers = sdk / "sdk_headers/f7_sdk"
    (headers / "furi/core").mkdir(parents=True)
    (headers / shipped.source_path).write_text(shipped.content)
    (sdk / "ufbt_state.json").write_text(json.dumps({"git_commit": shipped.git_commit}))
    (sdk / "sdk_headers/sdk.opts").write_text(json.dumps({"cc_args": "-ISDK_ROOT_DIR/f7_sdk -ISDK_ROOT_DIR/f7_sdk/furi"}))
    monkeypatch.setattr(module, "PROJECT_ROOT", tmp_path)
    ret = retriever([shipped, internal], roots=None)
    assert ret._public_hit(shipped)
    assert not ret._public_hit(internal)
    assert ret._sdk_include(shipped) == "core/base.h"
    assert ret._sdk_include(replace(shipped, repo_key="ofw")) is None
    assert ret._sdk_include(replace(shipped, git_commit="b" * 40)) is None
    (sdk / "ufbt_state.json").write_text(json.dumps({"git_commit": "b" * 40}))
    mismatched = retriever([shipped, internal], roots=None)
    assert not mismatched._public_hit(shipped)
    assert mismatched._sdk_include(shipped) is None


@pytest.mark.parametrize("top_k", [0, -1])
def test_nonpositive_seed_limits_return_no_hits(api, top_k):
    ret = retriever(api)
    assert ret._dependency_bundles(api, top_k) == []
    assert ret.expand_dependencies(api, top_k) == []
    assert ret.search_hybrid("device_run", top_k=top_k, policy=POLICY) == []
