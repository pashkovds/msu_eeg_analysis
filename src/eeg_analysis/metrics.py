from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np
from numpy.typing import ArrayLike
from scipy import signal

DEFAULT_BANDS: dict[str, tuple[float, float]] = {
    "delta": (1.0, 4.0),
    "theta": (4.0, 8.0),
    "alpha": (8.0, 13.0),
    "beta": (13.0, 30.0),
    "gamma": (30.0, 100.0),
}


def trapz(y: ArrayLike, x: ArrayLike) -> float | np.ndarray:
    y_arr = np.asarray(y)
    x_arr = np.asarray(x)
    if hasattr(np, "trapezoid"):
        return np.trapezoid(y_arr, x_arr)
    return np.trapz(y_arr, x_arr)


def rms(data: ArrayLike, axis: int = -1) -> np.ndarray:
    arr = np.asarray(data, dtype=float)
    return np.sqrt(np.mean(np.square(arr), axis=axis))


def snr(signal_rms: ArrayLike, noise_rms: ArrayLike) -> np.ndarray:
    signal_arr = np.asarray(signal_rms, dtype=float)
    noise_arr = np.asarray(noise_rms, dtype=float)
    return signal_arr / np.clip(noise_arr, 1e-20, None)


def welch_psd(
    data: ArrayLike,
    sfreq: float,
    fmin: float = 1.0,
    fmax: float = 80.0,
    n_fft: int = 2048,
) -> tuple[np.ndarray, np.ndarray]:
    """Welch PSD for array of shape (n_channels, n_times)."""
    arr = np.atleast_2d(np.asarray(data, dtype=float))
    nperseg = int(min(n_fft, arr.shape[-1]))
    freqs, psd = signal.welch(
        arr,
        fs=sfreq,
        nperseg=nperseg,
        axis=-1,
    )
    mask = (freqs >= fmin) & (freqs <= fmax)
    return freqs[mask], psd[:, mask]


def band_power(
    freqs: ArrayLike,
    psd: ArrayLike,
    bands: Mapping[str, Sequence[float]] | None = None,
    relative: bool = True,
) -> dict[str, np.ndarray]:
    freqs_arr = np.asarray(freqs, dtype=float)
    psd_arr = np.atleast_2d(np.asarray(psd, dtype=float))
    used_bands = bands or DEFAULT_BANDS
    total = np.asarray(trapz(psd_arr, freqs_arr), dtype=float)
    total = np.clip(total, 1e-30, None)
    out: dict[str, np.ndarray] = {}
    for name, (fmin, fmax) in used_bands.items():
        mask = (freqs_arr >= fmin) & (freqs_arr <= fmax)
        if not np.any(mask):
            out[name] = np.zeros(psd_arr.shape[0])
            continue
        power = np.asarray(trapz(psd_arr[:, mask], freqs_arr[mask]), dtype=float)
        out[name] = power / total if relative else power
    return out


def mean_pairwise_abs_corr(data: ArrayLike) -> np.ndarray:
    """Mean absolute correlation of each channel with every other channel."""
    arr = np.atleast_2d(np.asarray(data, dtype=float))
    n = arr.shape[0]
    if n < 2:
        return np.zeros(n)
    std = arr.std(axis=1, keepdims=True)
    arr = np.where(std < 1e-20, arr + 1e-12 * np.linspace(0, 1, arr.shape[1]), arr)
    with np.errstate(invalid="ignore", divide="ignore"):
        corr = np.corrcoef(arr)
    np.fill_diagonal(corr, np.nan)
    with np.errstate(invalid="ignore"):
        return np.nanmean(np.abs(corr), axis=1)


def mean_and_sd(values: ArrayLike) -> tuple[float, float]:
    arr = np.asarray(values, dtype=float)
    if arr.size == 0:
        return float("nan"), float("nan")
    return float(np.mean(arr)), float(np.std(arr, ddof=0))
