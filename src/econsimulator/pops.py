"""Population groups, professions, labor, ownership income, and needs."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from econsimulator.goods import Good


class Profession(StrEnum):
    """Simple professional classes.

    The simulator intentionally has no race, culture, migration, literacy, or
    qualifications. Peasants can move into open professions when jobs exist.
    """

    PEASANTS = "peasants"
    FARMERS = "farmers"
    LABORERS = "laborers"
    MACHINISTS = "machinists"
    CAPITALISTS = "capitalists"


PROFESSION_WAGE_WEIGHTS: dict[Profession, float] = {
    Profession.PEASANTS: 0.5,
    Profession.FARMERS: 1.0,
    Profession.LABORERS: 1.0,
    Profession.MACHINISTS: 1.6,
    Profession.CAPITALISTS: 2.4,
}


BASE_WEEKLY_WAGE = 1.0


BASE_NEEDS_PER_PERSON: dict[Good, float] = {
    Good.GRAIN: 0.035,
    Good.CLOTHES: 0.006,
    Good.FURNITURE: 0.0015,
    Good.SERVICES: 0.004,
}


UTILITY_WEIGHTS: dict[Good, float] = {
    Good.GRAIN: 0.45,
    Good.CLOTHES: 0.25,
    Good.FURNITURE: 0.15,
    Good.SERVICES: 0.15,
}

UTILITY_EPSILON = 0.01
SOL_BASE = 10.0
CONSUMPTION_ADJUSTMENT_RATE = 0.25
PROPENSITY_TO_CONSUME = 0.95
SUBSISTENCE_BUDGET_PER_PERSON = 0.5


PROFESSION_NEED_MULTIPLIERS: dict[Profession, float] = {
    Profession.PEASANTS: 0.75,
    Profession.FARMERS: 1.0,
    Profession.LABORERS: 1.0,
    Profession.MACHINISTS: 1.25,
    Profession.CAPITALISTS: 3.0,
}


@dataclass
class PopGroup:
    """A profession-specific population group with shared accounting."""

    profession: Profession
    size: float
    cash: float
    employed: float = 0.0
    weekly_wages: float = 0.0
    weekly_dividends: float = 0.0
    weekly_expenses: float = 0.0
    weekly_needs_satisfaction: float = 1.0
    last_income: float = 0.0
    utility_index: float = 1.0
    last_consumption: dict[Good, float] = field(default_factory=dict)
    last_consumption_spending: dict[Good, float] = field(default_factory=dict)
    planned_consumption: dict[Good, float] = field(default_factory=dict)

    @property
    def unemployed(self) -> float:
        """People not currently assigned to a job this week."""

        return max(0.0, self.size - self.employed)

    @property
    def weekly_income(self) -> float:
        """Total income from wages and ownership dividends this week."""

        return self.weekly_wages + self.weekly_dividends

    @property
    def standard_of_living(self) -> float:
        """A consumption utility based standard of living score."""

        return max(1.0, SOL_BASE * self.utility_index)

    def reset_week(self) -> None:
        """Clear employment and accounting for a new simulation week."""

        self.employed = 0.0
        self.weekly_wages = 0.0
        self.weekly_dividends = 0.0
        self.weekly_expenses = 0.0
        self.planned_consumption = {}

    def desired_needs(self) -> dict[Good, float]:
        """Return reference weekly consumer goods for this pop group."""

        multiplier = PROFESSION_NEED_MULTIPLIERS[self.profession]
        return {
            good: amount * self.size * multiplier
            for good, amount in BASE_NEEDS_PER_PERSON.items()
        }

    def plan_consumption(self, prices: dict[Good, float]) -> dict[Good, float]:
        """Plan this week's demand using previous consumption and income."""

        budget = self.consumption_budget()
        previous_shares = self._previous_spending_shares()
        target_shares = self._target_spending_shares(prices)
        planned_shares = {}
        for good in UTILITY_WEIGHTS:
            planned_shares[good] = (
                (1.0 - CONSUMPTION_ADJUSTMENT_RATE) * previous_shares[good]
                + CONSUMPTION_ADJUSTMENT_RATE * target_shares[good]
            )
        planned_shares = _normalize_shares(planned_shares)
        self.planned_consumption = {
            good: budget * planned_shares[good] / max(prices.get(good, 0.0), UTILITY_EPSILON)
            for good in UTILITY_WEIGHTS
        }
        return dict(self.planned_consumption)

    def consumption_budget(self) -> float:
        """Budget used for demand planning, including a subsistence floor."""

        income_budget = self.last_income * PROPENSITY_TO_CONSUME
        subsistence_budget = self.size * SUBSISTENCE_BUDGET_PER_PERSON
        return max(income_budget, subsistence_budget)

    def receive_wages(self, amount: float) -> None:
        """Add wage income to the group."""

        self.weekly_wages += amount
        self.cash += amount

    def receive_dividends(self, amount: float) -> None:
        """Add building ownership income to the group."""

        self.weekly_dividends += amount
        self.cash += amount

    def record_consumption(
        self,
        actual_quantities: dict[Good, float],
        actual_spending: dict[Good, float],
    ) -> None:
        """Record fulfilled consumption and update utility."""

        total_spending = sum(actual_spending.values())
        cash_payment = min(self.cash, total_spending)
        self.cash -= cash_payment
        self.weekly_expenses += total_spending
        self.last_consumption = {
            good: max(0.0, actual_quantities.get(good, 0.0))
            for good in UTILITY_WEIGHTS
        }
        self.last_consumption_spending = {
            good: max(0.0, actual_spending.get(good, 0.0))
            for good in UTILITY_WEIGHTS
        }
        self.utility_index = self.calculate_utility_index(self.last_consumption)
        self.weekly_needs_satisfaction = min(1.0, self.utility_index)
        self.last_income = self.weekly_income

    def calculate_utility_index(self, consumption: dict[Good, float]) -> float:
        """Calculate Cobb-Douglas utility over normalized consumption."""

        if self.size <= 0.0:
            return 1.0

        reference = self.desired_needs()
        utility = 1.0
        for good, weight in UTILITY_WEIGHTS.items():
            reference_quantity = max(reference.get(good, 0.0), UTILITY_EPSILON)
            normalized = max(consumption.get(good, 0.0) / reference_quantity, UTILITY_EPSILON)
            utility *= normalized**weight
        return utility

    def _previous_spending_shares(self) -> dict[Good, float]:
        spending = {
            good: max(0.0, self.last_consumption_spending.get(good, 0.0))
            for good in UTILITY_WEIGHTS
        }
        if sum(spending.values()) <= 0.0:
            return dict(UTILITY_WEIGHTS)
        return _normalize_shares(spending)

    def _target_spending_shares(self, prices: dict[Good, float]) -> dict[Good, float]:
        reference = self.desired_needs()
        bang_per_buck = {}
        for good, weight in UTILITY_WEIGHTS.items():
            reference_quantity = max(reference.get(good, 0.0), UTILITY_EPSILON)
            normalized = max(
                self.last_consumption.get(good, 0.0) / reference_quantity,
                UTILITY_EPSILON,
            )
            marginal_utility = weight / normalized
            bang_per_buck[good] = marginal_utility / max(prices.get(good, 0.0), UTILITY_EPSILON)
        return _normalize_shares(bang_per_buck)


@dataclass
class PopCollection:
    """Container and labor-market helper for all pop groups."""

    groups: dict[Profession, PopGroup] = field(default_factory=dict)

    def __iter__(self):
        return iter(self.groups.values())

    def get(self, profession: Profession) -> PopGroup:
        """Return a pop group, creating an empty group if needed."""

        if profession not in self.groups:
            self.groups[profession] = PopGroup(profession=profession, size=0.0, cash=0.0)
        return self.groups[profession]

    @property
    def total_population(self) -> float:
        """Total population across professions."""

        return sum(group.size for group in self.groups.values())

    def get_profession_unemployed(self, profession: Profession | str) -> float:
        """Return unemployed people in a profession without mutating pops."""

        if isinstance(profession, str):
            profession = Profession(profession)
        group = self.groups.get(profession)
        if group is None:
            return 0.0
        return group.unemployed

    def reset_week(self) -> None:
        """Reset all pop accounting and weekly employment."""

        for group in self.groups.values():
            group.reset_week()

    def recruit(self, profession: Profession, requested: float) -> float:
        """Hire workers for a profession.

        Existing unemployed workers of the requested profession are used first.
        If there is still a shortage, unemployed peasants convert into the
        requested profession. This models "no education needed" mobility.
        """

        if requested <= 0.0:
            return 0.0

        target = self.get(profession)
        hired = min(target.unemployed, requested)
        target.employed += hired
        remaining = requested - hired

        if remaining > 0.0 and profession != Profession.PEASANTS:
            peasants = self.get(Profession.PEASANTS)
            converted = min(peasants.unemployed, remaining)
            if converted > 0.0:
                peasants.size -= converted
                target.size += converted
                target.employed += converted
                hired += converted

        return hired


def _normalize_shares(values: dict[Good, float]) -> dict[Good, float]:
    total = sum(max(0.0, value) for value in values.values())
    if total <= 0.0:
        return {
            good: 1.0 / max(len(values), 1)
            for good in values
        }
    return {
        good: max(0.0, value) / total
        for good, value in values.items()
    }
