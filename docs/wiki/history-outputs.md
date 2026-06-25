# History Outputs

History recording lives in [`history.py`](../../src/econsimulator/history.py).
CSV export lives in [`history_export.py`](../../src/econsimulator/history_export.py).

## History Strategy

[`SimulationHistory`](../../src/econsimulator/history.py) stores a list of
[`HistoryPoint`](../../src/econsimulator/history.py) values.

Call [`SimulationHistory.record()`](../../src/econsimulator/history.py) to
snapshot the current simulator state. The sample runner records once at week
`0`, then once after each simulated week.

## Summary Snapshot Formulas

[`HistoryPoint`](../../src/econsimulator/history.py) stores:

- `week`
- `average_sol`
- `gdp`
- `wages`
- `dividends`
- `profits`
- `construction_spending`
- `completed_projects`
- `investment_pool`
- `construction_queue`
- `total_population`
- `building_levels`
- `goods`
- `buildings`
- `pops`

`average_sol` uses
[`average_standard_of_living()`](../../src/econsimulator/history.py):

```text
if total_population <= 0:
    average_sol = 0
else:
    average_sol =
        sum(pop.standard_of_living * pop.size for pop in pops)
        / total_population
```

Scalar fields are copied from
[`Simulator.last_stats`](../../src/econsimulator/simulator.py) and
[`WorldState`](../../src/econsimulator/world.py).

## Goods Snapshot

[`GoodHistorySnapshot`](../../src/econsimulator/history.py) stores one row per
good:

- `good`
- `supply`
- `demand`
- `price`
- `price_multiplier`
- `traded_quantity`
- `traded_value`
- `supply_value`
- `demand_value`
- `buyer_fulfillment`
- `seller_fulfillment`

The value formulas mirror
[`GoodMarketState`](../../src/econsimulator/market.py):

```text
traded_quantity = min(supply, demand)
traded_value = traded_quantity * price
supply_value = supply * price
demand_value = demand * price
```

Goods ordering follows
[`goods_in_display_order()`](../../src/econsimulator/goods.py).

## Building Snapshot

[`BuildingHistorySnapshot`](../../src/econsimulator/history.py) stores one row
per building:

- `building`
- `level`
- `target_operating_levels`
- `operating_levels`
- `staffing_ratio`
- `throughput`
- `underused_weeks`
- `unprofitable_weeks`
- `input_fulfillment`
- `sell_through`
- `employees`
- `revenue`
- `input_cost`
- `wage_bill`
- `profit`
- `dividends`
- `cash_reserve`

Formula:

```text
employees = sum(building.employees.values())
```

All other values are copied from building properties and last-week accounting
fields in [`Building`](../../src/econsimulator/buildings.py).

## Pop Snapshot

[`PopHistorySnapshot`](../../src/econsimulator/history.py) stores one row per
profession:

- `profession`
- `size`
- `employed`
- `unemployed`
- `cash`
- `standard_of_living`
- `utility_index`
- `needs_satisfaction`
- `wages`
- `dividends`
- `income`
- `last_income`
- `expenses`
- `consumption`
- `consumption_spending`

`income` is [`PopGroup.weekly_income`](../../src/econsimulator/pops.py):

```text
income = weekly_wages + weekly_dividends
```

`utility_index` is the raw Cobb-Douglas score calculated by
[`PopGroup.calculate_utility_index()`](../../src/econsimulator/pops.py).
`standard_of_living` scales that utility with
[`SOL_BASE`](../../src/econsimulator/pops.py). `last_income`, `consumption`,
and `consumption_spending` are the memory used by
[`PopGroup.plan_consumption()`](../../src/econsimulator/pops.py) in the next
week.

Profession ordering is determined by
[`_profession_order()`](../../src/econsimulator/history.py), which follows the
[`Profession`](../../src/econsimulator/pops.py) enum order.

## Series Helpers

[`SimulationHistory.weeks()`](../../src/econsimulator/history.py):

```text
weeks = [point.week for point in points]
```

[`SimulationHistory.series()`](../../src/econsimulator/history.py) supports:

```text
"average_sol" -> [point.average_sol]
"gdp" -> [point.gdp]
"investment_pool" -> [point.investment_pool]
```

[`SimulationHistory.building_series()`](../../src/econsimulator/history.py):

```text
building_series =
    [point.building_levels.get(building_key, 0) for point in points]
```

[`SimulationHistory.building_operating_series()`](../../src/econsimulator/history.py):

```text
building_operating_series =
    [point.buildings[building_key].operating_levels if present else 0]
```

These helpers are used by the chart writers and ad hoc analysis scripts.

## CSV Export Strategy

[`write_history_exports()`](../../src/econsimulator/history_export.py) writes
four separate CSV files:

- `history_summary.csv`
- `history_goods.csv`
- `history_buildings.csv`
- `history_pops.csv`

The exporter also deletes the old legacy `history.csv` if it exists:

```text
if output_dir / "history.csv" exists:
    unlink it
```

## CSV Formatting Formula

[`_fmt()`](../../src/econsimulator/history_export.py) formats floats:

```text
formatted = f"{value:.6f}"
```

Integers such as `week`, `completed_projects`, `underused_weeks`, and
`unprofitable_weeks` are written without `_fmt()`.

## CSV Columns

`history_summary.csv` columns:

```text
week, average_sol, gdp, wages, dividends, profits,
construction_spending, completed_projects, investment_pool,
construction_queue, total_population
```

`history_goods.csv` columns:

```text
week, good, supply, demand, price, price_multiplier,
traded_quantity, traded_value, supply_value, demand_value,
buyer_fulfillment, seller_fulfillment
```

`history_buildings.csv` columns:

```text
week, building, level, target_operating_levels, operating_levels,
staffing_ratio, throughput, underused_weeks, unprofitable_weeks,
input_fulfillment, sell_through, employees, revenue, input_cost,
wage_bill, profit, dividends, cash_reserve
```

`history_pops.csv` columns include the pop accounting fields plus one
consumption and spending column per good:

```text
consumption_grain
consumption_fruit
consumption_cotton
...
spending_grain
spending_fruit
spending_cotton
...
```

The ordered good list follows
[`goods_in_display_order()`](../../src/econsimulator/goods.py). The current pop
utility model only plans and records positive quantities for goods in
[`UTILITY_WEIGHTS`](../../src/econsimulator/pops.py), so columns for raw
materials are usually zero in pop rows.

## Standard Charts

[`write_sample_charts()`](../../src/econsimulator/matplotlib_charts.py) writes
PNG and SVG files for:

- `average_sol_vs_time`
- `gdp_vs_time`
- `building_levels_vs_time`
- `goods_traded_quantity_vs_time`
- `goods_traded_value_vs_time`
