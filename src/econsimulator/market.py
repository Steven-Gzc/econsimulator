"""Closed local goods market with supply, demand, prices, and shortages."""

from __future__ import annotations

from dataclasses import dataclass

from econsimulator.goods import BASE_PRICES, Good, goods_in_display_order


MIN_PRICE_MULTIPLIER = 0.10
MAX_PRICE_MULTIPLIER = 10.0
PRICE_ADJUSTMENT_RATE = 0.08


def clamp(value: float, lower: float, upper: float) -> float:
    """Constrain a value to an inclusive range."""

    return max(lower, min(upper, value))


@dataclass
class GoodMarketState:
    """Weekly market state for one good."""

    good: Good
    base_price: float
    supply: float = 0.0
    demand: float = 0.0
    price: float = 0.0
    buyer_fulfillment: float = 1.0
    seller_fulfillment: float = 1.0

    def __post_init__(self) -> None:
        self.price = self.base_price

    @property
    def price_multiplier(self) -> float:
        """Current price divided by the default starting price."""

        return self.price / self.base_price

    @property
    def traded_quantity(self) -> float:
        """Quantity that actually trades after fulfillment."""

        return min(self.supply, self.demand)

    @property
    def traded_value(self) -> float:
        """Market value of fulfilled trade this week."""

        return self.traded_quantity * self.price

    @property
    def supply_value(self) -> float:
        """Market value of supplied goods at the current price."""

        return self.supply * self.price

    @property
    def demand_value(self) -> float:
        """Market value of demanded goods at the current price."""

        return self.demand * self.price

    def reset_orders(self) -> None:
        """Clear weekly buy and sell orders while keeping the last price."""

        self.supply = 0.0
        self.demand = 0.0
        self.buyer_fulfillment = 1.0
        self.seller_fulfillment = 1.0

    def add_supply(self, quantity: float) -> None:
        """Add weekly sell orders."""

        self.supply += max(0.0, quantity)

    def add_demand(self, quantity: float) -> None:
        """Add weekly buy orders."""

        self.demand += max(0.0, quantity)

    def resolve(self) -> None:
        """Resolve fulfillment and move price gradually from weekly imbalance."""

        if self.supply <= 0.0 and self.demand <= 0.0:
            self.buyer_fulfillment = 1.0
            self.seller_fulfillment = 1.0
        elif self.supply <= 0.0:
            self.buyer_fulfillment = 0.0
            self.seller_fulfillment = 1.0
            self._move_price(upward=True, imbalance=1.0)
        elif self.demand <= 0.0:
            self.buyer_fulfillment = 1.0
            self.seller_fulfillment = 0.0
            self._move_price(upward=False, imbalance=1.0)
        else:
            self.buyer_fulfillment = min(1.0, self.supply / self.demand)
            self.seller_fulfillment = min(1.0, self.demand / self.supply)
            if self.demand > self.supply:
                imbalance = (self.demand - self.supply) / self.demand
                self._move_price(upward=True, imbalance=imbalance)
            elif self.supply > self.demand:
                imbalance = (self.supply - self.demand) / self.supply
                self._move_price(upward=False, imbalance=imbalance)

    def _move_price(self, upward: bool, imbalance: float) -> None:
        """Adjust the runtime price within broad default-price bounds."""

        bounded_imbalance = clamp(imbalance, 0.0, 1.0)
        adjustment = PRICE_ADJUSTMENT_RATE * bounded_imbalance
        if upward:
            self.price *= 1.0 + adjustment
        else:
            self.price *= max(0.0, 1.0 - adjustment)
        self.price = clamp(
            self.price,
            self.base_price * MIN_PRICE_MULTIPLIER,
            self.base_price * MAX_PRICE_MULTIPLIER,
        )


class LocalMarket:
    """One closed market containing all local goods."""

    def __init__(self) -> None:
        self.goods: dict[Good, GoodMarketState] = {
            good: GoodMarketState(good=good, base_price=BASE_PRICES[good])
            for good in goods_in_display_order()
        }

    def __getitem__(self, good: Good) -> GoodMarketState:
        return self.goods[good]

    def reset_orders(self) -> None:
        """Clear weekly supply and demand for every good."""

        for state in self.goods.values():
            state.reset_orders()

    def add_supply(self, good: Good, quantity: float) -> None:
        """Add supply for a good."""

        self.goods[good].add_supply(quantity)

    def add_demand(self, good: Good, quantity: float) -> None:
        """Add demand for a good."""

        self.goods[good].add_demand(quantity)

    def resolve(self) -> None:
        """Resolve all good markets independently."""

        for state in self.goods.values():
            state.resolve()
