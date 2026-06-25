"""Simulation runtime that advances the closed economy week by week."""

from __future__ import annotations

from dataclasses import dataclass

from econsimulator.buildings import BUILDING_TYPES, BuildingType
from econsimulator.goods import Good, goods_in_display_order
from econsimulator.market import LocalMarket
from econsimulator.world import ConstructionProject, WorldState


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

    def __init__(self, world: WorldState) -> None:
        self.world = world
        self.last_stats = WeeklyStats()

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
