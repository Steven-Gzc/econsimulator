"""Plot estimated service-center laborer consumption from exported history CSVs.

The simulator records consumption by profession, not by workplace. This example
estimates "waiters" as the laborer share of service-center employees, then
scales laborer per-capita consumption by that estimated worker count.

Usage:
    python examples/plot_service_worker_consumption.py
"""

from __future__ import annotations

import argparse
import csv
import os
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

os.environ.setdefault("MPLCONFIGDIR", "/private/tmp/econsimulator-matplotlib")

import matplotlib

matplotlib.use("Agg")

from matplotlib import pyplot as plt  # noqa: E402

from econsimulator.buildings import BUILDING_TYPES  # noqa: E402
from econsimulator.pops import Profession  # noqa: E402


GOOD_ALIASES = {
    "cloth": "clothes",
}


def main(argv: list[str] | None = None) -> int:
    """Read sample2_128 history and write the service-worker chart."""

    parser = argparse.ArgumentParser(
        description="Plot estimated workplace-specific consumption from history CSVs."
    )
    parser.add_argument(
        "--pops-csv",
        type=Path,
        default=ROOT / "outputs" / "sample2_128" / "history_pops.csv",
        help="history_pops.csv path",
    )
    parser.add_argument(
        "--buildings-csv",
        type=Path,
        default=ROOT / "outputs" / "sample2_128" / "history_buildings.csv",
        help="history_buildings.csv path",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parent / "service_worker_consumption_sample2_128",
        help="output path stem, or a .png/.svg path whose suffix is replaced",
    )
    parser.add_argument("--building", default="service_center", help="building key")
    parser.add_argument("--profession", default="laborers", help="profession key")
    parser.add_argument(
        "--goods",
        nargs="+",
        default=["grain", "clothes"],
        help="consumption goods to plot",
    )
    args = parser.parse_args(argv)

    goods = [_normalize_good(good) for good in args.goods]
    profession = Profession(args.profession)
    workforce_share = _building_profession_share(args.building, profession)
    pop_rows = _read_pop_rows(args.pops_csv, profession.value, goods)
    building_employees = _read_building_employees(args.buildings_csv, args.building)
    series = _estimate_workplace_consumption(
        pop_rows=pop_rows,
        building_employees=building_employees,
        workforce_share=workforce_share,
        goods=goods,
    )

    output_stem = args.output.with_suffix("") if args.output.suffix else args.output
    _write_chart(
        output_stem=output_stem,
        building=args.building,
        profession=profession.value,
        goods=goods,
        series=series,
        workforce_share=workforce_share,
    )
    print(f"wrote {output_stem.with_suffix('.svg')}")
    print(f"wrote {output_stem.with_suffix('.png')}")
    return 0


def _normalize_good(value: str) -> str:
    return GOOD_ALIASES.get(value, value)


def _building_profession_share(building_key: str, profession: Profession) -> float:
    if building_key not in BUILDING_TYPES:
        raise ValueError(f"unknown building key: {building_key}")
    workforce = BUILDING_TYPES[building_key].method.workforce
    total_workforce = sum(workforce.values())
    if total_workforce <= 0.0:
        return 0.0
    return workforce.get(profession, 0.0) / total_workforce


def _read_pop_rows(
    path: Path,
    profession: str,
    goods: list[str],
) -> dict[int, dict[str, float]]:
    rows: dict[int, dict[str, float]] = {}
    required_columns = {"week", "profession", "size"} | {
        f"consumption_{good}" for good in goods
    }
    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        _ensure_columns(path, reader.fieldnames, required_columns)
        for row in reader:
            if row["profession"] != profession:
                continue
            week = int(row["week"])
            rows[week] = {
                "size": float(row["size"]),
                **{
                    good: float(row[f"consumption_{good}"])
                    for good in goods
                },
            }
    return rows


def _read_building_employees(path: Path, building_key: str) -> dict[int, float]:
    employees: dict[int, float] = {}
    required_columns = {"week", "building", "employees"}
    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        _ensure_columns(path, reader.fieldnames, required_columns)
        for row in reader:
            if row["building"] == building_key:
                employees[int(row["week"])] = float(row["employees"])
    return employees


def _estimate_workplace_consumption(
    pop_rows: dict[int, dict[str, float]],
    building_employees: dict[int, float],
    workforce_share: float,
    goods: list[str],
) -> dict[str, list[float]]:
    weeks = sorted(set(pop_rows) & set(building_employees))
    series: dict[str, list[float]] = {
        "week": [float(week) for week in weeks],
        "estimated_workers": [],
    }
    for good in goods:
        series[good] = []

    for week in weeks:
        pop_row = pop_rows[week]
        pop_size = pop_row["size"]
        estimated_workers = building_employees[week] * workforce_share
        series["estimated_workers"].append(estimated_workers)
        for good in goods:
            per_capita = 0.0 if pop_size <= 0.0 else pop_row[good] / pop_size
            series[good].append(per_capita * estimated_workers)
    return series


def _write_chart(
    output_stem: Path,
    building: str,
    profession: str,
    goods: list[str],
    series: dict[str, list[float]],
    workforce_share: float,
) -> None:
    output_stem.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(11, 6.2), layout="constrained")
    colors = ["#2563eb", "#dc2626", "#16a34a", "#7c3aed"]
    for index, good in enumerate(goods):
        ax.plot(
            series["week"],
            series[good],
            linewidth=2.6,
            color=colors[index % len(colors)],
            label=good.replace("_", " ").title(),
        )

    title = "Estimated Service-Center Laborer Consumption"
    ax.set_title(title, fontsize=16, fontweight="bold", pad=12)
    ax.set_xlabel("Week")
    ax.set_ylabel("Estimated Weekly Quantity")
    ax.grid(True, color="#e5e7eb", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=False)
    ax.text(
        0.0,
        -0.16,
        (
            f"Proxy: {profession} per-capita consumption x {building} employees "
            f"x {workforce_share:.1%} {profession} workforce share."
        ),
        transform=ax.transAxes,
        fontsize=9,
        color="#4b5563",
    )
    for suffix in (".svg", ".png"):
        fig.savefig(output_stem.with_suffix(suffix), dpi=160)
    plt.close(fig)


def _ensure_columns(
    path: Path,
    fieldnames: list[str] | None,
    required_columns: set[str],
) -> None:
    available = set(fieldnames or [])
    missing = sorted(required_columns - available)
    if missing:
        raise ValueError(f"{path} is missing columns: {', '.join(missing)}")


if __name__ == "__main__":
    raise SystemExit(main())
