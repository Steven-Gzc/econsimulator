"""Buildings, fixed production methods, and production accounting."""

from __future__ import annotations

from dataclasses import dataclass, field

from econsimulator.goods import Good
from econsimulator.market import LocalMarket
from econsimulator.pops import BASE_WEEKLY_WAGE, PROFESSION_WAGE_WEIGHTS, PopCollection, Profession


EXPANSION_LEVEL_STEP = 0.1
CONTRACTION_LEVEL_STEP = 0.2
SELL_THROUGH_EXPANSION_THRESHOLD = 0.95
LEVEL_CLOSURE_UNDERUSE_MARGIN = 1.5
LEVEL_CLOSURE_GRACE_WEEKS = 16
MINIMUM_BUILDING_LEVEL = 1


def _clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


@dataclass(frozen=True)
class ProductionMethod:
    """A fixed recipe for one building type."""

    name: str
    inputs: dict[Good, float]
    outputs: dict[Good, float]
    workforce: dict[Profession, float]
    wage_multiplier: float = 1.0

    @property
    def total_workforce(self) -> float:
        """Workers needed per building level."""

        return sum(self.workforce.values())


@dataclass(frozen=True)
class BuildingType:
    """A buildable economic entity with one fixed production method."""

    key: str
    name: str
    method: ProductionMethod
    construction_cost: dict[Good, float]
    arable_land: str | None = None
    deposit: Good | None = None


@dataclass
class Building:
    """A levelled building operating in a local market."""

    building_type: BuildingType
    level: int
    owner_profession: Profession = Profession.CAPITALISTS
    employees: dict[Profession, float] = field(default_factory=dict)
    cash_reserve: float = 500.0
    target_operating_levels: float | None = None
    operating_levels: float = 0.0
    underused_weeks: int = 0
    unprofitable_weeks: int = 0
    last_revenue: float = 0.0
    last_input_cost: float = 0.0
    last_wage_bill: float = 0.0
    last_profit: float = 0.0
    last_dividends: float = 0.0
    last_throughput: float = 0.0
    last_input_fulfillment: float = 1.0
    last_sell_through: float = 1.0
    last_sales_quantity: dict[Good, float] = field(default_factory=dict)
    last_unsold_quantity: dict[Good, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.target_operating_levels is None:
            self.target_operating_levels = float(self.level)
        else:
            self.target_operating_levels = self._clamped_target(self.target_operating_levels)
        self.operating_levels = self._clamped_target(self.operating_levels)

    @property
    def key(self) -> str:
        """Stable building type key."""

        return self.building_type.key

    @property
    def name(self) -> str:
        """Human-readable building name."""

        return self.building_type.name

    @property
    def required_workforce(self) -> dict[Profession, float]:
        """Workforce needed for the current target operating levels."""

        return {
            profession: amount * self._target_levels
            for profession, amount in self.building_type.method.workforce.items()
        }

    @property
    def staffing_ratio(self) -> float:
        """Fraction of target operating levels that are currently staffed."""

        target = self._target_levels
        if target <= 0.0:
            return 1.0
        return min(1.0, self.operating_levels / target)

    @property
    def productivity(self) -> float:
        """Profit per employee last week."""

        workers = max(1.0, sum(self.employees.values()))
        return self.last_profit / workers

    def reset_week(self) -> None:
        """Clear weekly accounting."""

        self.employees.clear()
        self.operating_levels = 0.0
        self.last_revenue = 0.0
        self.last_input_cost = 0.0
        self.last_wage_bill = 0.0
        self.last_profit = 0.0
        self.last_dividends = 0.0
        self.last_throughput = 0.0
        self.last_input_fulfillment = 1.0
        self.last_sell_through = 1.0
        self.last_sales_quantity.clear()
        self.last_unsold_quantity.clear()

    def staff(self, pops: PopCollection) -> None:
        """Fill jobs from available workers."""

        self.employees.clear()
        for profession, requested in self.required_workforce.items():
            hired = pops.recruit(profession, requested)
            if hired > 0.0:
                self.employees[profession] = hired
        self.operating_levels = self._staffed_operating_levels()

    def add_orders(self, market: LocalMarket) -> None:
        """Place full-week buy and sell orders at current operating levels."""

        method = self.building_type.method
        for good, quantity in method.inputs.items():
            market.add_demand(good, quantity * self.operating_levels)
        for good, quantity in method.outputs.items():
            market.add_supply(good, quantity * self.operating_levels)

    def execute_week(self, market: LocalMarket, pops: PopCollection) -> None:
        """Produce goods, pay wages, and distribute ownership income."""

        method = self.building_type.method
        input_fill = self._input_fulfillment(market)
        production_levels = self.operating_levels * input_fill
        self.last_input_fulfillment = input_fill
        self.last_throughput = production_levels / max(float(self.level), 1.0)

        self.last_input_cost = sum(
            quantity * self.operating_levels * market[good].buyer_fulfillment * market[good].price
            for good, quantity in method.inputs.items()
        )
        self.last_sales_quantity = {}
        self.last_unsold_quantity = {}
        for good, quantity in method.outputs.items():
            produced_quantity = quantity * production_levels
            sold_quantity = produced_quantity * market[good].seller_fulfillment
            self.last_sales_quantity[good] = sold_quantity
            self.last_unsold_quantity[good] = max(0.0, produced_quantity - sold_quantity)

        self.last_revenue = sum(
            quantity * market[good].price
            for good, quantity in self.last_sales_quantity.items()
        )
        self.last_sell_through = self._sell_through()
        self.last_wage_bill = self._pay_wages(pops)
        self.last_profit = self.last_revenue - self.last_input_cost - self.last_wage_bill

        if self.last_profit > 0.0:
            self.last_dividends = self.last_profit * 0.65
            pops.get(self.owner_profession).receive_dividends(self.last_dividends)
            self.cash_reserve += self.last_profit - self.last_dividends
        else:
            self.cash_reserve += self.last_profit
        self._update_operating_strategy()
        self._close_underused_level_if_needed()

    def _input_fulfillment(self, market: LocalMarket) -> float:
        """Shared shortage factor across all input goods."""

        if not self.building_type.method.inputs:
            return 1.0
        return min(market[good].buyer_fulfillment for good in self.building_type.method.inputs)

    def _pay_wages(self, pops: PopCollection) -> float:
        """Pay fixed wages to employed workers."""

        wage_bill = 0.0
        for profession, employees in self.employees.items():
            wage = (
                BASE_WEEKLY_WAGE
                * PROFESSION_WAGE_WEIGHTS[profession]
                * self.building_type.method.wage_multiplier
            )
            amount = employees * wage
            pops.get(profession).receive_wages(amount)
            wage_bill += amount
        return wage_bill

    @property
    def _target_levels(self) -> float:
        return self._clamped_target(self.target_operating_levels or 0.0)

    def _clamped_target(self, value: float) -> float:
        return _clamp(value, 0.0, float(max(0, self.level)))

    def _staffed_operating_levels(self) -> float:
        method = self.building_type.method
        target = self._target_levels
        if target <= 0.0:
            return 0.0
        if not method.workforce:
            return target

        profession_limits = [
            self.employees.get(profession, 0.0) / amount
            for profession, amount in method.workforce.items()
            if amount > 0.0
        ]
        if not profession_limits:
            return target
        return self._clamped_target(min(target, *profession_limits))

    def _sell_through(self) -> float:
        produced = sum(self.last_sales_quantity.values()) + sum(self.last_unsold_quantity.values())
        if produced <= 0.0:
            return 1.0
        return min(1.0, sum(self.last_sales_quantity.values()) / produced)

    def _update_operating_strategy(self) -> None:
        has_unsold_output = self.last_sell_through < SELL_THROUGH_EXPANSION_THRESHOLD
        if self.last_profit < 0.0 or has_unsold_output:
            self.unprofitable_weeks += 1
            next_target = self._target_levels - CONTRACTION_LEVEL_STEP
        elif self.last_profit > 0.0 and self.last_input_fulfillment >= SELL_THROUGH_EXPANSION_THRESHOLD:
            self.unprofitable_weeks = 0
            next_target = self._target_levels + EXPANSION_LEVEL_STEP
        else:
            self.unprofitable_weeks = 0
            next_target = self._target_levels

        self.target_operating_levels = self._clamped_target(next_target)

    def _close_underused_level_if_needed(self) -> None:
        if self.operating_levels <= self.level - LEVEL_CLOSURE_UNDERUSE_MARGIN:
            self.underused_weeks += 1
        else:
            self.underused_weeks = 0

        if self.underused_weeks < LEVEL_CLOSURE_GRACE_WEEKS:
            return
        if self.level <= MINIMUM_BUILDING_LEVEL:
            return

        self.level -= 1
        self.target_operating_levels = self._clamped_target(self._target_levels)
        self.operating_levels = self._clamped_target(self.operating_levels)
        self.underused_weeks = 0


BUILDING_TYPES: dict[str, BuildingType] = {
    "grain_farm": BuildingType(
        key="grain_farm",
        name="Grain Farm",
        method=ProductionMethod(
            name="Simple grain farming",
            inputs={},
            outputs={Good.GRAIN: 90.0},
            workforce={Profession.FARMERS: 800.0, Profession.LABORERS: 100.0},
        ),
        construction_cost={Good.WOOD: 80.0, Good.TOOLS: 20.0},
        arable_land="grain",
    ),
    "fruit_plantation": BuildingType(
        key="fruit_plantation",
        name="Fruit Plantation",
        method=ProductionMethod(
            name="Orchards",
            inputs={},
            outputs={Good.FRUIT: 65.0},
            workforce={Profession.FARMERS: 650.0, Profession.LABORERS: 150.0},
        ),
        construction_cost={Good.WOOD: 75.0, Good.TOOLS: 18.0},
        arable_land="fruit",
    ),
    "cotton_plantation": BuildingType(
        key="cotton_plantation",
        name="Cotton Plantation",
        method=ProductionMethod(
            name="Hand-picked cotton",
            inputs={},
            outputs={Good.COTTON: 70.0},
            workforce={Profession.FARMERS: 650.0, Profession.LABORERS: 250.0},
        ),
        construction_cost={Good.WOOD: 75.0, Good.TOOLS: 20.0},
        arable_land="cotton",
    ),
    "logging_camp": BuildingType(
        key="logging_camp",
        name="Logging Camp",
        method=ProductionMethod(
            name="Hand saws",
            inputs={},
            outputs={Good.WOOD: 75.0},
            workforce={Profession.LABORERS: 850.0},
        ),
        construction_cost={Good.TOOLS: 25.0},
        deposit=Good.WOOD,
    ),
    "iron_mine": BuildingType(
        key="iron_mine",
        name="Iron Mine",
        method=ProductionMethod(
            name="Surface mining",
            inputs={Good.TOOLS: 5.0},
            outputs={Good.IRON: 65.0},
            workforce={Profession.LABORERS: 700.0, Profession.MACHINISTS: 100.0},
            wage_multiplier=1.1,
        ),
        construction_cost={Good.WOOD: 90.0, Good.TOOLS: 30.0},
        deposit=Good.IRON,
    ),
    "coal_mine": BuildingType(
        key="coal_mine",
        name="Coal Mine",
        method=ProductionMethod(
            name="Surface coal pits",
            inputs={Good.TOOLS: 4.0},
            outputs={Good.COAL: 60.0},
            workforce={Profession.LABORERS: 720.0, Profession.MACHINISTS: 90.0},
            wage_multiplier=1.1,
        ),
        construction_cost={Good.WOOD: 80.0, Good.TOOLS: 28.0},
        deposit=Good.COAL,
    ),
    "tool_workshop": BuildingType(
        key="tool_workshop",
        name="Tool Workshop",
        method=ProductionMethod(
            name="Iron tools",
            inputs={Good.WOOD: 20.0, Good.IRON: 15.0, Good.COAL: 6.0},
            outputs={Good.TOOLS: 38.0},
            workforce={Profession.LABORERS: 350.0, Profession.MACHINISTS: 450.0},
            wage_multiplier=1.25,
        ),
        construction_cost={Good.WOOD: 120.0, Good.TOOLS: 45.0},
    ),
    "textile_mill": BuildingType(
        key="textile_mill",
        name="Textile Mill",
        method=ProductionMethod(
            name="Cotton textiles",
            inputs={Good.COTTON: 45.0, Good.TOOLS: 5.0, Good.COAL: 5.0},
            outputs={Good.CLOTHES: 75.0},
            workforce={Profession.LABORERS: 350.0, Profession.MACHINISTS: 500.0},
            wage_multiplier=1.25,
        ),
        construction_cost={Good.WOOD: 100.0, Good.TOOLS: 50.0},
    ),
    "furniture_workshop": BuildingType(
        key="furniture_workshop",
        name="Furniture Workshop",
        method=ProductionMethod(
            name="Wood furniture",
            inputs={Good.WOOD: 35.0, Good.TOOLS: 5.0},
            outputs={Good.FURNITURE: 45.0},
            workforce={Profession.LABORERS: 350.0, Profession.MACHINISTS: 450.0},
            wage_multiplier=1.2,
        ),
        construction_cost={Good.WOOD: 110.0, Good.TOOLS: 45.0},
    ),
    "service_center": BuildingType(
        key="service_center",
        name="Service Center",
        method=ProductionMethod(
            name="Local services",
            inputs={},
            outputs={Good.SERVICES: 80.0},
            workforce={Profession.LABORERS: 750.0, Profession.MACHINISTS: 50.0},
        ),
        construction_cost={Good.WOOD: 90.0, Good.TOOLS: 20.0},
    ),
}
