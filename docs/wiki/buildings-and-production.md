# Buildings and Production

Buildings are defined in [`buildings.py`](../../src/econsimulator/buildings.py).
The main code symbols are [`ProductionMethod`](../../src/econsimulator/buildings.py#L12),
[`BuildingType`](../../src/econsimulator/buildings.py#L29),
[`Building`](../../src/econsimulator/buildings.py#L41), and
[`BUILDING_TYPES`](../../src/econsimulator/buildings.py#L174).

## Building Data Strategy

Each [`BuildingType`](../../src/econsimulator/buildings.py#L29) has:

- `key`
- `name`
- one fixed [`ProductionMethod`](../../src/econsimulator/buildings.py#L12)
- `construction_cost`
- optional `arable_land`
- optional `deposit`

Each [`ProductionMethod`](../../src/econsimulator/buildings.py#L12) has:

- `inputs`
- `outputs`
- `workforce`
- `wage_multiplier`

There is currently exactly one production method per building type.

## Building Recipes

Recipes are held in [`BUILDING_TYPES`](../../src/econsimulator/buildings.py#L174).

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

Construction costs are also in [`BUILDING_TYPES`](../../src/econsimulator/buildings.py#L174):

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

[`ProductionMethod.total_workforce`](../../src/econsimulator/buildings.py#L22):

```text
total_workforce_per_level = sum(workforce.values())
```

[`Building.required_workforce`](../../src/econsimulator/buildings.py#L69):

```text
required_workforce[profession] =
    production_method.workforce[profession] * building.level
```

## Staffing Formula

[`Building.staffing_ratio`](../../src/econsimulator/buildings.py#L78):

```text
required = sum(required_workforce.values())
if required <= 0:
    staffing_ratio = 1
else:
    staffing_ratio = min(1, sum(employees.values()) / required)
```

Buildings call [`PopCollection.recruit()`](../../src/econsimulator/pops.py#L166)
for each requested profession in [`Building.staff()`](../../src/econsimulator/buildings.py#L105).

## Order Formulas

[`Building.add_orders()`](../../src/econsimulator/buildings.py#L114)
uses `labor_fill = staffing_ratio`.

Input demand:

```text
demand[good] += input_quantity * level * labor_fill
```

Output supply:

```text
supply[good] += output_quantity * level * labor_fill
```

This means understaffed buildings place proportionally smaller input and output
orders.

## Throughput Formula

[`Building._input_fulfillment()`](../../src/econsimulator/buildings.py#L151):

```text
if method.inputs is empty:
    input_fill = 1
else:
    input_fill = min(market[input_good].buyer_fulfillment)
```

[`Building.execute_week()`](../../src/econsimulator/buildings.py#L124):

```text
throughput = labor_fill * input_fill
last_throughput = throughput
```

## Cost and Revenue Formulas

Input cost in [`Building.execute_week()`](../../src/econsimulator/buildings.py#L133):

```text
last_input_cost =
    sum(
        input_quantity
        * level
        * labor_fill
        * market[good].buyer_fulfillment
        * market[good].price
    )
```

Revenue in [`Building.execute_week()`](../../src/econsimulator/buildings.py#L137):

```text
last_revenue =
    sum(
        output_quantity
        * level
        * throughput
        * market[good].seller_fulfillment
        * market[good].price
    )
```

## Wage Formula

[`Building._pay_wages()`](../../src/econsimulator/buildings.py#L158)
uses [`BASE_WEEKLY_WAGE`](../../src/econsimulator/pops.py#L34) and
[`PROFESSION_WAGE_WEIGHTS`](../../src/econsimulator/pops.py#L25):

```text
wage_per_worker =
    BASE_WEEKLY_WAGE
    * PROFESSION_WAGE_WEIGHTS[profession]
    * production_method.wage_multiplier

amount = employees * wage_per_worker
wage_bill += amount
```

Wage income is paid to pops through
[`PopGroup.receive_wages()`](../../src/econsimulator/pops.py#L104).

## Profit, Dividends, and Cash Reserve

[`Building.execute_week()`](../../src/econsimulator/buildings.py#L124)
computes:

```text
last_profit = last_revenue - last_input_cost - last_wage_bill
```

If positive:

```text
last_dividends = last_profit * 0.65
capitalists.receive_dividends(last_dividends)
cash_reserve += last_profit - last_dividends
```

The hard-coded dividend share is `0.65` in
[`Building.execute_week()`](../../src/econsimulator/buildings.py#L144).

If profit is non-positive:

```text
cash_reserve += last_profit
```

There is no bankruptcy rule yet. Cash reserve can become negative.

## Productivity Formula

[`Building.productivity`](../../src/econsimulator/buildings.py#L87):

```text
workers = max(1, sum(employees.values()))
productivity = last_profit / workers
```

This avoids division by zero by treating an empty workforce as `1` worker for
the calculation.
