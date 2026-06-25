"""Matplotlib chart output for simulation histories."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/private/tmp/econsimulator-matplotlib")

import matplotlib

matplotlib.use("Agg")

from matplotlib import pyplot as plt  # noqa: E402

from econsimulator.goods import goods_in_display_order  # noqa: E402
from econsimulator.history import SimulationHistory  # noqa: E402


def write_sample_charts(
    history: SimulationHistory,
    output_dir: Path,
    building_keys: list[str],
) -> None:
    """Write the standard sample-world chart set as SVG and PNG."""

    output_dir.mkdir(parents=True, exist_ok=True)
    weeks = history.weeks()
    _write_single_line_chart(
        output_dir=output_dir,
        stem="average_sol_vs_time",
        title="Average Standard of Living",
        x_values=weeks,
        y_values=history.series("average_sol"),
        y_label="Average SoL",
        color="#2563eb",
    )
    _write_single_line_chart(
        output_dir=output_dir,
        stem="gdp_vs_time",
        title="Weekly GDP",
        x_values=weeks,
        y_values=history.series("gdp"),
        y_label="GDP",
        color="#16a34a",
    )
    _write_building_levels_chart(
        output_dir=output_dir,
        stem="building_levels_vs_time",
        title="Building Levels",
        x_values=weeks,
        history=history,
        building_keys=building_keys,
    )
    _write_goods_series_chart(
        output_dir=output_dir,
        stem="goods_traded_quantity_vs_time",
        title="Goods Traded Quantity",
        x_values=weeks,
        history=history,
        y_label="Quantity",
        field_name="traded_quantity",
    )
    _write_goods_series_chart(
        output_dir=output_dir,
        stem="goods_traded_value_vs_time",
        title="Goods Traded Value",
        x_values=weeks,
        history=history,
        y_label="Value",
        field_name="traded_value",
    )


def _write_single_line_chart(
    output_dir: Path,
    stem: str,
    title: str,
    x_values: list[float],
    y_values: list[float],
    y_label: str,
    color: str,
) -> None:
    fig, ax = plt.subplots(figsize=(10.5, 6), layout="constrained")
    ax.plot(x_values, y_values, color=color, linewidth=2.6)
    _style_axes(ax, title=title, y_label=y_label)
    _save(fig, output_dir / stem)


def _write_building_levels_chart(
    output_dir: Path,
    stem: str,
    title: str,
    x_values: list[float],
    history: SimulationHistory,
    building_keys: list[str],
) -> None:
    fig, ax = plt.subplots(figsize=(12.5, 7), layout="constrained")
    for building_key in building_keys:
        ax.plot(
            x_values,
            history.building_series(building_key),
            linewidth=2.0,
            label=building_key,
        )
    _style_axes(ax, title=title, y_label="Levels")
    ax.legend(loc="center left", bbox_to_anchor=(1.02, 0.5), frameon=False)
    _save(fig, output_dir / stem)


def _write_goods_series_chart(
    output_dir: Path,
    stem: str,
    title: str,
    x_values: list[float],
    history: SimulationHistory,
    y_label: str,
    field_name: str,
) -> None:
    fig, ax = plt.subplots(figsize=(12.5, 7), layout="constrained")
    for good in goods_in_display_order():
        values = [
            getattr(point.goods[good.value], field_name)
            if good.value in point.goods
            else 0.0
            for point in history.points
        ]
        ax.plot(x_values, values, linewidth=2.0, label=good.value)
    _style_axes(ax, title=title, y_label=y_label)
    ax.legend(loc="center left", bbox_to_anchor=(1.02, 0.5), frameon=False)
    _save(fig, output_dir / stem)


def _style_axes(ax, title: str, y_label: str) -> None:
    ax.set_title(title, fontsize=16, fontweight="bold", pad=12)
    ax.set_xlabel("Week")
    ax.set_ylabel(y_label)
    ax.grid(True, color="#e5e7eb", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def _save(fig, path_without_suffix: Path) -> None:
    for suffix in (".svg", ".png"):
        path = path_without_suffix.with_suffix(suffix)
        fig.savefig(path, dpi=160)
        if suffix == ".svg":
            _strip_trailing_whitespace(path)
    plt.close(fig)


def _strip_trailing_whitespace(path: Path) -> None:
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join(line.rstrip() for line in lines) + "\n", encoding="utf-8")
