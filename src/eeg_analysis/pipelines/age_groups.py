from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from eeg_analysis.metrics import DEFAULT_BANDS, band_power, rms, trapz, welch_psd
from eeg_analysis.plotting import plot_group_psd, plot_rms_by_group
from eeg_analysis.pipelines.base import BatchPipeline, RecordingJob
from eeg_analysis.preprocess import apply_car, drop_bad_channels, notch, resample


class AgeGroupsPipeline(BatchPipeline):
    """Young vs old rats, day 1 vs day 28. Cleaned diploma LFP pipeline."""

    name = "age_groups"
    catalog_name = "age_groups"

    def process_raw(self, raw, job: RecordingJob) -> dict[str, Any]:
        picked, keep, bads = drop_bad_channels(raw, job.row.get("bad_channels"))
        sfreq_out = float(self.config.get("resample_hz", 500))
        work = resample(picked, sfreq_out, verbose=False)
        lfp_lo, lfp_hi = self.config.get("lfp_band", [0.1, 200])
        lfp_hi = min(float(lfp_hi), work.info["sfreq"] / 2.0 - 1.0)
        duration_s = float(work.n_times) / float(work.info["sfreq"])
        # A 0.1 Hz FIR kernel is longer than a short synthetic snippet.
        l_freq = float(lfp_lo) if duration_s >= 20 else max(float(lfp_lo), 1.0)
        work = work.filter(
            l_freq=l_freq,
            h_freq=lfp_hi,
            method="fir",
            phase="zero",
            verbose=False,
        )
        work = notch(work, self.config.get("notch_freqs", [50, 60, 100, 120, 150, 180]), verbose=False)
        if self.config.get("apply_car", True):
            work = apply_car(work, verbose=False)
        data = work.get_data()
        data_uv = data * 1e6
        rms_val = float(np.mean(rms(data_uv, axis=-1)))
        psd_cfg = self.config.get("psd", {})
        fmin = float(psd_cfg.get("fmin", 1))
        fmax = float(psd_cfg.get("fmax", 45))
        freqs, psd = welch_psd(data, sfreq=work.info["sfreq"], fmin=fmin, fmax=fmax)
        psd_mean = psd.mean(axis=0)
        if self.config.get("normalize_psd", True):
            denom = float(trapz(psd_mean, freqs))
            psd_mean = psd_mean / max(denom, 1e-30)
        bands = band_power(freqs, psd_mean[np.newaxis, :], bands=DEFAULT_BANDS, relative=True)
        result = {
            "n_good_channels": len(keep),
            "good_channels": ",".join(keep),
            "dropped_channels": ",".join(bads),
            "rms": rms_val,
            "freqs": freqs.tolist(),
            "psd": psd_mean.tolist(),
        }
        for name, values in bands.items():
            result[f"rel_{name}"] = float(values[0])
        return result

    def after_batch(self, results: pd.DataFrame) -> None:
        ok = results[results["status"] == "ok"].copy()
        if ok.empty:
            return
        plot_rms_by_group(ok, "age", self.output_dir / "rms_by_age.png")
        grouped: dict[tuple[str, int], np.ndarray] = {}
        freqs = None
        for (age, day), subset in ok.groupby(["age", "day"]):
            psds = [np.asarray(p, dtype=float) for p in subset["psd"].tolist() if isinstance(p, list)]
            if not psds:
                continue
            min_len = min(len(p) for p in psds)
            grouped[(str(age), int(day))] = np.stack([p[:min_len] for p in psds])
            if freqs is None:
                freqs = np.asarray(subset.iloc[0]["freqs"], dtype=float)[:min_len]
        if freqs is not None and grouped:
            plot_group_psd(freqs, grouped, self.output_dir / "psd_by_age_day.png")
        band_cols = [c for c in ok.columns if c.startswith("rel_")]
        if band_cols:
            ok.groupby(["age", "day"], dropna=False)[band_cols + ["rms"]].mean().reset_index().to_csv(
                self.output_dir / "band_means.csv", index=False
            )
