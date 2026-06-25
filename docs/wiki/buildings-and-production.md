# Buildings and Production

Buildings are defined in [`buildings.py`](../../src/econsimulator/buildings.py).
The main code symbols are
[`ProductionMethod`](../../src/econsimulator/buildings.py),
[`BuildingType`](../../src/econsimulator/buildings.py),
[`Building`](../../src/econsimulator/buildings.py), and
[`BUILDING_TYPES`](../../src/econsimulator/buildings.py).

## Building Data Strategy

Each [`BuildingType`](../../src/econsimulator/buildings.py) has:

- `key`
- `name`
- one fixed [`ProductionMethod`](../../src/econsimulator/buildings.py)
- `construction_cost`
- optional `arable_land`
- optional `deposit`

Each [`ProductionMethod`](../../src/econsimulator/buildings.py) has:

- `inputs`
- `outputs`
- `workforce`
- `wage_multiplier`

There is currently exactly one production method per building type.

## Runtime Building State

Each [`Building`](../../src/econsimulator/buildings.py) separates built
capacity from actual weekly operation:

- `level`: built capacity owned by the state.
- `target_operating_levels`: levels the building is trying to staff this week.
- `operating_levels`: levels actually staffed after labor recruitment.
- `cash_reserve`: retained money after profits, dividends, and losses.
- `underused_weeks`: consecutive weeks below the closure underuse threshold.
- `unprofitable_weeks`: consecutive weeks with losses or poor sell-through.
- `last_input_fulfillment`: bottleneck input fulfillment from the last market.
- `last_sell_through`: sold output divided by produced output.
- `last_sales_quantity`: sold quantity per output good.
- `last_unsold_quantity`: unsold quantity per output good.

The split lets an 8-level building operate as, for example, 5.4 active levels
without immediately deleting three built levels.

## Building Recipes

Recipes are held in [`BUILDING_TYPES`](../../src/econsimulator/buildings.py).

| Building | Inputs per Level | Outputs per Level | Workforce per Level | Wage Multiplier |
| --- | --- | --- | --- | ---: |
| `grain_farm` | none | 90 grain | 800 farmers, 100 laborers | 1.0 |
| `fruit_plantation` | none | 65 fruit | 650 farmers, 150 laborers | 1.0 |
| `cotton_plantation` | none | 70 cotton | 650 farmers, 250 laborers | 1.0 |
| `logging_camp` | none | 75 wood | 850 laborers | 1.0 |
| `iron_mine` | 5 tools | 65 iron | 700 laborers, 100 machinists | 1.1 |
| `coal_mine` | 4 tools | 60 coal | 720 laborers, 90 machinists | 1.1 |
| `tool_workshop` | 20 wood, 15 iron, 6 coal | 38 tools | 350 laborers, 450 machinists | 1.25 |
| `textile_mill` | 45 cotton, 5 tools, 5 coal | 75 clothes | 350 laborers, 500 machinists | 1.25 |
| `furniture_workshop` | 35 wood, 5 tools | 45 furniture | 350 laborers, 450 machinists | 1.2 |
| `service_center` | none | 80 services | 750 laborers, 50 machinists | 1.0 |

## Construction Costs

Construction costs are also in
[`BUILDING_TYPES`](../../src/econsimulator/buildings.py):

| Building | Construction Cost |
| --- | --- |
| `grain_farm` | 80 wood, 20 tools |
| `fruit_plantation` | 75 wood, 18 tools |
| `cotton_plantation` | 75 wood, 20 tools |
| `logging_camp` | 25 tools |
| `iron_mine` | 90 wood, 30 tools |
| `coal_mine` | 80 wood, 28 tools |
| `tool_workshop` | 120 wood, 45 tools |
| `textile_mill` | 100 wood, 50 tools |
| `furniture_workshop` | 110 wood, 45 tools |
| `service_center` | 90 wood, 20 tools |

## Workforce Formula

[`ProductionMethod.total_workforce`](../../src/econsimulator/buildings.py):

```text
total_workforce_per_level = sum(workforce.values())
```

[`Building.required_workforce`](../../src/econsimulator/buildings.py):

```text
required_workforce[profession] =
    production_method.workforce[profession] * target_operating_levels
```

`target_operating_levels` is clamped between `0` and the built `level`.

## Staffing and Operating Level Formula

Buildings call [`PopCollection.recruit()`](../../src/econsimulator/pops.py) for
each requested profession in [`Building.staff()`](../../src/econsimulator/buildings.py).

For each profession required by the production method:

```text
profession_operating_limit =
    employees[profession] / workforce_per_level[profession]
```

The actual operating level is the bottleneck:

```text
operating_levels =
    min(target_operating_levels, all profession_operating_limits)
```

If the method has no workforce, `operating_levels = target_operating_levels`.

[`Building.staffing_ratio`](../../src/econsimulator/buildings.py) reports:

```text
if target_operating_levels <= 0:
    staffing_ratio = 1
else:
    staffing_ratio = min(1, operating_levels / target_operating_levels)
```

## Order Formulas

[`Building.add_orders()`](../../src/econsimulator/buildings.py) places orders
from `operating_levels`.

Input demand:

```text
demand[good] += input_quantity_per_level * operating_levels
```

Output supply:

```text
supply[good] += output_quantity_per_level * operating_levels
```

This means an 8-level building operating 5 levels places input and output
orders for 5 levels, not for all 8 built levels.

## Throughput Formula

[`Building._input_fulfillment()`](../../src/econsimulator/buildings.py):

```text
if method.inputs is empty:
    input_fill = 1
else:
    input_fill = min(market[input_good].buyer_fulfillment)
```

[`Building.execute_week()`](../../src/econsimulator/buildings.py):

```text
production_levels = operating_levels * input_fill
last_input_fulfillment = input_fill
last_throughput = production_levels / max(level, 1)
```

`last_throughput` is therefore the used share of built capacity after input
shortages, not a full-market production multiplier.

## Cost, Revenue, and Sell-Through Formulas

Input cost:

```text
last_input_cost =
    sum(
        input_quantity_per_level
        * operating_levels
        * market[good].buyer_fulfillment
        * market[good].price
    )
```

Produced output per good:

```text
produced_quantity[good] =
    output_quantity_per_level * production_levels
```

Sold and unsold output:

```text
sold_quantity[good] =
    produced_quantity[good] * market[good].seller_fulfillment

unsold_quantity[good] =
    produced_quantity[good] - sold_quantity[good]
```

Revenue:

```text
last_revenue =
    sum(sold_quantity[good] * market[good].price)
```

Sell-through:

```text
if total_produced <= 0:
    last_sell_through = 1
else:
    last_sell_through = min(1, total_sold / total_produced)
```

These values are stored on `last_sales_quantity`,
`last_unsold_quantity`, `last_revenue`, and `last_sell_through`.

## Wage Formula

[`Building._pay_wages()`](../../src/econsimulator/buildings.py) uses
[`BASE_WEEKLY_WAGE`](../../src/econsimulator/pops.py),
[`PROFESSION_WAGE_WEIGHTS`](../../src/econsimulator/pops.py), and
`ProductionMethod.wage_multiplier`:

```text
wage_per_worker =
    BASE_WEEKLY_WAGE
    * PROFESSION_WAGE_WEIGHTS[profession]
    * production_method.wage_multiplier

amount = employees * wage_per_worker
wage_bill += amount
```

Wage income is paid to pops through
[`PopGroup.receive_wages()`](../../src/econsimulator/pops.py).

## Profit, Dividends, and Cash Reserve

[`Building.execute_week()`](../../src/econsimulator/buildings.py) computes:

```text
last_profit = last_revenue - last_input_cost - last_wage_bill
```

If positive:

```text
last_dividends = last_profit * 0.65
capitalists.receive_dividends(last_dividends)
cash_reserve += last_profit - last_dividends
```

If profit is non-positive:

```text
cash_reserve += last_profit
```

There is no bankruptcy rule yet. Cash reserve can become negative.

## Operating Strategy Constants

The growth and shrink rules use these constants in
[`buildings.py`](../../src/econsimulator/buildings.py):

- [`EXPANSION_LEVEL_STEP`](../../src/econsimulator/buildings.py) = `0.1`
- [`CONTRACTION_LEVEL_STEP`](../../src/econsimulator/buildings.py) = `0.2`
- [`SELL_THROUGH_EXPANSION_THRESHOLD`](../../src/econsimulator/buildings.py) = `0.95`
- [`LEVEL_CLOSURE_UNDERUSE_MARGIN`](../../src/econsimulator/buildings.py) = `1.5`
- [`LEVEL_CLOSURE_GRACE_WEEKS`](../../src/econsimulator/buildings.py) = `16`
- [`MINIMUM_BUILDING_LEVEL`](../../src/econsimulator/buildings.py) = `1`

## Expansion and Contraction Strategy

[`Building._update_operating_strategy()`](../../src/econsimulator/buildings.py)
runs after weekly accounting.

Shrink condition:

```text
has_unsold_output = last_sell_through < SELL_THROUGH_EXPANSION_THRESHOLD

if last_profit < 0 or has_unsold_output:
    unprofitable_weeks += 1
    target_operating_levels -= CONTRACTION_LEVEL_STEP
```

Grow condition:

```text
elif last_profit > 0
     and last_input_fulfillment >= SELL_THROUGH_EXPANSION_THRESHOLD
     and not has_unsold_output:
    unprofitable_weeks = 0
    target_operating_levels += EXPANSION_LEVEL_STEP
```

Neutral condition:

```text
else:
    unprofitable_weeks = 0
    target_operating_levels stays unchanged
```

The target is always clamped:

```text
target_operating_levels =
    clamp(target_operating_levels, 0, level)
```

This is the mechanism that lets a profitable building expand toward its built
capacity while an unprofitable or unsold-output building reduces employment and
throughput.

## Level Closure Strategy

[`Building._close_underused_level_if_needed()`](../../src/econsimulator/buildings.py)
runs after the target operating strategy.

Underuse counter:

```text
if operating_levels <= level - LEVEL_CLOSURE_UNDERUSE_MARGIN:
    underused_weeks += 1
else:
    underused_weeks = 0
```

Closure:

```text
if underused_weeks >= LEVEL_CLOSURE_GRACE_WEEKS
   and level > MINIMUM_BUILDING_LEVEL:
    level -= 1
    target_operating_levels = min(target_operating_levels, level)
    operating_levels = min(operating_levels, level)
    underused_weeks = 0
```

So an 8-level building that operates at 6.5 levels or lower for 16 straight
weeks abandons one built level and becomes a 7-level building.

## Productivity Formula

[`Building.productivity`](../../src/econsimulator/buildings.py):

```text
workers = max(1, sum(employees.values()))
productivity = last_profit / workers
```

This avoids division by zero by treating an empty workforce as `1` worker for
the calculation.
