from __future__ import annotations

import argparse
import sys

import pandas as pd

from eeg_analysis.config import REPO_ROOT, load_config
from eeg_analysis.io.catalogs import CATALOG_FILES, catalog_summary
from eeg_analysis.io.s3 import S3Store
from eeg_analysis.pipelines import PIPELINES
from eeg_analysis.pipelines.base import skipped_rows

ANALYSIS_CONFIGS = {
    "new-electrodes": "configs/new_electrodes.yaml",
    "age-groups": "configs/age_groups.yaml",
    "females": "configs/females.yaml",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="eeg-analysis",
        description="Batch-process rat EEG/LFP recordings listed in the Excel catalogs.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    plan = sub.add_parser("plan", help="Show which recordings would be processed")
    plan.add_argument(
        "--analysis",
        choices=["all", *PIPELINES],
        default="all",
    )

    run = sub.add_parser("run", help="Process every recording in a catalog")
    run.add_argument("--analysis", choices=["all", *PIPELINES], default="all")
    run.add_argument("--limit", type=int, default=None, help="Process only the first N recordings")
    run.add_argument(
        "--synthetic",
        action="store_true",
        help="Use generated signals instead of Open Ephys / S3 data",
    )
    run.add_argument(
        "--drop-cache",
        action="store_true",
        help="Delete each downloaded session after it is processed",
    )

    demo = sub.add_parser("demo", help="Run all analyses on synthetic data")
    demo.add_argument("--limit", type=int, default=None)

    return parser


def make_s3(config: dict) -> S3Store:
    s3 = config["s3"]
    return S3Store(
        endpoint_url=s3.get("endpoint_url"),
        bucket=s3.get("bucket"),
        access_key_id=s3.get("access_key_id", ""),
        secret_access_key=s3.get("secret_access_key", ""),
    )


def print_plan(analysis: str) -> None:
    names = list(PIPELINES) if analysis == "all" else [analysis]
    for name in names:
        cfg = load_config(ANALYSIS_CONFIGS[name])
        pipeline_cls = PIPELINES[name]
        pipe = pipeline_cls(cfg, synthetic=True)
        index = pipe.load_index()
        jobs = pipe.jobs()
        skipped = skipped_rows(index)
        print(f"\n=== {name} ===")
        print(f"catalog rows: {len(index)}")
        print(f"will process: {len(jobs)}")
        print(f"skipped (no folder): {len(skipped)}")
        preview = pd.DataFrame([{"folder": j.folder_name, **{k: j.row.get(k) for k in ('rat_name', 'age', 'gender', 'day', 'condition') if k in j.row}} for j in jobs])
        if not preview.empty:
            print(preview.to_string(index=False))
        if not skipped.empty:
            cols = [c for c in ("rat_name", "group", "condition") if c in skipped.columns]
            print("skipped:")
            print(skipped[cols].to_string(index=False) if cols else skipped.head().to_string(index=False))


def run_analysis(name: str, *, synthetic: bool, limit: int | None, keep_cache: bool) -> pd.DataFrame:
    cfg = load_config(ANALYSIS_CONFIGS[name])
    s3 = make_s3(cfg)
    pipeline_cls = PIPELINES[name]
    pipe = pipeline_cls(
        cfg,
        s3=s3 if (s3.configured and not synthetic) else None,
        synthetic=synthetic,
        keep_cache=keep_cache,
    )
    if not synthetic and pipe.s3 is None:
        missing = [j.folder_name for j in pipe.jobs() if not pipe.local_dir_for(j.folder_name).exists()]
        if missing:
            raise SystemExit(
                f"{name}: {len(missing)} recordings are not cached and S3 keys are missing.\n"
                "Put keys in .env, download the sessions into data/cache/, or pass --synthetic."
            )
    print(f"\nRunning {name} ({len(pipe.jobs()) if limit is None else min(limit, len(pipe.jobs()))} recordings)")
    results = pipe.run(limit=limit)
    n_ok = int((results["status"] == "ok").sum())
    n_err = int((results["status"] == "error").sum())
    print(f"done: {n_ok} ok, {n_err} errors -> {pipe.output_dir}")
    if n_err:
        print(results.loc[results["status"] == "error", ["folder_name", "error"]].to_string(index=False))
    return results


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "plan":
        print("Project root:", REPO_ROOT)
        for key, rel in CATALOG_FILES.items():
            info = catalog_summary(key)
            print(f"  {key}: {info['n_processable']}/{info['n_rows']} processable  ({rel})")
        print_plan(args.analysis)
        return 0
    if args.command == "demo":
        names = list(PIPELINES)
        for name in names:
            run_analysis(name, synthetic=True, limit=args.limit, keep_cache=True)
        print("\nDemo outputs are under outputs/")
        return 0
    if args.command == "run":
        names = list(PIPELINES) if args.analysis == "all" else [args.analysis]
        for name in names:
            run_analysis(
                name,
                synthetic=args.synthetic,
                limit=args.limit,
                keep_cache=not args.drop_cache,
            )
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
