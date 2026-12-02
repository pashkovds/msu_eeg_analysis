from __future__ import annotations

from pathlib import Path

import pandas as pd

from eeg_analysis.config import REPO_ROOT, resolve_path

CATALOG_FILES = {
    "new_electrodes": "data/catalogs/new_electrodes.csv",
    "age_groups": "data/catalogs/age_groups.csv",
    "females": "data/catalogs/sex_recordings.csv",
    "channel_qc": "data/catalogs/channel_qc.csv",
}

FOLDER_COLUMNS = ("folder_name", "record")


def _strip_strings(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for column in out.columns:
        series = out[column]
        if series.dtype == object or str(series.dtype).startswith("str"):
            out[column] = series.map(lambda x: x.strip() if isinstance(x, str) else x)
    return out


def load_catalog(name_or_path: str | Path) -> pd.DataFrame:
    """Load a catalog by analysis name or filesystem path (csv/xlsx)."""
    key = str(name_or_path)
    if key in CATALOG_FILES:
        path = resolve_path(CATALOG_FILES[key])
    else:
        path = resolve_path(name_or_path)
    if not path.exists():
        raise FileNotFoundError(f"Catalog not found: {path}")
    if path.suffix.lower() in {".xlsx", ".xls"}:
        df = pd.read_excel(path)
    else:
        df = pd.read_csv(path)
    df.columns = [str(c).strip() for c in df.columns]
    if "record" in df.columns and "folder_name" not in df.columns:
        df = df.rename(columns={"record": "folder_name"})
    if "bad channels" in df.columns and "bad_channels" not in df.columns:
        df = df.rename(columns={"bad channels": "bad_channels"})
    return _strip_strings(df)


def has_folder(value: object) -> bool:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return False
    text = str(value).strip()
    return bool(text) and text.lower() != "nan"


def processable_rows(df: pd.DataFrame, folder_column: str = "folder_name") -> pd.DataFrame:
    if folder_column not in df.columns:
        raise KeyError(f"Catalog is missing {folder_column!r}")
    mask = df[folder_column].map(has_folder)
    return df.loc[mask].copy()


def catalog_summary(name: str) -> dict[str, object]:
    df = load_catalog(name)
    n_total = len(df)
    n_ready = len(processable_rows(df)) if "folder_name" in df.columns else n_total
    return {
        "name": name,
        "path": str(resolve_path(CATALOG_FILES[name]).relative_to(REPO_ROOT)),
        "n_rows": n_total,
        "n_processable": n_ready,
        "columns": list(df.columns),
    }
