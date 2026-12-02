from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = REPO_ROOT / "configs" / "default.yaml"


def load_dotenv_if_present() -> None:
    env_path = REPO_ROOT / ".env"
    if env_path.exists():
        load_dotenv(env_path)


def read_yaml(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    if not isinstance(data, dict):
        raise ValueError(f"YAML at {path} must be a mapping")
    return data


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_config(*extra: Path | str | None) -> dict[str, Any]:
    """Load default.yaml, then optional analysis configs, then env overrides."""
    load_dotenv_if_present()
    cfg = read_yaml(DEFAULT_CONFIG)
    for item in extra:
        if item is None:
            continue
        path = Path(item)
        if not path.is_absolute():
            path = REPO_ROOT / path
        cfg = deep_merge(cfg, read_yaml(path))

    paths = cfg.setdefault("paths", {})
    paths["cache"] = os.environ.get("EEG_CACHE_DIR", paths.get("cache", "data/cache"))
    paths["outputs"] = os.environ.get("EEG_OUTPUT_DIR", paths.get("outputs", "outputs"))

    s3 = cfg.setdefault("s3", {})
    s3["endpoint_url"] = os.environ.get("S3_ENDPOINT_URL", s3.get("endpoint_url"))
    s3["bucket"] = os.environ.get("S3_BUCKET", s3.get("bucket"))
    s3["access_key_id"] = os.environ.get("S3_ACCESS_KEY_ID", "")
    s3["secret_access_key"] = os.environ.get("S3_SECRET_ACCESS_KEY", "")
    return cfg


def resolve_path(path: str | Path, root: Path | None = None) -> Path:
    path = Path(path)
    if path.is_absolute():
        return path
    return (root or REPO_ROOT) / path
