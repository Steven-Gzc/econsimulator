# Goods and Market

The goods system is defined by [`Good`](../../src/econsimulator/goods.py) and
[`BASE_PRICES`](../../src/econsimulator/goods.py). The local market runtime is
implemented by [`LocalMarket`](../../src/econsimulator/market.py), with one
[`GoodMarketState`](../../src/econsimulator/market.py) per good.

## Goods

Current goods:

- `grain`
- `fruit`
- `cotton`
- `wood`
- `iron`
- `coal`
- `tools`
- `clothes`
- `furniture`
- `services`

[`BASE_PRICES`](../../src/econsimulator/goods.py) are default starting prices
and broad clamp anchors. They are no longer treated as fair prices that the
market snaps back to every week.

| Good | Default Price |
| --- | ---: |
| grain | 20 |
| fruit | 30 |
| cotton | 30 |
| wood | 20 |
| iron | 40 |
| coal | 30 |
| tools | 60 |
| clothes | 50 |
| furniture | 60 |
| services | 30 |

Display and CSV ordering follows
[`goods_in_display_order()`](../../src/econsimulator/goods.py), which returns
`list(BASE_PRICES)`.

## Market State

Each [`GoodMarketState`](../../src/econsimulator/market.py) stores:

- `base_price`
- `supply`
- `demand`
- `price`
- `buyer_fulfillment`
- `seller_fulfillment`

Derived reporting fields:

```text
price_multiplier = price / base_price
traded_quantity = min(supply, demand)
traded_value = traded_quantity * price
supply_value = supply * price
demand_value = demand * price
```

These are implemented by
[`GoodMarketState.price_multiplier`](../../src/econsimulator/market.py),
[`GoodMarketState.traded_quantity`](../../src/econsimulator/market.py),
[`GoodMarketState.traded_value`](../../src/econsimulator/market.py),
[`GoodMarketState.supply_value`](../../src/econsimulator/market.py), and
[`GoodMarketState.demand_value`](../../src/econsimulator/market.py).

## Order Strategy

Weekly orders are non-negative:

```text
supply += max(0, quantity)
demand += max(0, quantity)
```

Those rules are in [`GoodMarketState.add_supply()`](../../src/econsimulator/market.py)
and [`GoodMarketState.add_demand()`](../../src/econsimulator/market.py).

At the start of each week, supply and demand reset to `0`, fulfillment resets
to `1`, and the previous runtime `price` remains. That strategy lives in
[`GoodMarketState.reset_orders()`](../../src/econsimulator/market.py).

## Fulfillment Formula

Price resolution is implemented in
[`GoodMarketState.resolve()`](../../src/econsimulator/market.py).

No orders:

```text
if supply <= 0 and demand <= 0:
    buyer_fulfillment = 1
    seller_fulfillment = 1
    price stays unchanged
```

No supply:

```text
if supply <= 0 and demand > 0:
    buyer_fulfillment = 0
    seller_fulfillment = 1
    price moves upward with imbalance = 1
```

No demand:

```text
if demand <= 0 and supply > 0:
    buyer_fulfillment = 1
    seller_fulfillment = 0
    price moves downward with imbalance = 1
```

Normal case:

```text
buyer_fulfillment = min(1, supply / demand)
seller_fulfillment = min(1, demand / supply)
```

When demand exceeds supply:

```text
imbalance = (demand - supply) / demand
price moves upward
```

When supply exceeds demand:

```text
imbalance = (supply - demand) / supply
price moves downward
```

## Price Movement Formula

Runtime price movement uses these constants in
[`market.py`](../../src/econsimulator/market.py):

- [`MIN_PRICE_MULTIPLIER`](../../src/econsimulator/market.py) = `0.10`
- [`MAX_PRICE_MULTIPLIER`](../../src/econsimulator/market.py) = `10.0`
- [`PRICE_ADJUSTMENT_RATE`](../../src/econsimulator/market.py) = `0.08`

The clamp helper is:

```text
clamp(value, lower, upper) = max(lower, min(upper, value))
```

Implemented by [`clamp()`](../../src/econsimulator/market.py).

[`GoodMarketState._move_price()`](../../src/econsimulator/market.py) applies:

```text
bounded_imbalance = clamp(imbalance, 0, 1)
adjustment = PRICE_ADJUSTMENT_RATE * bounded_imbalance

if upward:
    price = price * (1 + adjustment)
else:
    price = price * (1 - adjustment)

price = clamp(
    price,
    base_price * MIN_PRICE_MULTIPLIER,
    base_price * MAX_PRICE_MULTIPLIER,
)
```

This means a shortage or glut changes price gradually instead of recalculating
price directly from a demand/supply ratio.

## Config and Save Strategy

World files can set current runtime prices in `[market_prices]`:

```toml
[market_prices]
grain = 21.5
services = 29.0
```

If a good is omitted, [`LocalMarket`](../../src/econsimulator/market.py) uses
the corresponding [`BASE_PRICES`](../../src/econsimulator/goods.py) default.
Saved worlds write all current market prices so a warm-start run continues from
the same price state.

## Market Strategy Notes

- The market is closed. There is no trade route, world market, import, or
  export system.
- Goods clear independently. Pop demand can reallocate spending across the
  utility basket through
  [`PopGroup.plan_consumption()`](../../src/econsimulator/pops.py), but the
  market resolver itself does not model cross-good substitution.
- Fulfillment affects production and consumption, but unfulfilled orders and
  unsold output do not carry into the next week as inventories.
