"""World generation, resources, laws, buildings, and construction queue."""

from __future__ import annotations

from dataclasses import dataclass, field
import random

from econsimulator.buildings import BUILDING_TYPES, Building, BuildingType
from econsimulator.goods import Good
from econsimulator.market import LocalMarket
from econsimulator.pops import PopCollection, PopGroup, Profession


@dataclass(frozen=True)
class LawSet:
    """Fixed law setup for the prototype."""

    economy: str = "Laissez-faire"
    trade: str = "Closed local market"
    taxation: str = "Ignored"
    construction_control: str = "Private investment pool"


@dataclass
class AutoInvestmentPolicy:
    """Controls used by laissez-faire private auto-investment."""

    min_expected_staffing: float = 0.5
    building_caps: dict[str, int] = field(default_factory=dict)


@dataclass
class ConstructionProject:
    """A one-level building project funded by the investment pool."""

    building_key: str
    progress: float = 0.0
    weeks_required: int = 4
    spent: float = 0.0

    @property
    def building_type(self) -> BuildingType:
        """Building type being constructed."""

        return BUILDING_TYPES[self.building_key]

    def weekly_goods(self) -> dict[Good, float]:
        """Goods demanded each week at full construction speed."""

        return {
            good: quantity / self.weeks_required
            for good, quantity in self.building_type.construction_cost.items()
        }


@dataclass
class State:
    """The single piece of land in the closed economy."""

    name: str
    arable_land: dict[str, int]
    deposits: dict[Good, int]
    buildings: list[Building] = field(default_factory=list)

    def find_building(self, building_key: str) -> Building | None:
        """Return the aggregated building for a key, if it exists."""

        for building in self.buildings:
            if building.key == building_key:
                return building
        return None

    def building_levels(self, building_key: str) -> int:
        """Current built levels for a building type."""

        building = self.find_building(building_key)
        return building.level if building else 0

    def available_levels(self, building_type: BuildingType) -> int:
        """Remaining local capacity for a building type."""

        if building_type.arable_land is not None:
            used = sum(
                building.level
                for building in self.buildings
                if building.building_type.arable_land == building_type.arable_land
            )
            return max(0, self.arable_land.get(building_type.arable_land, 0) - used)
        if building_type.deposit is not None:
            used = sum(
                building.level
                for building in self.buildings
                if building.building_type.deposit == building_type.deposit
            )
            return max(0, self.deposits.get(building_type.deposit, 0) - used)
        return 999_999

    def add_building_level(self, building_key: str, levels: int = 1) -> None:
        """Add completed building levels to the state."""

        building_type = BUILDING_TYPES[building_key]
        if self.available_levels(building_type) < levels:
            raise ValueError(f"not enough local capacity for {building_type.name}")

        building = self.find_building(building_key)
        if building is None:
            self.buildings.append(Building(building_type=building_type, level=levels))
            return
        building.level += levels


@dataclass
class WorldState:
    """Complete simulation state."""

    week: int
    state: State
    market: LocalMarket
    pops: PopCollection
    laws: LawSet = field(default_factory=LawSet)
    investment_pool: float = 8_000.0
    construction_queue: list[ConstructionProject] = field(default_factory=list)
    auto_private_investment: bool = True
    auto_investment_policy: AutoInvestmentPolicy = field(default_factory=AutoInvestmentPolicy)

    def queued_levels(self, building_key: str) -> int:
        """Queued but unfinished levels for a building type."""

        return sum(1 for project in self.construction_queue if project.building_key == building_key)

    def available_buildable_levels(self, building_key: str) -> int:
        """Remaining buildable levels after local capacity, caps, and queue."""

        if building_key not in BUILDING_TYPES:
            raise KeyError(f"unknown building type: {building_key}")

        building_type = BUILDING_TYPES[building_key]
        local_capacity = self.state.available_levels(building_type)
        cap = self.auto_investment_policy.building_caps.get(building_key)
        if cap is not None:
            local_capacity = min(local_capacity, max(0, cap - self.state.building_levels(building_key)))
        return max(0, local_capacity - self.queued_levels(building_key))

    def queue_construction(self, building_key: str, levels: int = 1) -> list[ConstructionProject]:
        """Queue private construction projects if local capacity exists."""

        if building_key not in BUILDING_TYPES:
            raise KeyError(f"unknown building type: {building_key}")
        if levels <= 0:
            raise ValueError("levels must be positive")

        building_type = BUILDING_TYPES[building_key]
        available = self.available_buildable_levels(building_key)
        if available < levels:
            raise ValueError(f"only {available} local levels available for {building_type.name}")

        projects = [ConstructionProject(building_key=building_key) for _ in range(levels)]
        self.construction_queue.extend(projects)
        return projects


class WorldGenerator:
    """Factory for repeatable one-state worlds."""

    @staticmethod
    def default(seed: int | None = 7) -> WorldState:
        """Create a small balanced world with resources and starter industry."""

        rng = random.Random(seed)
        state = State(
            name="One County",
            arable_land={
                "grain": rng.randint(18, 24),
                "fruit": rng.randint(6, 10),
                "cotton": rng.randint(6, 10),
            },
            deposits={
                Good.WOOD: rng.randint(10, 14),
                Good.IRON: rng.randint(8, 12),
                Good.COAL: rng.randint(8, 12),
            },
        )

        for building_key, levels in {
            "grain_farm": 7,
            "fruit_plantation": 2,
            "cotton_plantation": 2,
            "logging_camp": 4,
            "iron_mine": 3,
            "coal_mine": 2,
            "tool_workshop": 2,
            "textile_mill": 1,
            "furniture_workshop": 1,
            "service_center": 1,
        }.items():
            state.add_building_level(building_key, levels)

        pops = PopCollection(
            groups={
                Profession.PEASANTS: PopGroup(Profession.PEASANTS, size=18_000.0, cash=5_000.0),
                Profession.FARMERS: PopGroup(Profession.FARMERS, size=4_500.0, cash=3_000.0),
                Profession.LABORERS: PopGroup(Profession.LABORERS, size=4_500.0, cash=3_000.0),
                Profession.MACHINISTS: PopGroup(Profession.MACHINISTS, size=1_200.0, cash=2_000.0),
                Profession.CAPITALISTS: PopGroup(Profession.CAPITALISTS, size=300.0, cash=10_000.0),
            }
        )

        return WorldState(
            week=0,
            state=state,
            market=LocalMarket(),
            pops=pops,
        )
