from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from eeg_analysis.channels import normalize_channel
from eeg_analysis.io.catalogs import load_catalog
from eeg_analysis.metrics import rms, trapz, welch_psd
from eeg_analysis.plotting import plot_group_psd, plot_psd_heatmap, plot_rms_by_group
from eeg_analysis.pipelines.base import BatchPipeline, RecordingJob
from eeg_analysis.preprocess import drop_bad_channels
from eeg_analysis.qc import compute_channel_metrics, qc_rows_for_recording, score_channels


class FemalesPipeline(BatchPipeline):
    """Sex comparison + automatic filling of the channel-QC table."""

    name = "females"
    catalog_name = "females"

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.qc_table = load_catalog(self.config.get("qc_table", "channel_qc"))
        self.channel_rows: list[dict[str, Any]] = []

    def channels_for(self, job: RecordingJob) -> list[str] | None:
        rat = job.row.get("rat_name")
        day = job.row.get("day")
        if rat is None or (isinstance(day, float) and np.isnan(day)):
            return None
        subset = qc_rows_for_recording(self.qc_table, str(rat), int(day))
        names = [ch for ch in subset["channel"].tolist() if ch]
        return names or None

    def process_raw(self, raw, job: RecordingJob) -> dict[str, Any]:
        target = self.channels_for(job)
        picked, keep, bads = drop_bad_channels(
            raw,
            job.row.get("bad_channels"),
            target=target,
        )
        data = picked.get_data()
        sfreq = float(picked.info["sfreq"])
        psd_cfg = self.config.get("psd", {})
        freqs, psd = welch_psd(
            data,
            sfreq=sfreq,
            fmin=float(psd_cfg.get("fmin", 1)),
            fmax=float(psd_cfg.get("fmax", 80)),
            n_fft=int(psd_cfg.get("n_fft", 2048)),
        )
        total_uv2 = np.asarray(trapz(psd, freqs), dtype=float) * 1e12
        metrics = compute_channel_metrics(data, sfreq)
        metrics.insert(0, "channel", [normalize_channel(ch) for ch in keep])
        impedance = None
        qc_subset = pd.DataFrame()
        if job.row.get("rat_name") is not None and pd.notna(job.row.get("day")):
            qc_subset = qc_rows_for_recording(self.qc_table, str(job.row["rat_name"]), int(job.row["day"]))
            day_key = 1 if int(job.row["day"]) == 1 else 28
            z_col = f"impedance_day{day_key}"
            if z_col in qc_subset.columns and not qc_subset.empty:
                impedance = qc_subset.set_index("channel")[z_col]
                metrics = metrics.set_index("channel")
                aligned = impedance.reindex(metrics.index)
                scored = score_channels(
                    metrics.reset_index(drop=True),
                    impedance=aligned.reset_index(drop=True),
                    impedance_bad_threshold=float(self.config.get("impedance_bad_threshold", 1.0)),
                    psd_low_fraction=float(self.config.get("psd_low_fraction", 0.05)),
                    correlation_bad_threshold=float(self.config.get("correlation_bad_threshold", 0.05)),
                )
                scored.insert(0, "channel", metrics.index.tolist())
            else:
                scored = score_channels(metrics)
        else:
            scored = score_channels(metrics)

        mean_psd = psd.mean(axis=0)
        mean_psd_db = 10 * np.log10(mean_psd + 1e-30)
        heatmap_path = self.output_dir / "heatmaps" / f"{job.row.get('rat_name', 'rat')}_day{job.row.get('day', '')}.png"
        plot_psd_heatmap(freqs, 10 * np.log10(psd + 1e-30), keep, heatmap_path)

        for _, ch_row in scored.iterrows():
            self.channel_rows.append(
                {
                    "rat_name": job.row.get("rat_name"),
                    "day": job.row.get("day"),
                    "gender": job.row.get("gender"),
                    "folder_name": job.folder_name,
                    "channel": ch_row.get("channel"),
                    "psd_1_80_uv2": ch_row.get("psd_1_80_uv2"),
                    "rms_uv": ch_row.get("rms_uv"),
                    "correlation": ch_row.get("correlation"),
                    "qc_label": ch_row.get("qc_label"),
                    "qc_reason": ch_row.get("qc_reason"),
                }
            )

        return {
            "n_good_channels": len(keep),
            "good_channels": ",".join(keep),
            "dropped_channels": ",".join(bads),
            "rms": float(np.mean(rms(data * 1e6, axis=-1))),
            "mean_psd_1_80_uv2": float(np.mean(total_uv2)),
            "n_auto_bad": int((scored["qc_label"] == "BAD").sum()),
            "freqs": freqs.tolist(),
            "psd": mean_psd.tolist(),
            "psd_db": mean_psd_db.tolist(),
        }

    def after_batch(self, results: pd.DataFrame) -> None:
        channels = pd.DataFrame(self.channel_rows)
        if not channels.empty:
            channels.to_csv(self.output_dir / "channel_metrics.csv", index=False)
            self._write_qc_table(channels)
        ok = results[results["status"] == "ok"].copy()
        if ok.empty:
            return
        if "gender" in ok.columns:
            plot_rms_by_group(ok, "gender", self.output_dir / "rms_by_sex.png")
            grouped: dict[tuple[str, int], np.ndarray] = {}
            freqs = None
            for (gender, day), subset in ok.groupby(["gender", "day"]):
                psds = [np.asarray(p, dtype=float) for p in subset["psd"].tolist() if isinstance(p, list)]
                if not psds:
                    continue
                min_len = min(len(p) for p in psds)
                grouped[(str(gender), int(day))] = np.stack([p[:min_len] for p in psds])
                if freqs is None:
                    freqs = np.asarray(subset.iloc[0]["freqs"], dtype=float)[:min_len]
            if freqs is not None and grouped:
                plot_group_psd(
                    freqs,
                    grouped,
                    self.output_dir / "psd_by_sex_day.png",
                    ylabel="PSD (V²/Hz)",
                )

    def _write_qc_table(self, channels: pd.DataFrame) -> None:
        filled = self.qc_table.copy()
        for col in (
            "visual_qc_day1",
            "visual_qc_day28",
            "reason_day1",
            "reason_day28",
        ):
            if col in filled.columns:
                filled[col] = filled[col].astype(object)
        for _, row in channels.iterrows():
            day = row["day"]
            if pd.isna(day):
                continue
            day_key = 1 if int(day) == 1 else 28
            mask = (filled["rat_name"] == row["rat_name"]) & (
                filled[f"channel_day{day_key}"].map(normalize_channel) == row["channel"]
            )
            filled.loc[mask, f"psd_day{day_key}"] = row["psd_1_80_uv2"]
            filled.loc[mask, f"rms_day{day_key}"] = row["rms_uv"]
            filled.loc[mask, f"correlation_day{day_key}"] = row["correlation"]
            filled.loc[mask, f"visual_qc_day{day_key}"] = row["qc_label"]
            filled.loc[mask, f"reason_day{day_key}"] = row["qc_reason"]
        filled.to_csv(self.output_dir / "channel_qc_filled.csv", index=False)
        filled.to_excel(self.output_dir / "channel_qc_filled.xlsx", index=False)
