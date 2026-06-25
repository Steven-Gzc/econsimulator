"""Buildings, fixed production methods, and production accounting."""

from __future__ import annotations

from dataclasses import dataclass, field

from econsimulator.goods import Good
from econsimulator.market import LocalMarket
from econsimulator.pops import BASE_WEEKLY_WAGE, PROFESSION_WAGE_WEIGHTS, PopCollection, Profession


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
    last_revenue: float = 0.0
    last_input_cost: float = 0.0
    last_wage_bill: float = 0.0
    last_profit: float = 0.0
    last_dividends: float = 0.0
    last_throughput: float = 0.0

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
        """Workforce needed at the current level."""

        return {
            profession: amount * self.level
            for profession, amount in self.building_type.method.workforce.items()
        }

    @property
    def staffing_ratio(self) -> float:
        """Fraction of required jobs that are currently filled."""

        required = sum(self.required_workforce.values())
        if required <= 0.0:
            return 1.0
        return min(1.0, sum(self.employees.values()) / required)

    @property
    def productivity(self) -> float:
        """Profit per employee last week."""

        workers = max(1.0, sum(self.employees.values()))
        return self.last_profit / workers

    def reset_week(self) -> None:
        """Clear weekly accounting."""

        self.employees.clear()
        self.last_revenue = 0.0
        self.last_input_cost = 0.0
        self.last_wage_bill = 0.0
        self.last_profit = 0.0
        self.last_dividends = 0.0
        self.last_throughput = 0.0

    def staff(self, pops: PopCollection) -> None:
        """Fill jobs from available workers."""

        self.employees.clear()
        for profession, requested in self.required_workforce.items():
            hired = pops.recruit(profession, requested)
            if hired > 0.0:
                self.employees[profession] = hired

    def add_orders(self, market: LocalMarket) -> None:
        """Place full-week buy and sell orders at current staffing."""

        labor_fill = self.staffing_ratio
        method = self.building_type.method
        for good, quantity in method.inputs.items():
            market.add_demand(good, quantity * self.level * labor_fill)
        for good, quantity in method.outputs.items():
            market.add_supply(good, quantity * self.level * labor_fill)

    def execute_week(self, market: LocalMarket, pops: PopCollection) -> None:
        """Produce goods, pay wages, and distribute ownership income."""

        method = self.building_type.method
        labor_fill = self.staffing_ratio
        input_fill = self._input_fulfillment(market)
        throughput = labor_fill * input_fill
        self.last_throughput = throughput

        self.last_input_cost = sum(
            quantity * self.level * labor_fill * market[good].buyer_fulfillment * market[good].price
            for good, quantity in method.inputs.items()
        )
        self.last_revenue = sum(
            quantity * self.level * throughput * market[good].seller_fulfillment * market[good].price
            for good, quantity in method.outputs.items()
        )
        self.last_wage_bill = self._pay_wages(pops)
        self.last_profit = self.last_revenue - self.last_input_cost - self.last_wage_bill

        if self.last_profit > 0.0:
            self.last_dividends = self.last_profit * 0.65
            pops.get(self.owner_profession).receive_dividends(self.last_dividends)
            self.cash_reserve += self.last_profit - self.last_dividends
        else:
            self.cash_reserve += self.last_profit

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
