"""Typed loaders for the YAML configs in ``configs/``.

Configs are validated with pydantic so a typo in a pin or filter rule fails
loudly at load time instead of silently changing what ends up in the corpus.
"""

from __future__ import annotations

import os
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

def _project_root() -> Path:
    """Use an explicit workspace, the source checkout, or the caller's directory."""
    if root := os.environ.get("FLIPPERDEV_ROOT"):
        return Path(root).expanduser().resolve()
    source_root = Path(__file__).resolve().parents[2]
    if (source_root / "src/flipperdev/config.py").is_file():
        return source_root
    return Path.cwd().resolve()


PROJECT_ROOT = _project_root()
CONFIG_DIR = PROJECT_ROOT / "configs"
if not CONFIG_DIR.is_dir():
    CONFIG_DIR = Path(__file__).resolve().parent / "_configs"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SdkPin(_Strict):
    hw_target: str
    url: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class RepoPin(_Strict):
    repo_key: str
    local_path: str
    remote: str
    git_commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    license_default: str
    api_version: str | None = None
    sdk: SdkPin | None = None

    def resolve_path(self, root: Path = PROJECT_ROOT) -> Path:
        return (root / self.local_path).resolve()


class FirmwarePin(_Strict):
    pin_version: int
    momentum: RepoPin
    ofw: RepoPin


class RepoFilter(_Strict):
    include_prefixes: list[str]
    include_files: list[str] = []
    exclude_prefixes: list[str] = []
    backfill_only_missing_from: str | None = None
    expected_backfill: list[str] | None = None

    @field_validator("include_prefixes", "exclude_prefixes")
    @classmethod
    def _dir_prefixes_end_with_slash(cls, v: list[str]) -> list[str]:
        # A prefix like "lib/nfc" would also match "lib/nfc_extra/..."; force "lib/nfc/".
        bad = [p for p in v if not p.endswith("/")]
        if bad:
            raise ValueError(f"directory prefixes must end with '/': {bad}")
        return v


class CorpusFilter(_Strict):
    momentum: RepoFilter
    ofw: RepoFilter
    allowed_extensions: list[str]
    denied_extensions: list[str]
    max_file_bytes: int = Field(gt=0)

    @field_validator("allowed_extensions", "denied_extensions")
    @classmethod
    def _lowercase_dotted(cls, v: list[str]) -> list[str]:
        bad = [e for e in v if not e.startswith(".") or e != e.lower()]
        if bad:
            raise ValueError(f"extensions must be lowercase and start with '.': {bad}")
        return v


def _load_yaml(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def load_firmware_pin(path: Path | None = None) -> FirmwarePin:
    return FirmwarePin.model_validate(_load_yaml(path or CONFIG_DIR / "firmware_pin.yaml"))


def load_corpus_filter(path: Path | None = None) -> CorpusFilter:
    return CorpusFilter.model_validate(_load_yaml(path or CONFIG_DIR / "corpus_filter.yaml"))
