"""Unit and corpus integration tests for the zero-bloat filter and provenance manifest (Milestone 1, AC 1.2/1.4)."""

from __future__ import annotations

import pytest

from flipperdev.config import PROJECT_ROOT, load_corpus_filter, load_firmware_pin
from flipperdev.data_pipeline.audit_and_extract import content_digest, run_audit
from flipperdev.data_pipeline.corpus_filter import (
    Decision,
    classify,
    decide_content,
    decide_path,
)
from flipperdev.verification.ufbt_env import (
    DEFAULT_UFBT_STATE_DIR,
    compile_app,
    is_sdk_deployed,
    parse_gcc_diagnostics,
    run_reference_smoke_build,
)


def test_bloat_and_extension_rules_unit() -> None:
    rules = load_corpus_filter()
    m = rules.momentum

    # Excluded bloat directories must be rejected even if they have .c/.h extensions.
    for bloat_path in (
        "lib/u8g2/u8g2_fonts.c",
        "lib/fatfs/ff.c",
        "lib/cmsis_core/cmsis_gcc.h",
        "assets/compiled/assets_icons.h",
        "scripts/fbt_tools/fbt_help.py",
        "site_scons/site_init.py",
        "applications/external/some_app/app.c",
        "documentation/doxygen/header.html",
    ):
        d = decide_path(bloat_path, 1024, m, rules)
        assert not d.included, f"{bloat_path} should have been excluded"

    # Denied binary/capture/keystore extensions inside included directories must be rejected.
    for denied in (
        "applications/main/subghz/resources/subghz/assets/keeloq_mfcodes.kl",
        "applications/main/subghz/resources/sample.sub",
        "applications/main/nfc/resources/sample.nfc",
        "applications/main/subghz/icon.png",
    ):
        d = decide_path(denied, 512, m, rules)
        assert d.decision is Decision.DENIED_EXTENSION

    # Oversized files and NUL-containing binary payloads must be rejected.
    assert decide_path("applications/main/subghz/subghz.c", rules.max_file_bytes + 1, m, rules).decision is Decision.TOO_LARGE
    assert decide_content(b"int x = 0;\x00binary").decision is Decision.BINARY_CONTENT

    # Valid paths across Buckets A, B, and C must be included and classified properly.
    assert decide_path("applications/main/subghz/subghz.c", 4096, m, rules).included
    assert classify("applications/main/subghz/subghz.c") == ("app_source", "A")
    assert classify("targets/f7/furi_hal/furi_hal_subghz.h") == ("api_header", "B")
    assert classify("lib/subghz/subghz_worker.c") == ("library_implementation", "C")
    assert classify("applications/system/js_app/examples/apps/Scripts/gpio.js") == ("js_script", "C")


def test_gcc_diagnostic_parser() -> None:
    sample = """
/tmp/app/example.c:18:5: error: implicit declaration of function 'furi_hal_uart_init' [-Werror=implicit-function-declaration]
/tmp/app/example.c:24:12: warning: unused variable 'state' [-Wunused-variable]
scons: *** [/tmp/app/build/example.o] Error 1
"""
    diags = parse_gcc_diagnostics(sample)
    assert len(diags) == 2
    assert diags[0].file == "/tmp/app/example.c"
    assert diags[0].line == 18
    assert diags[0].column == 5
    assert diags[0].severity == "error"
    assert diags[0].warning_flag == "-Werror=implicit-function-declaration"
    assert diags[1].severity == "warning"


@pytest.mark.corpus
def test_corpus_audit_zero_bloat_and_deterministic_provenance() -> None:
    pin = load_firmware_pin()
    rules = load_corpus_filter()
    res1 = run_audit(pin=pin, rules=rules, root=PROJECT_ROOT, ingested_at="2026-10-28T00:00:00+00:00")
    res2 = run_audit(pin=pin, rules=rules, root=PROJECT_ROOT, ingested_at="2026-10-29T12:34:56+00:00")

    # Determinism check across different timestamps.
    assert content_digest(res1.records) == content_digest(res2.records)
    assert len(res1.fam_errors) == 0

    forbidden_prefixes = (
        "lib/u8g2/",
        "lib/fatfs/",
        "lib/cmsis_core/",
        "assets/",
        "scripts/",
        "site_scons/",
        "applications/external/",
        "documentation/doxygen/",
    )
    for r in res1.records:
        assert not r.source_path.startswith(forbidden_prefixes), f"leaked bloat path: {r.source_path}"
        assert r.git_commit in (pin.momentum.git_commit, pin.ofw.git_commit)
        assert len(r.sha256) == 64
        assert r.license != ""
        assert r.utf8_valid is True

    # Exact 15 OFW backfill markdown files.
    ofw_records = [r for r in res1.records if r.repo_key == "ofw"]
    assert len(ofw_records) == 15
    assert all(r.source_path.startswith("documentation/") and r.source_path.endswith(".md") for r in ofw_records)


@pytest.mark.ufbt
def test_ufbt_reference_smoke_build_offline() -> None:
    assert is_sdk_deployed(DEFAULT_UFBT_STATE_DIR), "Pinned Momentum SDK must be deployed in .ufbt/"
    res = run_reference_smoke_build(DEFAULT_UFBT_STATE_DIR)
    assert res.success is True
    assert res.returncode == 0
    assert "dist/example_view_dispatcher.fap" in res.fap_paths
    assert res.fap_sizes["dist/example_view_dispatcher.fap"] > 0
    assert len(res.errors) == 0


@pytest.mark.ufbt
def test_ufbt_negative_build_captures_real_gcc_diagnostics(tmp_path) -> None:
    """Verify that a broken Flipper C source file fails compilation and yields structured GCC diagnostics."""
    assert is_sdk_deployed(DEFAULT_UFBT_STATE_DIR)
    app_dir = tmp_path / "broken_app"
    app_dir.mkdir()
    (app_dir / "application.fam").write_text(
        'App(\n'
        '    appid="broken_app",\n'
        '    name="Broken App",\n'
        '    apptype=FlipperAppType.EXTERNAL,\n'
        '    entry_point="broken_app_main",\n'
        '    requires=["gui"],\n'
        ')\n',
        encoding="utf-8",
    )
    (app_dir / "broken_app.c").write_text(
        "#include <furi.h>\n"
        "int32_t broken_app_main(void* p) {\n"
        "    UNUSED(p);\n"
        "    furi_nonexistent_hallucinated_api_call(123);\n"
        "    return 0;\n"
        "}\n",
        encoding="utf-8",
    )
    res = compile_app(app_dir, state_dir=DEFAULT_UFBT_STATE_DIR)
    assert res.success is False
    assert res.returncode != 0
    assert res.fap_paths == []
    assert len(res.errors) >= 1
    assert any("furi_nonexistent_hallucinated_api_call" in d.message for d in res.errors)
    assert any(d.line == 4 for d in res.errors)


