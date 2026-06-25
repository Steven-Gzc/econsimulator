"""Save world state to editable TOML-style text files."""

from __future__ import annotations

import json
from pathlib import Path

from econsimulator.buildings import BUILDING_TYPES
from econsimulator.goods import goods_in_display_order
from econsimulator.pops import Profession, UTILITY_WEIGHTS
from econsimulator.world import WorldState


def save_sample_world(
    world: WorldState,
    path: Path,
    description: str = "Saved EconSimulator world.",
    chart_building_keys: list[str] | None = None,
) -> Path:
    """Save a world in the same text format accepted by load_sample_world()."""

    path.parent.mkdir(parents=True, exist_ok=True)
    chart_building_keys = chart_building_keys or list(BUILDING_TYPES)
    lines: list[str] = [
        f"name = {_quote(world.state.name)}",
        f"description = {_quote(description)}",
        f"week = {world.week}",
        f"investment_pool = {_num(world.investment_pool)}",
        "",
        "[auto_investment]",
        f"enabled = {_bool(world.auto_private_investment)}",
        f"min_expected_staffing = {_num(world.auto_investment_policy.min_expected_staffing)}",
    ]

    if world.auto_investment_policy.building_caps:
        lines.extend(["", "[building_caps]"])
        for key in BUILDING_TYPES:
            if key in world.auto_investment_policy.building_caps:
                lines.append(f"{key} = {world.auto_investment_policy.building_caps[key]}")

    lines.extend(["", "[arable_land]"])
    for key, value in world.state.arable_land.items():
        lines.append(f"{key} = {value}")

    lines.extend(["", "[deposits]"])
    for good in goods_in_display_order():
        if good in world.state.deposits:
            lines.append(f"{good.value} = {world.state.deposits[good]}")

    lines.extend(["", "[market_prices]"])
    for good in goods_in_display_order():
        lines.append(f"{good.value} = {_num(world.market[good].price)}")

    lines.extend(["", "[buildings]"])
    for key in BUILDING_TYPES:
        level = world.state.building_levels(key)
        if level:
            lines.append(f"{key} = {level}")

    for profession in Profession:
        pop = world.pops.groups.get(profession)
        if pop is None:
            continue
        lines.extend(
            [
                "",
                f"[pops.{profession.value}]",
                f"size = {_num(pop.size)}",
                f"cash = {_num(pop.cash)}",
                f"last_income = {_num(pop.last_income)}",
                f"utility_index = {_num(pop.utility_index)}",
                f"weekly_needs_satisfaction = {_num(pop.weekly_needs_satisfaction)}",
                "",
                f"[pops.{profession.value}.last_consumption]",
            ]
        )
        for good in UTILITY_WEIGHTS:
            lines.append(f"{good.value} = {_num(pop.last_consumption.get(good, 0.0))}")
        lines.append("")
        lines.append(f"[pops.{profession.value}.last_consumption_spending]")
        for good in UTILITY_WEIGHTS:
            lines.append(f"{good.value} = {_num(pop.last_consumption_spending.get(good, 0.0))}")

    if world.construction_queue:
        for project in world.construction_queue:
            lines.extend(
                [
                    "",
                    "[[construction_queue]]",
                    f"building_key = {_quote(project.building_key)}",
                    f"progress = {_num(project.progress)}",
                    f"weeks_required = {project.weeks_required}",
                    f"spent = {_num(project.spent)}",
                ]
            )

    lines.extend(["", "[charts]", "building_keys = ["])
    for key in chart_building_keys:
        lines.append(f"    {_quote(key)},")
    lines.append("]")

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _quote(value: str) -> str:
    return json.dumps(value)


def _num(value: float) -> str:
    return f"{value:.6f}"


def _bool(value: bool) -> str:
    return "true" if value else "false"
