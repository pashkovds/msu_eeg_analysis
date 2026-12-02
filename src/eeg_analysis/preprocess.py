from __future__ import annotations

from collections.abc import Sequence

import mne
import numpy as np

from eeg_analysis.channels import good_channels, parse_channel_list

# Coordinates from the original notebooks, in the array plane (mm-like units).
_RAW_ELECTRODE_XY: dict[str, tuple[float, float]] = {
    "CH1": (1.25, 0.433),
    "CH2": (0.25, 0.433),
    "CH3": (2.0, 0.0),
    "CH4": (1.5, 0.0),
    "CH5": (1.0, 0.0),
    "CH6": (0.5, 0.0),
    "CH7": (0.0, 0.0),
    "CH8": (-0.25, 0.433),
    "CH9": (0.0, 0.86),
    "CH10": (0.5, 0.86),
    "CH11": (1.0, 0.86),
    "CH12": (1.5, 0.86),
    "CH13": (2.0, 0.86),
    "CH14": (0.75, 0.433),
    "CH15": (1.75, 0.433),
    "CH16": (2.25, 0.433),
    "CH17": (3.0, 0.433),
}

# Fiducials copied from the notebooks (metres after /1000).
_NAS = (4.02e-3, 81.26e-3, -6.73e-3)
_LPA = (74.22e-3, -23.21e-3, -56.93e-3)
_RPA = (-77.89e-3, -15.74e-3, -33.50e-3)


def electrode_positions() -> dict[str, dict[str, float]]:
    xs = np.array([xy[0] for xy in _RAW_ELECTRODE_XY.values()])
    ys = np.array([xy[1] for xy in _RAW_ELECTRODE_XY.values()])
    x_mean, y_mean = float(xs.mean()), float(ys.mean())
    return {
        name: {"x": float(x - x_mean), "y": float(y - y_mean)}
        for name, (x, y) in _RAW_ELECTRODE_XY.items()
    }


def make_montage() -> mne.channels.DigMontage:
    pos = electrode_positions()
    ch_pos = {name: (d["x"], 2 * d["y"], 0.0) for name, d in pos.items()}
    return mne.channels.make_dig_montage(
        ch_pos=ch_pos,
        nasion=_NAS,
        lpa=_LPA,
        rpa=_RPA,
        coord_frame="head",
    )


def drop_bad_channels(raw, bad_channels: object, target: Sequence[str] | None = None):
    bads = parse_channel_list(bad_channels)
    keep = good_channels(raw.ch_names, bads, target=target)
    if not keep:
        raise ValueError("No usable channels left after dropping the bad list")
    return raw.copy().pick(keep), keep, bads


def bandpass(raw, l_freq: float | None, h_freq: float | None, picks=None, verbose: bool = False):
    return raw.copy().filter(l_freq=l_freq, h_freq=h_freq, picks=picks, verbose=verbose)


def notch(raw, freqs: Sequence[float], verbose: bool = False):
    nyquist = raw.info["sfreq"] / 2.0
    keep = [f for f in freqs if 0 < f < nyquist]
    if not keep:
        return raw.copy()
    return raw.copy().notch_filter(freqs=keep, method="fir", phase="zero", verbose=verbose)


def apply_car(raw, verbose: bool = False):
    """Average reference. Falls back to the diploma SEEG workaround if needed."""
    out = raw.copy()
    if len(out.ch_names) < 2:
        return out
    try:
        return out.set_eeg_reference(
            ref_channels="average",
            projection=False,
            verbose=verbose,
        )
    except ValueError:
        out.set_channel_types({ch: "seeg" for ch in out.ch_names})
        try:
            with out.info._unlock():
                out.info["custom_ref_applied"] = 0
        except Exception:
            pass
        return out.set_eeg_reference(
            ref_channels="average",
            ch_type="seeg",
            projection=False,
            verbose=verbose,
        )


def resample(raw, sfreq: float, verbose: bool = False):
    if abs(raw.info["sfreq"] - sfreq) < 1e-6:
        return raw.copy()
    return raw.copy().resample(sfreq=sfreq, verbose=verbose)
