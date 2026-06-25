"""Small no-dependency SVG chart writer."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from xml.sax.saxutils import escape


COLORS = [
    "#2563eb",
    "#dc2626",
    "#16a34a",
    "#9333ea",
    "#ea580c",
    "#0891b2",
    "#be123c",
    "#4d7c0f",
    "#7c3aed",
    "#0f766e",
]


def write_line_chart(
    path: Path,
    title: str,
    x_label: str,
    y_label: str,
    x_values: list[float],
    series: dict[str, list[float]],
    width: int = 960,
    height: int = 540,
) -> None:
    """Write a multi-series line chart as SVG."""

    path.parent.mkdir(parents=True, exist_ok=True)
    left = 78
    right = 230 if len(series) > 1 else 34
    top = 54
    bottom = 72
    plot_width = width - left - right
    plot_height = height - top - bottom

    y_values = [value for values in series.values() for value in values]
    x_min, x_max = _range(x_values)
    y_min, y_max = _range(y_values)
    y_min = min(0.0, y_min)
    if y_max == y_min:
        y_max = y_min + 1.0

    def sx(value: float) -> float:
        return left + (value - x_min) / (x_max - x_min) * plot_width

    def sy(value: float) -> float:
        return top + plot_height - (value - y_min) / (y_max - y_min) * plot_height

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        "<style>",
        "text { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; fill: #111827; }",
        ".title { font-size: 22px; font-weight: 700; }",
        ".axis { stroke: #111827; stroke-width: 1.4; }",
        ".grid { stroke: #e5e7eb; stroke-width: 1; }",
        ".tick { font-size: 12px; fill: #4b5563; }",
        ".label { font-size: 14px; font-weight: 600; fill: #374151; }",
        ".legend { font-size: 13px; fill: #111827; }",
        "</style>",
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text class="title" x="{left}" y="32">{escape(title)}</text>',
    ]

    for index in range(6):
        t = index / 5
        y_value = y_min + (y_max - y_min) * t
        y = sy(y_value)
        lines.append(f'<line class="grid" x1="{left}" y1="{y:.2f}" x2="{left + plot_width}" y2="{y:.2f}"/>')
        lines.append(f'<text class="tick" x="{left - 10}" y="{y + 4:.2f}" text-anchor="end">{_fmt(y_value)}</text>')

    for index in range(6):
        t = index / 5
        x_value = x_min + (x_max - x_min) * t
        x = sx(x_value)
        lines.append(f'<line class="grid" x1="{x:.2f}" y1="{top}" x2="{x:.2f}" y2="{top + plot_height}"/>')
        lines.append(f'<text class="tick" x="{x:.2f}" y="{top + plot_height + 22}" text-anchor="middle">{_fmt(x_value)}</text>')

    lines.append(f'<line class="axis" x1="{left}" y1="{top + plot_height}" x2="{left + plot_width}" y2="{top + plot_height}"/>')
    lines.append(f'<line class="axis" x1="{left}" y1="{top}" x2="{left}" y2="{top + plot_height}"/>')
    lines.append(f'<text class="label" x="{left + plot_width / 2:.2f}" y="{height - 24}" text-anchor="middle">{escape(x_label)}</text>')
    lines.append(
        f'<text class="label" x="22" y="{top + plot_height / 2:.2f}" text-anchor="middle" '
        f'transform="rotate(-90 22 {top + plot_height / 2:.2f})">{escape(y_label)}</text>'
    )

    for index, (name, values) in enumerate(series.items()):
        color = COLORS[index % len(COLORS)]
        points = " ".join(
            f"{sx(x):.2f},{sy(y):.2f}"
            for x, y in zip(x_values, values, strict=True)
        )
        lines.append(
            f'<polyline fill="none" stroke="{color}" stroke-width="2.4" '
            f'stroke-linejoin="round" stroke-linecap="round" points="{points}"/>'
        )
        if len(series) > 1:
            legend_x = left + plot_width + 28
            legend_y = top + 18 + index * 24
            lines.append(f'<line x1="{legend_x}" y1="{legend_y - 5}" x2="{legend_x + 20}" y2="{legend_y - 5}" stroke="{color}" stroke-width="3"/>')
            lines.append(f'<text class="legend" x="{legend_x + 28}" y="{legend_y}">{escape(name)}</text>')

    if len(series) == 1:
        name = next(iter(series))
        color = COLORS[0]
        legend_x = left + plot_width - 160
        legend_y = top + 18
        lines.append(f'<line x1="{legend_x}" y1="{legend_y - 5}" x2="{legend_x + 20}" y2="{legend_y - 5}" stroke="{color}" stroke-width="3"/>')
        lines.append(f'<text class="legend" x="{legend_x + 28}" y="{legend_y}">{escape(name)}</text>')

    lines.append("</svg>")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _range(values: Iterable[float]) -> tuple[float, float]:
    materialized = list(values)
    if not materialized:
        return 0.0, 1.0
    lower = min(materialized)
    upper = max(materialized)
    if lower == upper:
        return lower, lower + 1.0
    padding = (upper - lower) * 0.08
    return lower - padding, upper + padding


def _fmt(value: float) -> str:
    abs_value = abs(value)
    if abs_value >= 1_000_000:
        return f"{value / 1_000_000:.1f}m"
    if abs_value >= 1_000:
        return f"{value / 1_000:.1f}k"
    if abs_value >= 100:
        return f"{value:.0f}"
    if abs_value >= 10:
        return f"{value:.1f}"
    return f"{value:.2f}"
