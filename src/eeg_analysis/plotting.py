from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns


def savefig(path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    plt.tight_layout()
    plt.savefig(path, dpi=150)
    plt.close()
    return path


def plot_new_electrode_bars(df: pd.DataFrame, output_dir: Path) -> list[Path]:
    """Bar plots of RMS / noise / SNR by condition, one hue per rat."""
    sns.set_theme(style="whitegrid")
    target = ["Газан", "Савелий", "Тарталья"]
    plot_df = df[df["rat_name"].isin(target)].copy()
    metrics = [
        ("rms_mean", "rms_sd", "RMS (µV)"),
        ("noise_mean", "noise_sd", "Noise RMS (µV)"),
        ("snr_mean", "snr_sd", "SNR"),
    ]
    written = []
    conditions = sorted(plot_df["condition"].dropna().unique())
    x = np.arange(len(conditions))
    width = 0.25
    colors = ["#4c72b0", "#55a868", "#c44e52"]
    for metric, sd_col, ylabel in metrics:
        fig, ax = plt.subplots(figsize=(9, 5))
        for i, rat in enumerate(target):
            means, errors = [], []
            for cond in conditions:
                sub = plot_df[(plot_df["condition"] == cond) & (plot_df["rat_name"] == rat)]
                means.append(float(sub[metric].mean()) if len(sub) else 0.0)
                errors.append(float(sub[sd_col].mean()) if len(sub) and sd_col in sub else 0.0)
            ax.bar(
                x + (i - 1) * width,
                means,
                width,
                yerr=errors,
                label=rat,
                color=colors[i],
                edgecolor="black",
                capsize=4,
            )
        ax.set_xticks(x)
        ax.set_xticklabels(conditions)
        ax.set_xlabel("Condition")
        ax.set_ylabel(ylabel)
        ax.set_title(ylabel)
        ax.legend(title="Rat")
        written.append(savefig(output_dir / f"new_electrodes_{metric}.png"))
        plt.close(fig)
    return written


def plot_group_psd(
    freqs: np.ndarray,
    grouped: dict[tuple[str, int], np.ndarray],
    output_path: Path,
    ylabel: str = "Relative power",
) -> Path:
    plt.figure(figsize=(9, 5))
    styles = {
        ("young", 1): ("#1f77b4", "-"),
        ("young", 28): ("#1f77b4", "--"),
        ("old", 1): ("#d62728", "-"),
        ("old", 28): ("#d62728", "--"),
        ("female", 1): ("#2ca02c", "-"),
        ("female", 28): ("#2ca02c", "--"),
        ("male", 1): ("#4169E1", "-"),
        ("male", 28): ("#4169E1", "--"),
    }
    for key, matrix in grouped.items():
        color, ls = styles.get(key, ("black", "-"))
        mean = matrix.mean(axis=0)
        sem = matrix.std(axis=0) / np.sqrt(max(matrix.shape[0], 1))
        n_freq = min(len(freqs), mean.shape[0])
        plt.plot(freqs[:n_freq], mean[:n_freq], color=color, ls=ls, lw=2, label=f"{key[0]} day {key[1]}")
        plt.fill_between(
            freqs[:n_freq],
            mean[:n_freq] - sem[:n_freq],
            mean[:n_freq] + sem[:n_freq],
            color=color,
            alpha=0.15,
        )
    plt.xlabel("Frequency (Hz)")
    plt.ylabel(ylabel)
    plt.legend()
    plt.grid(alpha=0.3)
    return savefig(output_path)


def plot_psd_heatmap(freqs: np.ndarray, psd_db: np.ndarray, ch_names: list[str], output_path: Path) -> Path:
    plt.figure(figsize=(10, 6))
    plt.imshow(
        psd_db,
        aspect="auto",
        origin="lower",
        extent=[freqs[0], freqs[-1], 0, psd_db.shape[0]],
        cmap="jet",
    )
    plt.colorbar(label="Power (dB)")
    plt.yticks(np.arange(len(ch_names)) + 0.5, ch_names)
    plt.xlabel("Frequency (Hz)")
    plt.ylabel("Channel")
    plt.title("Mean PSD")
    return savefig(output_path)


def plot_rms_by_group(df: pd.DataFrame, group_col: str, output_path: Path) -> Path:
    sns.set_theme(style="whitegrid")
    plt.figure(figsize=(8, 5))
    sns.boxplot(data=df, x="day", y="rms", hue=group_col)
    plt.ylabel("RMS (µV)")
    plt.title("RMS by group and day")
    return savefig(output_path)
