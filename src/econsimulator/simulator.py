"""Simulation runtime that advances the closed economy week by week."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import tomllib
from typing import Any

from econsimulator.buildings import BUILDING_TYPES, BuildingType
from econsimulator.goods import Good, goods_in_display_order
from econsimulator.market import LocalMarket
from econsimulator.pops import PopCollection, PopGroup, Profession, UTILITY_WEIGHTS
from econsimulator.world import AutoInvestmentPolicy, ConstructionProject, State, WorldState


@dataclass
class WeeklyStats:
    """Aggregate statistics from the latest simulated week."""

    gdp: float = 0.0
    wages: float = 0.0
    dividends: float = 0.0
    profits: float = 0.0
    construction_spending: float = 0.0
    completed_projects: int = 0


class Simulator:
    """Runtime for staffing, markets, production, consumption, and building."""

    def __init__(
        self,
        world: WorldState,
        source_path: Path | None = None,
        description: str = "",
        chart_building_keys: list[str] | None = None,
    ) -> None:
        self.world = world
        self.last_stats = WeeklyStats()
        self.source_path = source_path
        self.description = description
        self.chart_building_keys = chart_building_keys or list(BUILDING_TYPES)

    @classmethod
    def from_world_file(cls, path: Path) -> "Simulator":
        """Load a TOML-formatted world file and return a ready simulator."""

        loaded = _load_world_file(path)
        return cls(
            loaded.world,
            source_path=loaded.source_path,
            description=loaded.description,
            chart_building_keys=loaded.chart_building_keys,
        )

    def load_world(self, path: Path) -> None:
        """Replace the current world with one loaded from a TXT world file."""

        loaded = _load_world_file(path)
        self.world = loaded.world
        self.last_stats = WeeklyStats()
        self.source_path = loaded.source_path
        self.description = loaded.description
        self.chart_building_keys = loaded.chart_building_keys

    def save_world(
        self,
        path: Path,
        description: str = "Saved EconSimulator world.",
        chart_building_keys: list[str] | None = None,
    ) -> Path:
        """Save the current world in the TXT format accepted by from_world_file()."""

        return _save_world_file(
            world=self.world,
            path=path,
            description=description,
            chart_building_keys=chart_building_keys or self.chart_building_keys,
        )

    def step(self, weeks: int = 1) -> WeeklyStats:
        """Advance the world by one or more weeks."""

        if weeks <= 0:
            raise ValueError("weeks must be positive")
        stats = WeeklyStats()
        for _ in range(weeks):
            stats = self._run_week()
        return stats

    def _run_week(self) -> WeeklyStats:
        world = self.world
        stats = WeeklyStats()

        world.market.reset_orders()
        world.pops.reset_week()
        for building in world.state.buildings:
            building.reset_week()
            building.staff(world.pops)

        self._add_building_orders(world.market)
        self._add_pop_needs_orders(world.market)
        self._add_construction_orders(world.market)
        world.market.resolve()

        for building in world.state.buildings:
            building.execute_week(world.market, world.pops)
            stats.gdp += building.last_revenue
            stats.wages += building.last_wage_bill
            stats.dividends += building.last_dividends
            stats.profits += building.last_profit
            if building.last_profit > 0.0:
                world.investment_pool += building.last_profit * 0.20

        stats.construction_spending, stats.completed_projects = self._execute_construction()
        self._execute_pop_consumption()
        self._maybe_queue_private_investment()

        world.week += 1
        self.last_stats = stats
        return stats

    def _add_building_orders(self, market: LocalMarket) -> None:
        for building in self.world.state.buildings:
            building.add_orders(market)

    def _add_pop_needs_orders(self, market: LocalMarket) -> None:
        prices = {
            good: market[good].price
            for good in goods_in_display_order()
        }
        for pop_group in self.world.pops:
            for good, quantity in pop_group.plan_consumption(prices).items():
                market.add_demand(good, quantity)

    def _add_construction_orders(self, market: LocalMarket) -> None:
        for project in self.world.construction_queue:
            for good, quantity in project.weekly_goods().items():
                market.add_demand(good, quantity)

    def _execute_construction(self) -> tuple[float, int]:
        world = self.world
        remaining: list[ConstructionProject] = []
        completed = 0
        spending = 0.0

        for project in world.construction_queue:
            desired_goods = project.weekly_goods()
            desired_cost = sum(
                quantity * world.market[good].price for good, quantity in desired_goods.items()
            )
            fulfillment = self._goods_fulfillment(desired_goods)
            affordability = 1.0 if desired_cost <= 0.0 else min(1.0, world.investment_pool / desired_cost)
            progress_gain = (1.0 / project.weeks_required) * fulfillment * affordability
            actual_spending = desired_cost * fulfillment * affordability

            world.investment_pool -= actual_spending
            project.spent += actual_spending
            project.progress += progress_gain
            spending += actual_spending

            if project.progress >= 1.0:
                world.state.add_building_level(project.building_key)
                completed += 1
            else:
                remaining.append(project)

        world.construction_queue = remaining
        return spending, completed

    def _goods_fulfillment(self, goods: dict[Good, float]) -> float:
        if not goods:
            return 1.0
        return min(self.world.market[good].buyer_fulfillment for good in goods)

    def _execute_pop_consumption(self) -> None:
        market = self.world.market
        for pop_group in self.world.pops:
            planned = pop_group.planned_consumption or pop_group.plan_consumption(
                {
                    good: market[good].price
                    for good in goods_in_display_order()
                }
            )
            fulfilled_quantities = {
                good: quantity * market[good].buyer_fulfillment
                for good, quantity in planned.items()
            }
            fulfilled_cost = sum(
                quantity * market[good].price
                for good, quantity in fulfilled_quantities.items()
            )
            spendable = max(pop_group.cash, pop_group.consumption_budget())
            affordability = 1.0 if fulfilled_cost <= 0.0 else min(1.0, spendable / fulfilled_cost)
            actual_quantities = {
                good: quantity * affordability
                for good, quantity in fulfilled_quantities.items()
            }
            actual_spending = {
                good: quantity * market[good].price
                for good, quantity in actual_quantities.items()
            }
            pop_group.record_consumption(actual_quantities, actual_spending)

    def _maybe_queue_private_investment(self) -> None:
        world = self.world
        if not world.auto_private_investment or world.construction_queue:
            return

        ranked = sorted(
            BUILDING_TYPES.values(),
            key=self._investment_score,
            reverse=True,
        )
        for building_type in ranked:
            if world.available_buildable_levels(building_type.key) <= 0:
                continue
            if self._expected_staffing_ratio(building_type) < world.auto_investment_policy.min_expected_staffing:
                continue
            weekly_cost = self._construction_weekly_cost(building_type)
            if world.investment_pool >= weekly_cost * 2.0:
                world.queue_construction(building_type.key)
                return

    def _investment_score(self, building_type: BuildingType) -> float:
        market = self.world.market
        output_score = sum(
            quantity * market[good].price_multiplier
            for good, quantity in building_type.method.outputs.items()
        )
        input_score = sum(
            quantity * market[good].price_multiplier
            for good, quantity in building_type.method.inputs.items()
        )
        return output_score - input_score * 0.65

    def _construction_weekly_cost(self, building_type: BuildingType) -> float:
        return sum(
            quantity / 4.0 * self.world.market[good].price
            for good, quantity in building_type.construction_cost.items()
        )

    def _expected_staffing_ratio(self, building_type: BuildingType) -> float:
        required = building_type.method.workforce
        total_required = sum(required.values())
        if total_required <= 0.0:
            return 1.0

        peasant_pool = self.world.pops.get_profession_unemployed("peasants")
        staffed = 0.0
        for profession, requested in required.items():
            available = self.world.pops.get_profession_unemployed(profession.value)
            hired = min(available, requested)
            remaining = requested - hired
            if remaining > 0.0 and profession.value != "peasants":
                converted = min(peasant_pool, remaining)
                peasant_pool -= converted
                hired += converted
            staffed += hired
        return min(1.0, staffed / total_required)


@dataclass(frozen=True)
class _LoadedWorldFile:
    world: WorldState
    source_path: Path
    chart_building_keys: list[str]
    description: str = ""


def _load_world_file(path: Path) -> _LoadedWorldFile:
    source_path = path.resolve()
    with source_path.open("rb") as file:
        data = tomllib.load(file)

    state = State(
        name=_required_str(data, "name"),
        arable_land=_int_table(data.get("arable_land", {}), "arable_land"),
        deposits=_deposit_table(data.get("deposits", {})),
    )

    for building_key, levels in _int_table(data.get("buildings", {}), "buildings").items():
        _validate_building_key(building_key)
        state.add_building_level(building_key, levels)

    auto_investment_enabled, auto_investment_policy = _load_auto_investment(data)
    world = WorldState(
        week=int(data.get("week", 0)),
        state=state,
        market=LocalMarket(),
        pops=_load_pops(data.get("pops", {})),
        investment_pool=float(data.get("investment_pool", 8_000.0)),
        auto_private_investment=auto_investment_enabled,
        auto_investment_policy=auto_investment_policy,
    )
    _load_market_prices(world, data.get("market_prices", {}))
    _load_building_states(world, data.get("building_state", {}))

    for building_key, levels in _int_table(data.get("opening_construction", {}), "opening_construction").items():
        _validate_building_key(building_key)
        world.queue_construction(building_key, levels)
    world.construction_queue.extend(_load_construction_queue(data.get("construction_queue", [])))

    return _LoadedWorldFile(
        world=world,
        source_path=source_path,
        chart_building_keys=_load_chart_building_keys(data),
        description=str(data.get("description", "")),
    )


def _save_world_file(
    world: WorldState,
    path: Path,
    description: str = "Saved EconSimulator world.",
    chart_building_keys: list[str] | None = None,
) -> Path:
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

    for building in sorted(world.state.buildings, key=lambda item: item.key):
        lines.extend(
            [
                "",
                f"[building_state.{building.key}]",
                f"target_operating_levels = {_num(building.target_operating_levels or 0.0)}",
                f"operating_levels = {_num(building.operating_levels)}",
                f"underused_weeks = {building.underused_weeks}",
                f"unprofitable_weeks = {building.unprofitable_weeks}",
                f"cash_reserve = {_num(building.cash_reserve)}",
            ]
        )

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


def _required_str(data: dict[str, Any], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"missing required string field: {key}")
    return value.strip()


def _int_table(raw: object, table_name: str) -> dict[str, int]:
    if not isinstance(raw, dict):
        raise ValueError(f"[{table_name}] must be a table")
    result: dict[str, int] = {}
    for key, value in raw.items():
        if not isinstance(key, str):
            raise ValueError(f"[{table_name}] keys must be strings")
        if not isinstance(value, int):
            raise ValueError(f"[{table_name}] {key} must be an integer")
        if value < 0:
            raise ValueError(f"[{table_name}] {key} must be non-negative")
        result[key] = value
    return result


def _deposit_table(raw: object) -> dict[Good, int]:
    deposits: dict[Good, int] = {}
    for key, value in _int_table(raw, "deposits").items():
        try:
            deposits[Good(key)] = value
        except ValueError as exc:
            raise ValueError(f"unknown deposit good: {key}") from exc
    return deposits


def _load_pops(raw: object) -> PopCollection:
    if not isinstance(raw, dict):
        raise ValueError("[pops] must contain profession tables")

    groups: dict[Profession, PopGroup] = {}
    for profession_key, pop_data in raw.items():
        try:
            profession = Profession(profession_key)
        except ValueError as exc:
            raise ValueError(f"unknown profession: {profession_key}") from exc
        if not isinstance(pop_data, dict):
            raise ValueError(f"[pops.{profession_key}] must be a table")
        groups[profession] = PopGroup(
            profession=profession,
            size=_required_number(pop_data, "size", f"pops.{profession_key}"),
            cash=_required_number(pop_data, "cash", f"pops.{profession_key}"),
            last_income=_optional_number(pop_data, "last_income", f"pops.{profession_key}", default=0.0),
            utility_index=_optional_number(pop_data, "utility_index", f"pops.{profession_key}", default=1.0),
            weekly_needs_satisfaction=_optional_number(
                pop_data,
                "weekly_needs_satisfaction",
                f"pops.{profession_key}",
                default=1.0,
            ),
            last_consumption=_good_float_table(
                pop_data.get("last_consumption", {}),
                f"pops.{profession_key}.last_consumption",
            ),
            last_consumption_spending=_good_float_table(
                pop_data.get("last_consumption_spending", {}),
                f"pops.{profession_key}.last_consumption_spending",
            ),
        )

    return PopCollection(groups=groups)


def _required_number(data: dict[str, Any], key: str, table_name: str) -> float:
    value = data.get(key)
    if not isinstance(value, int | float):
        raise ValueError(f"[{table_name}] {key} must be a number")
    if value < 0:
        raise ValueError(f"[{table_name}] {key} must be non-negative")
    return float(value)


def _load_chart_building_keys(data: dict[str, Any]) -> list[str]:
    charts = data.get("charts", {})
    if not charts:
        return list(BUILDING_TYPES)
    if not isinstance(charts, dict):
        raise ValueError("[charts] must be a table")

    raw_keys = charts.get("building_keys", list(BUILDING_TYPES))
    if not isinstance(raw_keys, list):
        raise ValueError("[charts] building_keys must be a list")

    result = []
    for key in raw_keys:
        if not isinstance(key, str):
            raise ValueError("[charts] building_keys values must be strings")
        _validate_building_key(key)
        result.append(key)
    return result


def _load_auto_investment(data: dict[str, Any]) -> tuple[bool, AutoInvestmentPolicy]:
    raw = data.get("auto_investment", {})
    if raw and not isinstance(raw, dict):
        raise ValueError("[auto_investment] must be a table")

    enabled = bool(data.get("auto_private_investment", True))
    min_expected_staffing = 0.5
    if isinstance(raw, dict):
        enabled = bool(raw.get("enabled", enabled))
        min_expected_staffing = _optional_number(
            raw,
            "min_expected_staffing",
            "auto_investment",
            default=min_expected_staffing,
        )
    if not 0.0 <= min_expected_staffing <= 1.0:
        raise ValueError("[auto_investment] min_expected_staffing must be between 0 and 1")

    caps = _int_table(data.get("building_caps", {}), "building_caps")
    for building_key in caps:
        _validate_building_key(building_key)

    return enabled, AutoInvestmentPolicy(
        min_expected_staffing=min_expected_staffing,
        building_caps=caps,
    )


def _load_market_prices(world: WorldState, raw: object) -> None:
    for good, price in _good_float_table(raw, "market_prices").items():
        world.market[good].price = price


def _load_building_states(world: WorldState, raw: object) -> None:
    if not raw:
        return
    if not isinstance(raw, dict):
        raise ValueError("[building_state] must contain building tables")

    for building_key, state_data in raw.items():
        _validate_building_key(building_key)
        if not isinstance(state_data, dict):
            raise ValueError(f"[building_state.{building_key}] must be a table")

        building = world.state.find_building(building_key)
        if building is None:
            continue

        building.target_operating_levels = _optional_number(
            state_data,
            "target_operating_levels",
            f"building_state.{building_key}",
            default=float(building.level),
        )
        building.operating_levels = _optional_number(
            state_data,
            "operating_levels",
            f"building_state.{building_key}",
            default=0.0,
        )
        building.underused_weeks = _optional_non_negative_int(
            state_data,
            "underused_weeks",
            f"building_state.{building_key}",
            default=0,
        )
        building.unprofitable_weeks = _optional_non_negative_int(
            state_data,
            "unprofitable_weeks",
            f"building_state.{building_key}",
            default=0,
        )
        building.cash_reserve = _optional_number(
            state_data,
            "cash_reserve",
            f"building_state.{building_key}",
            default=building.cash_reserve,
        )
        building.target_operating_levels = max(
            0.0,
            min(float(building.level), building.target_operating_levels),
        )
        building.operating_levels = max(
            0.0,
            min(float(building.level), building.operating_levels),
        )


def _load_construction_queue(raw: object) -> list[ConstructionProject]:
    if not raw:
        return []
    if not isinstance(raw, list):
        raise ValueError("[[construction_queue]] must be an array of tables")

    projects = []
    for index, item in enumerate(raw):
        table_name = f"construction_queue[{index}]"
        if not isinstance(item, dict):
            raise ValueError(f"{table_name} must be a table")
        building_key = item.get("building_key")
        if not isinstance(building_key, str):
            raise ValueError(f"{table_name}.building_key must be a string")
        _validate_building_key(building_key)
        weeks_required = int(_optional_number(item, "weeks_required", table_name, default=4.0))
        if weeks_required <= 0:
            raise ValueError(f"{table_name}.weeks_required must be positive")
        projects.append(
            ConstructionProject(
                building_key=building_key,
                progress=_optional_number(item, "progress", table_name, default=0.0),
                weeks_required=weeks_required,
                spent=_optional_number(item, "spent", table_name, default=0.0),
            )
        )
    return projects


def _good_float_table(raw: object, table_name: str) -> dict[Good, float]:
    if not raw:
        return {}
    if not isinstance(raw, dict):
        raise ValueError(f"[{table_name}] must be a table")
    result: dict[Good, float] = {}
    for key, value in raw.items():
        try:
            good = Good(key)
        except ValueError as exc:
            raise ValueError(f"unknown good in [{table_name}]: {key}") from exc
        if not isinstance(value, int | float):
            raise ValueError(f"[{table_name}] {key} must be a number")
        if value < 0:
            raise ValueError(f"[{table_name}] {key} must be non-negative")
        result[good] = float(value)
    return result


def _optional_number(
    data: dict[str, Any],
    key: str,
    table_name: str,
    default: float,
) -> float:
    value = data.get(key, default)
    if not isinstance(value, int | float):
        raise ValueError(f"[{table_name}] {key} must be a number")
    return float(value)


def _optional_non_negative_int(
    data: dict[str, Any],
    key: str,
    table_name: str,
    default: int,
) -> int:
    value = data.get(key, default)
    if not isinstance(value, int):
        raise ValueError(f"[{table_name}] {key} must be an integer")
    if value < 0:
        raise ValueError(f"[{table_name}] {key} must be non-negative")
    return value


def _validate_building_key(building_key: str) -> None:
    if building_key not in BUILDING_TYPES:
        raise ValueError(f"unknown building key: {building_key}")


def _quote(value: str) -> str:
    return json.dumps(value)


def _num(value: float) -> str:
    return f"{value:.6f}"


def _bool(value: bool) -> str:
    return "true" if value else "false"
