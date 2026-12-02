from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from eeg_analysis.channels import normalize_channel
from eeg_analysis.metrics import mean_pairwise_abs_corr, rms, trapz, welch_psd


@dataclass
class ChannelFlags:
    high_impedance: bool
    low_psd: bool
    low_correlation: bool
    low_rms: bool

    @property
    def is_bad(self) -> bool:
        return any(
            (self.high_impedance, self.low_psd, self.low_correlation, self.low_rms)
        )

    def reasons(self) -> list[str]:
        labels = []
        if self.high_impedance:
            labels.append("high_impedance")
        if self.low_psd:
            labels.append("low_psd")
        if self.low_correlation:
            labels.append("low_correlation")
        if self.low_rms:
            labels.append("low_rms")
        return labels


def compute_channel_metrics(data_volts: np.ndarray, sfreq: float) -> pd.DataFrame:
    """Per-channel QC metrics used to fill the females/males table."""
    data_uv = np.atleast_2d(data_volts) * 1e6
    freqs, psd = welch_psd(data_volts, sfreq=sfreq, fmin=1.0, fmax=80.0)
    # V^2/Hz integrated over 1-80 Hz, then converted to µV^2.
    total_psd = np.asarray(trapz(psd, freqs), dtype=float) * 1e12
    rms_uv = rms(data_uv, axis=-1)
    corr = mean_pairwise_abs_corr(data_uv)
    return pd.DataFrame(
        {
            "psd_1_80_uv2": total_psd,
            "rms_uv": rms_uv,
            "correlation": corr,
        }
    )


def score_channels(
    metrics: pd.DataFrame,
    impedance: pd.Series | None = None,
    impedance_bad_threshold: float = 1.0,
    psd_low_fraction: float = 0.05,
    correlation_bad_threshold: float = 0.05,
    rms_low_fraction: float = 0.05,
) -> pd.DataFrame:
    """Flag likely-dead channels from impedance + computed metrics.

    This is a heuristic, not a replacement for visual QC. High impedance
    in the source table (values around 1-16 vs typical 0.001-0.05) is the
    strongest automatic cue.
    """
    out = metrics.copy()
    psd_median = float(np.nanmedian(out["psd_1_80_uv2"])) if len(out) else np.nan
    rms_median = float(np.nanmedian(out["rms_uv"])) if len(out) else np.nan
    flags = []
    for idx, row in out.iterrows():
        z = None if impedance is None else impedance.loc[idx] if idx in impedance.index else None
        high_z = False
        if z is not None and pd.notna(z):
            high_z = float(z) >= impedance_bad_threshold
        low_psd = (
            pd.notna(row["psd_1_80_uv2"])
            and pd.notna(psd_median)
            and row["psd_1_80_uv2"] < psd_low_fraction * psd_median
        )
        low_corr = pd.notna(row["correlation"]) and row["correlation"] < correlation_bad_threshold
        low_rms = (
            pd.notna(row["rms_uv"])
            and pd.notna(rms_median)
            and row["rms_uv"] < rms_low_fraction * rms_median
        )
        flag = ChannelFlags(high_z, bool(low_psd), bool(low_corr), bool(low_rms))
        flags.append(flag)
    out["qc_label"] = ["BAD" if f.is_bad else "GOOD" for f in flags]
    out["qc_reason"] = [", ".join(f.reasons()) for f in flags]
    return out


def qc_rows_for_recording(qc_df: pd.DataFrame, rat_name: str, day: int) -> pd.DataFrame:
    day_key = 1 if int(day) == 1 else 28
    channel_col = f"channel_day{day_key}"
    subset = qc_df[qc_df["rat_name"] == rat_name].copy()
    subset["channel"] = subset[channel_col].map(normalize_channel)
    subset = subset[subset["channel"].notna()]
    return subset
