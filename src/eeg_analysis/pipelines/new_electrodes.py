from __future__ import annotations

from typing import Any

import pandas as pd

from eeg_analysis.metrics import mean_and_sd, rms, snr
from eeg_analysis.plotting import plot_new_electrode_bars
from eeg_analysis.pipelines.base import BatchPipeline
from eeg_analysis.preprocess import bandpass, drop_bad_channels


class NewElectrodesPipeline(BatchPipeline):
    """MUA RMS, high-frequency noise RMS and SNR for graphene plates."""

    name = "new_electrodes"
    catalog_name = "new_electrodes"

    def process_raw(self, raw, job) -> dict[str, Any]:
        target = self.config.get("target_channels") or [f"CH{i}" for i in range(1, 9)]
        picked, keep, bads = drop_bad_channels(raw, job.row.get("bad_channels"), target=target)
        sfreq = float(picked.info["sfreq"])
        mua_lo, mua_hi = self.config.get("mua_band", [300, 6000])
        mua_hi = min(float(mua_hi), sfreq / 2.0 - 1.0)
        noise_lo = float(self.config.get("noise_band_low", 6500))
        noise_hi = sfreq / 2.0 - float(self.config.get("nyquist_margin", 100))
        if noise_lo >= noise_hi:
            # Synthetic/low-rate data: use the top 20% of Nyquist as "noise".
            noise_lo = 0.8 * (sfreq / 2.0)
            noise_hi = sfreq / 2.0 - 1.0
        mua = bandpass(picked, float(mua_lo), mua_hi, verbose=False)
        noise = bandpass(picked, noise_lo, noise_hi, verbose=False)
        mua_uv = mua.get_data() * 1e6
        noise_uv = noise.get_data() * 1e6
        rms_mua = rms(mua_uv, axis=-1)
        rms_noise = rms(noise_uv, axis=-1)
        snr_vals = snr(rms_mua, rms_noise)
        rms_mean, rms_sd = mean_and_sd(rms_mua)
        noise_mean, noise_sd = mean_and_sd(rms_noise)
        snr_mean, snr_sd = mean_and_sd(snr_vals)
        return {
            "n_good_channels": len(keep),
            "good_channels": ",".join(keep),
            "dropped_channels": ",".join(bads),
            "rms_mean": rms_mean,
            "rms_sd": rms_sd,
            "noise_mean": noise_mean,
            "noise_sd": noise_sd,
            "snr_mean": snr_mean,
            "snr_sd": snr_sd,
            "per_channel_rms": rms_mua.tolist(),
            "per_channel_snr": snr_vals.tolist(),
        }

    def after_batch(self, results: pd.DataFrame) -> None:
        ok = results[results["status"] == "ok"]
        if ok.empty:
            return
        plot_new_electrode_bars(ok, self.output_dir)
        summary = (
            ok.groupby(["rat_name", "condition"], dropna=False)[
                ["rms_mean", "noise_mean", "snr_mean"]
            ]
            .mean()
            .reset_index()
        )
        summary.to_csv(self.output_dir / "summary_by_rat_condition.csv", index=False)
