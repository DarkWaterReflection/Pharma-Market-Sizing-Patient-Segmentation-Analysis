"""Command-line interface: ``pharma-mi``.

Subcommands:
  run        Execute the full pipeline (synthetic by default).
  info       Print the active configuration summary.
  dashboard  Print the command to launch the Streamlit app.
"""

from __future__ import annotations

import argparse
import sys

from pharma_mi.common.config import load_config, load_therapeutic_area
from pharma_mi.common.logging import configure_logging, get_logger

log = get_logger(__name__)


def _cmd_run(args: argparse.Namespace) -> int:
    from pharma_mi.pipeline import run_pipeline

    ctx = run_pipeline(settings_path=args.config, build_charts=not args.no_charts)
    nat = ctx["market"].national.set_index("metric")["base"]
    print("\n=== Pipeline complete ===")
    print(f"TAM: {nat['TAM']:,.0f}  SAM: {nat['SAM']:,.0f}  SOM: {nat['SOM']:,.0f} patients")
    print(f"Forecast champion: {ctx['forecast'].champion}")
    print(f"Segments: k={ctx['segmentation'].chosen_k} (silhouette={ctx['segmentation'].silhouette:.3f})")
    print(f"Report: {ctx['report']['html']}")
    return 0


def _cmd_info(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    ta = load_therapeutic_area(cfg.active_therapeutic_area)
    print(f"Project: {cfg.project_name}")
    print(f"Data mode: {cfg.data_mode}")
    print(f"Therapeutic area: {ta.name} ({ta.short_name}); target class: {ta.target_class}")
    print(f"Seed: {cfg.random_seed}")
    return 0


def _cmd_dashboard(args: argparse.Namespace) -> int:
    print("Launch the dashboard with:\n    streamlit run dashboard/app.py")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pharma-mi", description="Pharma Market Intelligence platform")
    p.add_argument("--config", default=None, help="Path to settings.yaml")
    sub = p.add_subparsers(dest="command", required=True)

    r = sub.add_parser("run", help="Run the full pipeline")
    r.add_argument("--no-charts", action="store_true", help="Skip chart generation")
    r.set_defaults(func=_cmd_run)

    i = sub.add_parser("info", help="Show active configuration")
    i.set_defaults(func=_cmd_info)

    d = sub.add_parser("dashboard", help="How to launch the dashboard")
    d.set_defaults(func=_cmd_dashboard)
    return p


def main(argv: list[str] | None = None) -> int:
    configure_logging()
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
