from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
from tqdm import tqdm

from eeg_analysis.config import REPO_ROOT, resolve_path
from eeg_analysis.io.catalogs import has_folder, load_catalog, processable_rows
from eeg_analysis.io.recordings import load_raw, make_synthetic_raw
from eeg_analysis.io.s3 import S3Store


@dataclass
class RecordingJob:
    index: int
    folder_name: str
    row: dict[str, Any]


class BatchPipeline:
    name = "base"
    catalog_name = ""

    def __init__(
        self,
        config: dict[str, Any],
        s3: S3Store | None = None,
        synthetic: bool = False,
        keep_cache: bool = True,
    ) -> None:
        self.config = config
        self.s3 = s3
        self.synthetic = synthetic
        self.keep_cache = keep_cache
        self.cache_dir = resolve_path(config["paths"]["cache"])
        self.output_dir = resolve_path(config["paths"]["outputs"]) / self.name
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def load_index(self) -> pd.DataFrame:
        catalog = self.config.get("catalog") or self.catalog_name
        return load_catalog(catalog)

    def jobs(self) -> list[RecordingJob]:
        df = processable_rows(self.load_index())
        jobs = []
        for idx, row in df.iterrows():
            folder = str(row["folder_name"]).strip()
            jobs.append(RecordingJob(index=int(idx), folder_name=folder, row=row.to_dict()))
        return jobs

    def local_dir_for(self, folder_name: str) -> Path:
        return self.cache_dir / folder_name

    def prepare_raw(self, job: RecordingJob):
        if self.synthetic:
            return make_synthetic_raw(
                duration_s=8.0,
                bad_channels=self.bad_channels_for(job),
                seed=job.index + 1,
            )
        local_dir = self.local_dir_for(job.folder_name)
        if not local_dir.exists() or not any(local_dir.iterdir()):
            if self.s3 is None:
                raise RuntimeError(
                    f"Recording {job.folder_name} is not in the cache and S3 is not configured"
                )
            self.s3.download_prefix(job.folder_name, local_dir)
        return load_raw(
            local_dir,
            data_normalizer=float(self.config.get("data_normalizer", self.config["recording"]["data_normalizer"])),
            recording_number=int(self.config.get("recording", {}).get("recording_number", 1)),
            sfreq=float(self.config.get("recording", {}).get("sampling_freq", 30000)),
        )

    def bad_channels_for(self, job: RecordingJob) -> list[str]:
        from eeg_analysis.channels import parse_channel_list

        return parse_channel_list(job.row.get("bad_channels"))

    def process_raw(self, raw, job: RecordingJob) -> dict[str, Any]:
        raise NotImplementedError

    def after_batch(self, results: pd.DataFrame) -> None:
        return None

    def run(
        self,
        limit: int | None = None,
        progress: bool = True,
    ) -> pd.DataFrame:
        jobs = self.jobs()
        if limit is not None:
            jobs = jobs[:limit]
        rows: list[dict[str, Any]] = []
        iterator = tqdm(jobs, desc=self.name, disable=not progress)
        for job in iterator:
            record = dict(job.row)
            record["folder_name"] = job.folder_name
            try:
                raw = self.prepare_raw(job)
                metrics = self.process_raw(raw, job)
                record.update(metrics)
                record["status"] = "ok"
                record["error"] = ""
            except Exception as exc:  # noqa: BLE001 - batch must continue
                record["status"] = "error"
                record["error"] = str(exc)
            rows.append(record)
            if not self.keep_cache and not self.synthetic:
                local_dir = self.local_dir_for(job.folder_name)
                if local_dir.exists():
                    shutil.rmtree(local_dir, ignore_errors=True)
        results = pd.DataFrame(rows)
        csv_path = self.output_dir / "results.csv"
        json_path = self.output_dir / "results.json"
        results.to_csv(csv_path, index=False)
        serializable = results.copy()
        for col in serializable.columns:
            serializable[col] = serializable[col].map(_jsonify)
        json_path.write_text(
            json.dumps(serializable.to_dict(orient="records"), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        self.after_batch(results)
        return results


def _jsonify(value: Any) -> Any:
    if isinstance(value, (list, dict, str, int, float, bool)) or value is None:
        return value
    try:
        if pd.isna(value):
            return None
    except Exception:
        pass
    if hasattr(value, "tolist"):
        return value.tolist()
    return str(value)


def skipped_rows(df: pd.DataFrame) -> pd.DataFrame:
    if "folder_name" not in df.columns:
        return df.iloc[0:0]
    return df.loc[~df["folder_name"].map(has_folder)].copy()


def repo_relative(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)
