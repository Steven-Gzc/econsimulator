"""Load sample worlds from editable text files."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import tomllib
from typing import Any

from econsimulator.buildings import BUILDING_TYPES
from econsimulator.goods import Good
from econsimulator.market import LocalMarket
from econsimulator.pops import PopCollection, PopGroup, Profession
from econsimulator.world import AutoInvestmentPolicy, ConstructionProject, State, WorldState


@dataclass(frozen=True)
class LoadedSampleWorld:
    """A world plus run metadata loaded from a text config file."""

    world: WorldState
    source_path: Path
    chart_building_keys: list[str]
    description: str = ""


def load_sample_world(path: Path) -> LoadedSampleWorld:
    """Load a sample world from a TOML-formatted text file."""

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

    for building_key, levels in _int_table(data.get("opening_construction", {}), "opening_construction").items():
        _validate_building_key(building_key)
        world.queue_construction(building_key, levels)
    world.construction_queue.extend(_load_construction_queue(data.get("construction_queue", [])))

    chart_keys = _load_chart_building_keys(data)
    return LoadedSampleWorld(
        world=world,
        source_path=source_path,
        chart_building_keys=chart_keys,
        description=str(data.get("description", "")),
    )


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
            last_consumption=_good_float_table(pop_data.get("last_consumption", {}), f"pops.{profession_key}.last_consumption"),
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


def _validate_building_key(building_key: str) -> None:
    if building_key not in BUILDING_TYPES:
        raise ValueError(f"unknown building key: {building_key}")
