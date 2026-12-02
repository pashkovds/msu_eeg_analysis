# Rat LFP / EEG Analysis

## About

This project computes spectral and amplitude characteristics of local field potentials (LFPs) recorded from 16-channel cortical electrode arrays in rats. Raw data are Open Ephys sessions sampled at 30 kHz. Excel catalogs specify which recordings to process, including the animal, recording day, and channels already identified as bad.

Previously, each analysis lived in a separate Jupyter notebook and had to be run manually for a single session. The project is now a single package: one command processes **every catalog row**, downloads recordings as needed, computes metrics, and saves a results table and plots.

The original notebooks are preserved in `old_version/` as an archive. They are not needed for new analyses.

This work was funded by the Institute for Artificial Intelligence at Lomonosov Moscow State University within the “Development of Invasive Brain–Computer Interfaces” research group.

## Why Three Analyses?

The recordings come from the same acquisition setup (`setup415_v2510`), but address different questions.

### 1. New Graphene Electrodes

This analysis compares new electrode arrays (rats Gazan, Saveliy, and Tartaglia; four conditions each) with older arrays. The question is whether the new arrays capture multi-unit activity without introducing more noise.

Rather than cortical rhythms, this analysis measures the signal-to-noise ratio in the high-frequency range:

- **MUA** — 300–6000 Hz band, RMS in microvolts;
- **Noise** — from 6500 Hz to just below the Nyquist frequency, also measured as RMS;
- **SNR** = RMS<sub>MUA</sub> / RMS<sub>noise</sub>.

The mean and SD are computed across usable channels CH1–CH8, excluding `bad_channels`. CH9–CH17 are almost always disabled in these recordings: they belong to the second connector or the reference.

The catalog contains 15 rows. Three rows for older arrays (8ЭМ, 10ЭМ, 13ЭМ) have no recording paths.

### 2. Young and Old Rats

This analysis compares LFPs from young and old animals on the implantation day (day 1) and approximately one month later (day 28). It is a rewrite of a thesis draft: the original notebook mixed several incompatible pipelines, while the package retains one consistent LFP pipeline.

After excluding bad channels, the pipeline performs:

1. Downsampling to 500 Hz;
2. Band-pass filtering at 0.1–200 Hz, with notch filters at 50/60 Hz and their harmonics;
3. Common average referencing (CAR);
4. Per-channel RMS calculation;
5. Power spectral density estimation over 1–45 Hz, normalized by its frequency integral (relative power rather than absolute voltage-based values);
6. Relative band power calculation: delta 1–4, theta 4–8, alpha 8–13, beta 13–30, and gamma 30–100 Hz.

This compares spectral shape across age groups and recording days rather than differences in overall signal amplitude. The catalog contains 25 recordings; not every animal has recordings from both days. Bad channels have already been annotated manually, and the code respects those annotations.

### 3. Female and Male Rats: Identifying Bad Channels

A separate task is to distinguish functional channels from failed ones, such as those with broken connections, high impedance, or flat spectra. The draft computed PSD for a single rat and included a GOOD/BAD widget. The package processes **all 30 recordings**.

The `электрофиз_самки.xlsx` spreadsheet contains both females (12ЭД–17ЭД) and males (8ЭМ–49ЭМ). The QC table provides impedance values and channel mappings for day 1 / day 28. For males, day 1 often uses CH9–CH16 and day 28 uses CH1–CH8: the same array after reconnecting the connector.

For each channel, the pipeline computes:

- Integrated Welch PSD over 1–80 Hz (µV²);
- RMS;
- Mean absolute correlation with the other channels;
- A GOOD/BAD label: a channel is marked bad if its impedance is ≥ 1 (in the spreadsheet's units; functional channels are typically 0.001–0.05), its PSD or RMS is below 5% of the recording median, or its correlation is < 0.05.

Results are written to `outputs/females/channel_qc_filled.xlsx`.

## Processing a Single Recording

```
catalog row (rat, day, path, bad channels)
        │
        ├─ missing folder_name  → skip
        │
        ▼
cache at data/cache/<path>  or  download from S3
        │
        ▼
Open Ephys Record Node  →  MNE Raw, CH1–CH17, 30 kHz
        │
        ▼
exclude bad_channels (and keep only the analysis's target channels)
        │
        ▼
analysis-specific filters / referencing / metrics
        │
        ▼
row in outputs/<analysis>/results.csv  + plots
```

If a session fails, the error is written to the `error` column and processing continues. The default ADC scale is 0.195 µV/bit (Intan). For the thesis LFP analysis, the configuration retains the original scale of `1e-6/20` so that results remain comparable with the draft.

For parameter details, see [docs/analyses.md](docs/analyses.md), [docs/pipeline.md](docs/pipeline.md), and [docs/data.md](docs/data.md).

Without access to S3 or the recordings themselves, the code processes the same experiment list from the catalogs but uses generated signals instead of Open Ephys data (`demo` or `run --synthetic`). Once access is available—through credentials in `.env` or files in `data/cache/`—`run` without `--synthetic` processes real sessions rather than synthetic data.

## Getting Started

Python 3.10+ is required.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[openephys,dev]"
cp .env.example .env
```

Set the S3 endpoint, bucket, and credentials in `.env`. Never commit them to the repository. Credentials are not needed if the Record Node is already available in `data/cache/<folder_name>/`.

Preview the processing plan from the catalogs:

```bash
python -m eeg_analysis plan
```

Without access to recordings (synthetic signals):

```bash
python -m eeg_analysis demo --limit 2
```

With access to S3 or files in `data/cache/` (real sessions):

```bash
python -m eeg_analysis run --analysis all
python -m eeg_analysis run --analysis new-electrodes
python -m eeg_analysis run --analysis age-groups
python -m eeg_analysis run --analysis females
```

`--limit N` processes the first N catalog rows. `--synthetic` uses generated signals without Open Ephys data. `--drop-cache` deletes the cached session after processing.

Outputs include `outputs/<analysis>/results.csv`, plots, and, for QC, `channel_qc_filled.xlsx`. For command details, see [docs/cli.md](docs/cli.md).

## Repository Structure

```
configs/                 filter frequencies, bands, catalog paths
data/catalogs/           recording catalogs (CSV + XLSX)
data/cache/              downloaded sessions, not tracked by git
docs/                    installation, tables, pipelines, CLI
notebooks/               lightweight examples that call the package
outputs/                 analysis outputs, not tracked by git
src/eeg_analysis/        source code
  io/                    catalogs, S3, Open Ephys → MNE
  pipelines/             the three analyses
  metrics.py, qc.py      RMS, PSD, SNR, channel QC heuristics
tests/
old_version/             original notebooks and Excel spreadsheets
```

| Catalog | Analysis | Recordings with paths |
| --- | --- | --- |
| `data/catalogs/new_electrodes.csv` | Graphene arrays | 12 of 15 |
| `data/catalogs/age_groups.csv` | Young / old rats | 25 |
| `data/catalogs/sex_recordings.csv` | Female and male rats | 30 |
| `data/catalogs/channel_qc.csv` | Per-channel impedance and QC | 136 channel rows |

The original Excel spreadsheets, with Russian filenames, are stored in `old_version/data/`.

## Secrets and Personal Data

S3 credentials are read **only** from environment variables: `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, and `S3_SECRET_ACCESS_KEY`.

## License

This project is licensed under the [MIT License](LICENSE).
