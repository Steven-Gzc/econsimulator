"""History collection helpers for sample runs and charts."""

from __future__ import annotations

from dataclasses import dataclass, field

from econsimulator.buildings import BUILDING_TYPES
from econsimulator.goods import goods_in_display_order
from econsimulator.pops import Profession
from econsimulator.simulator import Simulator


@dataclass(frozen=True)
class GoodHistorySnapshot:
    """One good's market state for a recorded week."""

    good: str
    supply: float
    demand: float
    price: float
    price_multiplier: float
    traded_quantity: float
    traded_value: float
    supply_value: float
    demand_value: float
    buyer_fulfillment: float
    seller_fulfillment: float


@dataclass(frozen=True)
class BuildingHistorySnapshot:
    """One building's accounting state for a recorded week."""

    building: str
    level: int
    target_operating_levels: float
    operating_levels: float
    staffing_ratio: float
    throughput: float
    underused_weeks: int
    unprofitable_weeks: int
    input_fulfillment: float
    sell_through: float
    employees: float
    revenue: float
    input_cost: float
    wage_bill: float
    profit: float
    dividends: float
    cash_reserve: float


@dataclass(frozen=True)
class PopHistorySnapshot:
    """One profession group's state for a recorded week."""

    profession: str
    size: float
    employed: float
    unemployed: float
    cash: float
    standard_of_living: float
    needs_satisfaction: float
    utility_index: float
    last_income: float
    wages: float
    dividends: float
    income: float
    expenses: float
    consumption: dict[str, float] = field(default_factory=dict)
    consumption_spending: dict[str, float] = field(default_factory=dict)


@dataclass
class HistoryPoint:
    """One recorded weekly observation."""

    week: int
    average_sol: float
    gdp: float
    wages: float
    dividends: float
    profits: float
    construction_spending: float
    completed_projects: int
    investment_pool: float
    construction_queue: int
    total_population: float
    building_levels: dict[str, int] = field(default_factory=dict)
    goods: dict[str, GoodHistorySnapshot] = field(default_factory=dict)
    buildings: dict[str, BuildingHistorySnapshot] = field(default_factory=dict)
    pops: dict[str, PopHistorySnapshot] = field(default_factory=dict)


class SimulationHistory:
    """Time series recorder for one simulator run."""

    def __init__(self) -> None:
        self.points: list[HistoryPoint] = []

    def record(self, simulator: Simulator) -> HistoryPoint:
        """Record the simulator's current state."""

        world = simulator.world
        point = HistoryPoint(
            week=world.week,
            average_sol=average_standard_of_living(simulator),
            gdp=simulator.last_stats.gdp,
            wages=simulator.last_stats.wages,
            dividends=simulator.last_stats.dividends,
            profits=simulator.last_stats.profits,
            construction_spending=simulator.last_stats.construction_spending,
            completed_projects=simulator.last_stats.completed_projects,
            investment_pool=world.investment_pool,
            construction_queue=len(world.construction_queue),
            total_population=world.pops.total_population,
            building_levels={
                key: world.state.building_levels(key)
                for key in BUILDING_TYPES
            },
            goods={
                good.value: GoodHistorySnapshot(
                    good=good.value,
                    supply=world.market[good].supply,
                    demand=world.market[good].demand,
                    price=world.market[good].price,
                    price_multiplier=world.market[good].price_multiplier,
                    traded_quantity=world.market[good].traded_quantity,
                    traded_value=world.market[good].traded_value,
                    supply_value=world.market[good].supply_value,
                    demand_value=world.market[good].demand_value,
                    buyer_fulfillment=world.market[good].buyer_fulfillment,
                    seller_fulfillment=world.market[good].seller_fulfillment,
                )
                for good in goods_in_display_order()
            },
            buildings={
                building.key: BuildingHistorySnapshot(
                    building=building.key,
                    level=building.level,
                    target_operating_levels=building.target_operating_levels or 0.0,
                    operating_levels=building.operating_levels,
                    staffing_ratio=building.staffing_ratio,
                    throughput=building.last_throughput,
                    underused_weeks=building.underused_weeks,
                    unprofitable_weeks=building.unprofitable_weeks,
                    input_fulfillment=building.last_input_fulfillment,
                    sell_through=building.last_sell_through,
                    employees=sum(building.employees.values()),
                    revenue=building.last_revenue,
                    input_cost=building.last_input_cost,
                    wage_bill=building.last_wage_bill,
                    profit=building.last_profit,
                    dividends=building.last_dividends,
                    cash_reserve=building.cash_reserve,
                )
                for building in sorted(world.state.buildings, key=lambda item: item.key)
            },
            pops={
                profession.value: PopHistorySnapshot(
                    profession=profession.value,
                    size=pop.size,
                    employed=pop.employed,
                    unemployed=pop.unemployed,
                    cash=pop.cash,
                    standard_of_living=pop.standard_of_living,
                    needs_satisfaction=pop.weekly_needs_satisfaction,
                    utility_index=pop.utility_index,
                    last_income=pop.last_income,
                    wages=pop.weekly_wages,
                    dividends=pop.weekly_dividends,
                    income=pop.weekly_income,
                    expenses=pop.weekly_expenses,
                    consumption={
                        good.value: pop.last_consumption.get(good, 0.0)
                        for good in goods_in_display_order()
                    },
                    consumption_spending={
                        good.value: pop.last_consumption_spending.get(good, 0.0)
                        for good in goods_in_display_order()
                    },
                )
                for profession, pop in sorted(
                    world.pops.groups.items(),
                    key=lambda item: _profession_order(item[0]),
                )
            },
        )
        self.points.append(point)
        return point

    def weeks(self) -> list[float]:
        """Recorded weeks."""

        return [point.week for point in self.points]

    def series(self, name: str) -> list[float]:
        """Return a named scalar series."""

        if name == "average_sol":
            return [point.average_sol for point in self.points]
        if name == "gdp":
            return [point.gdp for point in self.points]
        if name == "investment_pool":
            return [point.investment_pool for point in self.points]
        raise KeyError(f"unknown history series: {name}")

    def building_series(self, building_key: str) -> list[float]:
        """Return building levels over time for a building key."""

        return [point.building_levels.get(building_key, 0) for point in self.points]

    def building_operating_series(self, building_key: str) -> list[float]:
        """Return operating levels over time for a building key."""

        return [
            point.buildings[building_key].operating_levels
            if building_key in point.buildings
            else 0.0
            for point in self.points
        ]


def average_standard_of_living(simulator: Simulator) -> float:
    """Return population-weighted average SoL."""

    world = simulator.world
    total_population = world.pops.total_population
    if total_population <= 0.0:
        return 0.0
    return sum(
        pop.standard_of_living * pop.size
        for pop in world.pops
    ) / total_population


def _profession_order(profession: Profession) -> int:
    return list(Profession).index(profession)
