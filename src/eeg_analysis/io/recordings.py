from __future__ import annotations

from pathlib import Path

import mne
import numpy as np

from eeg_analysis.preprocess import electrode_positions, make_montage

RECORD_NODE_GLOB = "Record Node *"
DEFAULT_SFREQ = 30_000.0
CHANNEL_NAMES = [f"CH{i}" for i in range(1, 18)]


def find_record_node(directory: Path | str, glob_pattern: str = RECORD_NODE_GLOB) -> Path:
    root = Path(directory)
    if not root.exists():
        raise FileNotFoundError(f"Recording directory does not exist: {root}")
    if root.name.lower().startswith("record node"):
        return root
    matches = sorted(p for p in root.rglob("*") if p.is_dir() and p.name.lower().startswith("record node"))
    if not matches:
        # glob_pattern kept for config compatibility
        matches = sorted(root.glob(glob_pattern))
    if not matches:
        raise FileNotFoundError(f"No Open Ephys Record Node under {root}")
    return matches[0]


def load_raw(
    directory: Path | str,
    data_normalizer: float = 1.95e-7,
    recording_number: int = 1,
    sfreq: float = DEFAULT_SFREQ,
    verbose: bool = False,
):
    """Load an Open Ephys session as an MNE Raw object."""
    try:
        from open_ephys.analysis import Session
    except ImportError as exc:
        raise ImportError(
            "open-ephys-python-tools is required to read real recordings. "
            "Install it with: pip install 'eeg-analysis[openephys]'"
        ) from exc

    record_node = find_record_node(directory)
    session = Session(str(record_node))
    recording = session.recordings[recording_number - 1]
    continuous = recording.continuous[0]
    n_samples = continuous.timestamps.shape[0]
    data = continuous.get_samples(start_sample_index=0, end_sample_index=n_samples)
    data = data * data_normalizer

    electrode_names = set(electrode_positions())
    channel_infos = recording.info["continuous"][0]["channels"]
    keep = [
        i
        for i, info in enumerate(channel_infos)
        if info["channel_name"] in electrode_names
    ]
    ch_names = [channel_infos[i]["channel_name"] for i in keep]
    info = mne.create_info(ch_names, sfreq=sfreq, ch_types=["eeg"] * len(ch_names))
    raw = mne.io.RawArray(data[:, keep].T, info, verbose=verbose)
    raw.set_montage(make_montage(), verbose=verbose)
    return raw


def make_synthetic_raw(
    duration_s: float = 8.0,
    sfreq: float = 2000.0,
    bad_channels: list[str] | None = None,
    seed: int = 0,
):
    """Small synthetic 17-channel LFP/MUA-like signal for tests and demos."""
    rng = np.random.default_rng(seed)
    n_times = int(duration_s * sfreq)
    t = np.arange(n_times) / sfreq
    data = []
    dead = set(bad_channels or [])
    for i, name in enumerate(CHANNEL_NAMES):
        if name in dead:
            data.append(rng.normal(0, 1e-8, size=n_times))
            continue
        theta = 40e-6 * np.sin(2 * np.pi * 6.0 * t + i * 0.1)
        gamma = 8e-6 * np.sin(2 * np.pi * 40.0 * t)
        mua = 4e-6 * np.sin(2 * np.pi * 800.0 * t)
        noise = rng.normal(0, 2e-6, size=n_times)
        data.append(theta + gamma + mua + noise)
    info = mne.create_info(CHANNEL_NAMES, sfreq=sfreq, ch_types="eeg")
    raw = mne.io.RawArray(np.vstack(data), info, verbose=False)
    raw.set_montage(make_montage(), verbose=False)
    return raw
