"""CSV export helpers for recorded simulation histories."""

from __future__ import annotations

import csv
from pathlib import Path

from econsimulator.goods import goods_in_display_order
from econsimulator.history import SimulationHistory


def write_history_exports(history: SimulationHistory, output_dir: Path) -> list[Path]:
    """Write detailed history CSV files and return their paths."""

    output_dir.mkdir(parents=True, exist_ok=True)
    paths = [
        output_dir / "history_summary.csv",
        output_dir / "history_goods.csv",
        output_dir / "history_buildings.csv",
        output_dir / "history_pops.csv",
    ]
    _write_summary(history, paths[0])
    _write_goods(history, paths[1])
    _write_buildings(history, paths[2])
    _write_pops(history, paths[3])

    legacy_path = output_dir / "history.csv"
    if legacy_path.exists():
        legacy_path.unlink()

    return paths


def _write_summary(history: SimulationHistory, path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(
            [
                "week",
                "average_sol",
                "gdp",
                "wages",
                "dividends",
                "profits",
                "construction_spending",
                "completed_projects",
                "investment_pool",
                "construction_queue",
                "total_population",
            ]
        )
        for point in history.points:
            writer.writerow(
                [
                    point.week,
                    _fmt(point.average_sol),
                    _fmt(point.gdp),
                    _fmt(point.wages),
                    _fmt(point.dividends),
                    _fmt(point.profits),
                    _fmt(point.construction_spending),
                    point.completed_projects,
                    _fmt(point.investment_pool),
                    point.construction_queue,
                    _fmt(point.total_population),
                ]
            )


def _write_goods(history: SimulationHistory, path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(
            [
                "week",
                "good",
                "supply",
                "demand",
                "price",
                "price_multiplier",
                "traded_quantity",
                "traded_value",
                "supply_value",
                "demand_value",
                "buyer_fulfillment",
                "seller_fulfillment",
            ]
        )
        for point in history.points:
            for snapshot in point.goods.values():
                writer.writerow(
                    [
                        point.week,
                        snapshot.good,
                        _fmt(snapshot.supply),
                        _fmt(snapshot.demand),
                        _fmt(snapshot.price),
                        _fmt(snapshot.price_multiplier),
                        _fmt(snapshot.traded_quantity),
                        _fmt(snapshot.traded_value),
                        _fmt(snapshot.supply_value),
                        _fmt(snapshot.demand_value),
                        _fmt(snapshot.buyer_fulfillment),
                        _fmt(snapshot.seller_fulfillment),
                    ]
                )


def _write_buildings(history: SimulationHistory, path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(
            [
                "week",
                "building",
                "level",
                "target_operating_levels",
                "operating_levels",
                "staffing_ratio",
                "throughput",
                "underused_weeks",
                "unprofitable_weeks",
                "input_fulfillment",
                "sell_through",
                "employees",
                "revenue",
                "input_cost",
                "wage_bill",
                "profit",
                "dividends",
                "cash_reserve",
            ]
        )
        for point in history.points:
            for snapshot in point.buildings.values():
                writer.writerow(
                    [
                        point.week,
                        snapshot.building,
                        snapshot.level,
                        _fmt(snapshot.target_operating_levels),
                        _fmt(snapshot.operating_levels),
                        _fmt(snapshot.staffing_ratio),
                        _fmt(snapshot.throughput),
                        snapshot.underused_weeks,
                        snapshot.unprofitable_weeks,
                        _fmt(snapshot.input_fulfillment),
                        _fmt(snapshot.sell_through),
                        _fmt(snapshot.employees),
                        _fmt(snapshot.revenue),
                        _fmt(snapshot.input_cost),
                        _fmt(snapshot.wage_bill),
                        _fmt(snapshot.profit),
                        _fmt(snapshot.dividends),
                        _fmt(snapshot.cash_reserve),
                    ]
                )


def _write_pops(history: SimulationHistory, path: Path) -> None:
    goods = [good.value for good in goods_in_display_order()]
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(
            [
                "week",
                "profession",
                "size",
                "employed",
                "unemployed",
                "cash",
                "standard_of_living",
                "needs_satisfaction",
                "utility_index",
                "last_income",
                "wages",
                "dividends",
                "income",
                "expenses",
                *(f"consumption_{good}" for good in goods),
                *(f"spending_{good}" for good in goods),
            ]
        )
        for point in history.points:
            for snapshot in point.pops.values():
                writer.writerow(
                    [
                        point.week,
                        snapshot.profession,
                        _fmt(snapshot.size),
                        _fmt(snapshot.employed),
                        _fmt(snapshot.unemployed),
                        _fmt(snapshot.cash),
                        _fmt(snapshot.standard_of_living),
                        _fmt(snapshot.needs_satisfaction),
                        _fmt(snapshot.utility_index),
                        _fmt(snapshot.last_income),
                        _fmt(snapshot.wages),
                        _fmt(snapshot.dividends),
                        _fmt(snapshot.income),
                        _fmt(snapshot.expenses),
                        *(_fmt(snapshot.consumption.get(good, 0.0)) for good in goods),
                        *(_fmt(snapshot.consumption_spending.get(good, 0.0)) for good in goods),
                    ]
                )


def _fmt(value: float) -> str:
    return f"{value:.6f}"
