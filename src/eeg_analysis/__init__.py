"""Batch EEG/LFP analysis for rat Open Ephys recordings."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("eeg-analysis")
except PackageNotFoundError:
    __version__ = "0.1.0"

__all__ = ["__version__"]
