"""Unit and corpus-wide tests for the safe AST application.fam parser (Milestone 1, AC 1.3)."""

from __future__ import annotations

import pytest

from flipperdev.config import PROJECT_ROOT, load_firmware_pin
from flipperdev.data_pipeline.audit_and_extract import list_tree, read_blobs
from flipperdev.data_pipeline.fam_parser import (
    FamParseError,
    FlipperAppType,
    parse_fam_source,
)


def test_parse_minimal_external_app() -> None:
    src = """
App(
    appid="example_view_dispatcher",
    name="Example: ViewDispatcher",
    apptype=FlipperAppType.EXTERNAL,
    entry_point="example_view_dispatcher_app",
    requires=["gui"],
    stack_size=2 * 1024,
    fap_category="Examples",
    fap_version="1.2",
)
"""
    apps = parse_fam_source(src, "applications/examples/example_view_dispatcher/application.fam")
    assert len(apps) == 1
    app = apps[0]
    assert app.appid == "example_view_dispatcher"
    assert app.apptype is FlipperAppType.EXTERNAL
    assert app.stack_size == 2048
    assert app.fap_version == (1, 2)
    assert app.is_fap is True
    assert "appid" in app.explicit_fields


def test_plugin_overrides_stack_size_to_zero() -> None:
    src = """
App(
    appid="subghz_gps",
    apptype=FlipperAppType.PLUGIN,
    entry_point="subghz_gps_plugin_ep",
    requires=["subghz_gps"],
    sources=["helpers/subghz_gps.c"],
)
"""
    [app] = parse_fam_source(src)
    assert app.stack_size == 0
    assert app.is_fap is True


def test_supports_int_cast_and_tuple_cdefines() -> None:
    src = """
App(
    appid="saflok_mfc_parser",
    apptype=FlipperAppType.PLUGIN,
    stack_size=int(1.5 * 1024),
    cdefines=[("SL_PROTO", "SL_PROTO_MFC"), "EXTRA_DEF"],
)
"""
    [app] = parse_fam_source(src)
    assert app.cdefines == [("SL_PROTO", "SL_PROTO_MFC"), "EXTRA_DEF"]


@pytest.mark.parametrize(
    "bad_src,match",
    [
        ("__import__('os').system('id')", "only top-level App"),
        ("App('positional')", "keyword arguments only"),
        ("App(appid='BAD-ID', apptype=FlipperAppType.EXTERNAL)", "invalid appid"),
        ("App(appid='ok', apptype=FlipperAppType.NOPE)", "unknown FlipperAppType"),
        ("App(appid='ok', apptype=FlipperAppType.EXTERNAL, unknown_kw=1)", "unknown App\\(\\) field"),
        ("App(appid='ok', apptype=FlipperAppType.EXTERNAL, stack_size=eval('1'))", "unsupported expression"),
        ("App(appid='ok', apptype=FlipperAppType.EXTERNAL, fap_version='1')", "at least major.minor"),
    ],
)
def test_rejects_unsafe_or_invalid_constructs(bad_src: str, match: str) -> None:
    with pytest.raises(FamParseError, match=match):
        parse_fam_source(bad_src, "bad.fam")


@pytest.mark.corpus
def test_parses_100_percent_of_momentum_manifests() -> None:
    pin = load_firmware_pin().momentum
    repo = pin.resolve_path(PROJECT_ROOT)
    fam_entries = [
        e
        for e in list_tree(repo, pin.git_commit)
        if e.obj_type == "blob"
        and e.path.startswith("applications/")
        and not e.path.startswith("applications/external/")
        and e.path.endswith("/application.fam")
    ]
    assert len(fam_entries) == 91

    blobs = read_blobs(repo, [e.sha for e in fam_entries])
    all_apps = []
    for entry in fam_entries:
        parsed = parse_fam_source(blobs[entry.sha].decode("utf-8"), entry.path)
        assert len(parsed) >= 1, f"{entry.path} produced 0 App() declarations"
        all_apps.extend(parsed)

    # 256 active App() entries (the 257th line in raw grep is a commented-out `# App(` in subghz/application.fam).
    assert len(all_apps) == 256
    appids = [a.appid for a in all_apps]
    assert len(appids) == len(set(appids)), "duplicate appid found across Momentum manifests"
