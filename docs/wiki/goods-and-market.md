# Goods and Market

The goods system is defined by [`Good`](../../src/econsimulator/goods.py#L6)
and [`BASE_PRICES`](../../src/econsimulator/goods.py#L21). The local market is
implemented by [`LocalMarket`](../../src/econsimulator/market.py#L88) and one
[`GoodMarketState`](../../src/econsimulator/market.py#L21) per good.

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

Base prices come from [`BASE_PRICES`](../../src/econsimulator/goods.py#L21):

| Good | Base Price |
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

Display and CSV ordering follows [`goods_in_display_order()`](../../src/econsimulator/goods.py#L35),
which returns `list(BASE_PRICES)`.

## Market State

Each [`GoodMarketState`](../../src/econsimulator/market.py#L21) stores:

- `base_price`
- `supply`
- `demand`
- `price`
- `buyer_fulfillment`
- `seller_fulfillment`

The current price multiplier is:

```text
price_multiplier = price / base_price
```

That formula is [`GoodMarketState.price_multiplier`](../../src/econsimulator/market.py#L36).

## Order Strategy

Weekly orders are non-negative:

```text
supply += max(0, quantity)
demand += max(0, quantity)
```

Those rules are in [`GoodMarketState.add_supply()`](../../src/econsimulator/market.py#L50)
and [`GoodMarketState.add_demand()`](../../src/econsimulator/market.py#L55).

At the start of each week, supply and demand are reset to `0`, and fulfillment
is reset to `1`. The previous price remains until the market resolves again.
That strategy lives in [`GoodMarketState.reset_orders()`](../../src/econsimulator/market.py#L42).

## Price Formula

Price resolution is implemented in [`GoodMarketState.resolve()`](../../src/econsimulator/market.py#L60).

Constants:

- [`MIN_PRICE_MULTIPLIER = 0.25`](../../src/econsimulator/market.py#L10)
- [`MAX_PRICE_MULTIPLIER = 5.0`](../../src/econsimulator/market.py#L11)
- [`PRICE_ELASTICITY = 0.65`](../../src/econsimulator/market.py#L12)

The clamp helper is:

```text
clamp(value, lower, upper) = max(lower, min(upper, value))
```

Implemented by [`clamp()`](../../src/econsimulator/market.py#L15).

Cases:

```text
if supply <= 0 and demand <= 0:
    multiplier = 1
    buyer_fulfillment = 1
    seller_fulfillment = 1
```

```text
if supply <= 0 and demand > 0:
    multiplier = MAX_PRICE_MULTIPLIER
    buyer_fulfillment = 0
    seller_fulfillment = 1
```

```text
if demand <= 0 and supply > 0:
    multiplier = MIN_PRICE_MULTIPLIER
    buyer_fulfillment = 1
    seller_fulfillment = 0
```

Normal case:

```text
ratio = demand / supply
multiplier = clamp(
    ratio ** PRICE_ELASTICITY,
    MIN_PRICE_MULTIPLIER,
    MAX_PRICE_MULTIPLIER,
)
buyer_fulfillment = min(1, supply / demand)
seller_fulfillment = min(1, demand / supply)
price = base_price * multiplier
```

The final price assignment is [`self.price = self.base_price * multiplier`](../../src/econsimulator/market.py#L85).

## Market Strategy Notes

- The market is closed. There is no trade route, world market, import, or
  export system.
- Goods clear independently. Pop demand can reallocate spending across the
  utility basket through
  [`PopGroup.plan_consumption()`](../../src/econsimulator/pops.py#L122), but
  the market resolver itself does not model cross-good substitution.
- Fulfillment affects production and consumption, but unfulfilled orders do not
  carry into the next week.
