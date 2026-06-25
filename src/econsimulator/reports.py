"""Plain-text reports for the CLI control board."""

from __future__ import annotations

from collections.abc import Iterable

from econsimulator.buildings import BUILDING_TYPES
from econsimulator.goods import goods_in_display_order
from econsimulator.simulator import Simulator
from econsimulator.world import WorldState


def money(value: float) -> str:
    """Format money-like values."""

    return f"${value:,.0f}"


def qty(value: float) -> str:
    """Format quantities."""

    return f"{value:,.1f}"


def table(headers: list[str], rows: Iterable[list[str]]) -> str:
    """Render a compact ASCII table."""

    materialized = list(rows)
    widths = [
        max(len(header), *(len(row[index]) for row in materialized)) if materialized else len(header)
        for index, header in enumerate(headers)
    ]
    line = " | ".join(header.ljust(widths[index]) for index, header in enumerate(headers))
    rule = "-+-".join("-" * width for width in widths)
    body = [
        " | ".join(value.ljust(widths[index]) for index, value in enumerate(row))
        for row in materialized
    ]
    return "\n".join([line, rule, *body])


def summary(simulator: Simulator) -> str:
    """Return a one-screen economy summary."""

    world = simulator.world
    stats = simulator.last_stats
    lines = [
        f"Week: {world.week}",
        f"State: {world.state.name}",
        f"Laws: {world.laws.economy}, {world.laws.trade}, {world.laws.construction_control}",
        f"Population: {world.pops.total_population:,.0f}",
        f"Investment pool: {money(world.investment_pool)}",
        f"Latest GDP: {money(stats.gdp)}",
        f"Latest wages: {money(stats.wages)}",
        f"Latest dividends: {money(stats.dividends)}",
        f"Latest construction spending: {money(stats.construction_spending)}",
        f"Queued construction: {len(world.construction_queue)}",
        f"Auto private investment: {'on' if world.auto_private_investment else 'off'}",
    ]
    return "\n".join(lines)


def market_report(world: WorldState) -> str:
    """Return the goods market table."""

    rows = []
    for good in goods_in_display_order():
        state = world.market[good]
        rows.append(
            [
                good.value,
                money(state.price),
                f"{state.price_multiplier:.2f}x",
                qty(state.supply),
                qty(state.demand),
                qty(state.traded_quantity),
                money(state.traded_value),
                f"{state.buyer_fulfillment:.0%}",
                f"{state.seller_fulfillment:.0%}",
            ]
        )
    return table(
        ["good", "price", "base", "supply", "demand", "traded", "value", "buyers", "sellers"],
        rows,
    )


def buildings_report(world: WorldState) -> str:
    """Return the building accounting table."""

    rows = []
    for building in sorted(world.state.buildings, key=lambda item: item.key):
        rows.append(
            [
                building.key,
                str(building.level),
                f"{building.operating_levels:.1f}",
                f"{(building.target_operating_levels or 0.0):.1f}",
                f"{building.staffing_ratio:.0%}",
                f"{building.last_throughput:.0%}",
                f"{building.last_sell_through:.0%}",
                money(building.last_revenue),
                money(building.last_wage_bill),
                money(building.last_profit),
                money(building.cash_reserve),
            ]
        )
    return table(
        ["building", "lvl", "op", "target", "staff", "run", "sold", "revenue", "wages", "profit", "reserve"],
        rows,
    )


def pops_report(world: WorldState) -> str:
    """Return the pop group table."""

    rows = []
    for pop in world.pops:
        rows.append(
            [
                pop.profession.value,
                f"{pop.size:,.0f}",
                f"{pop.employed:,.0f}",
                f"{pop.unemployed:,.0f}",
                money(pop.weekly_wages),
                money(pop.weekly_dividends),
                money(pop.weekly_expenses),
                f"{pop.weekly_needs_satisfaction:.0%}",
                f"{pop.standard_of_living:.1f}",
            ]
        )
    return table(
        ["profession", "size", "employed", "idle", "wages", "dividends", "spent", "needs", "sol"],
        rows,
    )


def construction_report(world: WorldState) -> str:
    """Return construction queue details."""

    rows = []
    for index, project in enumerate(world.construction_queue, start=1):
        rows.append(
            [
                str(index),
                project.building_key,
                f"{project.progress:.0%}",
                str(project.weeks_required),
                money(project.spent),
            ]
        )
    if not rows:
        return "No queued construction."
    return table(["#", "building", "progress", "weeks", "spent"], rows)


def resources_report(world: WorldState) -> str:
    """Return local arable land and deposit capacity."""

    rows = []
    for building_type in BUILDING_TYPES.values():
        if building_type.arable_land is None and building_type.deposit is None:
            continue
        limit = building_type.arable_land or building_type.deposit.value
        rows.append(
            [
                building_type.key,
                limit,
                str(world.state.building_levels(building_type.key)),
                str(world.state.available_levels(building_type)),
            ]
        )
    return table(["building", "resource", "used", "free"], rows)


def catalog_report() -> str:
    """Return all buildable building types and their construction inputs."""

    rows = []
    for key, building_type in BUILDING_TYPES.items():
        cost = ", ".join(
            f"{amount:.0f} {good.value}" for good, amount in building_type.construction_cost.items()
        )
        outputs = ", ".join(
            f"{amount:.0f} {good.value}" for good, amount in building_type.method.outputs.items()
        )
        rows.append([key, building_type.name, outputs, cost])
    return table(["key", "name", "outputs/level", "construction cost"], rows)
