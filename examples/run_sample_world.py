"""Run a sample world from a text config file and write graphs.

Usage:
    python examples/run_sample_world.py sample1.txt --weeks 156
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

from econsimulator.history import SimulationHistory  # noqa: E402
from econsimulator.history_export import write_history_exports  # noqa: E402
from econsimulator.matplotlib_charts import write_sample_charts  # noqa: E402
from econsimulator.simulator import Simulator  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    """Run a configured sample world."""

    parser = argparse.ArgumentParser(description="Run a configured sample economy world.")
    parser.add_argument("world_file", type=Path, help="TOML-formatted sample world text file")
    parser.add_argument("--weeks", type=int, default=156, help="weeks to simulate")
    parser.add_argument("--output-dir", type=Path, help="where SVG, PNG, and CSV files go")
    parser.add_argument("--save-world", type=Path, help="save final economy to a TXT world file")
    args = parser.parse_args(argv)

    simulator = Simulator.from_world_file(args.world_file)
    source_path = simulator.source_path or args.world_file.resolve()
    output_dir = args.output_dir or ROOT / "outputs" / source_path.stem
    history = run_history(simulator, args.weeks)
    csv_paths = write_outputs(history, output_dir, simulator.chart_building_keys)
    saved_world_path = None
    if args.save_world:
        saved_world_path = simulator.save_world(
            args.save_world,
            description=f"Saved from {source_path.name} after {args.weeks} weeks.",
        )
    print_run_summary(source_path, simulator, args.weeks, output_dir, csv_paths, saved_world_path)
    return 0


def run_history(simulator: Simulator, weeks: int) -> SimulationHistory:
    """Run a simulator and collect a weekly history."""

    if weeks < 0:
        raise ValueError("weeks must be non-negative")

    history = SimulationHistory()
    history.record(simulator)
    for _ in range(weeks):
        simulator.step()
        history.record(simulator)
    return history


def write_outputs(
    history: SimulationHistory,
    output_dir: Path,
    building_keys: list[str],
) -> list[Path]:
    """Write CSV history plus matplotlib SVG and PNG charts."""

    output_dir.mkdir(parents=True, exist_ok=True)
    csv_paths = write_history_exports(history, output_dir)
    write_sample_charts(history, output_dir, building_keys)
    return csv_paths


def print_run_summary(
    source_path: Path,
    simulator: Simulator,
    weeks: int,
    output_dir: Path,
    csv_paths: list[Path],
    saved_world_path: Path | None,
) -> None:
    """Print generated artifact paths."""

    print(f"Ran {simulator.world.state.name} from {source_path} for {weeks} weeks.")
    print(f"Wrote graphs and history to: {output_dir}")
    print(f"- {output_dir / 'average_sol_vs_time.svg'}")
    print(f"- {output_dir / 'average_sol_vs_time.png'}")
    print(f"- {output_dir / 'gdp_vs_time.svg'}")
    print(f"- {output_dir / 'gdp_vs_time.png'}")
    print(f"- {output_dir / 'building_levels_vs_time.svg'}")
    print(f"- {output_dir / 'building_levels_vs_time.png'}")
    print(f"- {output_dir / 'goods_traded_quantity_vs_time.svg'}")
    print(f"- {output_dir / 'goods_traded_quantity_vs_time.png'}")
    print(f"- {output_dir / 'goods_traded_value_vs_time.svg'}")
    print(f"- {output_dir / 'goods_traded_value_vs_time.png'}")
    for path in csv_paths:
        print(f"- {path}")
    if saved_world_path:
        print(f"- {saved_world_path}")


if __name__ == "__main__":
    raise SystemExit(main())
