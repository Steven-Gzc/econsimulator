# History Outputs

History recording lives in [`history.py`](../../src/econsimulator/history.py).
CSV export lives in [`history_export.py`](../../src/econsimulator/history_export.py).

## History Strategy

[`SimulationHistory`](../../src/econsimulator/history.py#L81) stores a list of
[`HistoryPoint`](../../src/econsimulator/history.py#L60) values.

Call [`SimulationHistory.record()`](../../src/econsimulator/history.py#L87) to
snapshot the current simulator state. The sample runner records once at week
`0`, then once after each simulated week.

## Summary Snapshot Formulas

[`HistoryPoint`](../../src/econsimulator/history.py#L60) stores:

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

`average_sol` uses [`average_standard_of_living()`](../../src/econsimulator/history.py#L180):

```text
if total_population <= 0:
    average_sol = 0
else:
    average_sol =
        sum(pop.standard_of_living * pop.size for pop in pops)
        / total_population
```

Scalar fields are copied from
[`Simulator.last_stats`](../../src/econsimulator/simulator.py#L30) and
[`WorldState`](../../src/econsimulator/world.py#L112).

## Goods Snapshot

[`GoodHistorySnapshot`](../../src/econsimulator/history.py#L13) stores one row
per good:

- `good`
- `supply`
- `demand`
- `price`
- `price_multiplier`
- `buyer_fulfillment`
- `seller_fulfillment`

The snapshot reads from [`GoodMarketState`](../../src/econsimulator/market.py#L21)
in [`SimulationHistory.record()`](../../src/econsimulator/history.py#L107).

Goods ordering follows [`goods_in_display_order()`](../../src/econsimulator/goods.py#L35).

## Building Snapshot

[`BuildingHistorySnapshot`](../../src/econsimulator/history.py#L26) stores one
row per building:

- `building`
- `level`
- `staffing_ratio`
- `throughput`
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
fields in [`Building`](../../src/econsimulator/buildings.py#L41).

## Pop Snapshot

[`PopHistorySnapshot`](../../src/econsimulator/history.py#L43) stores one row
per profession:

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

`income` is [`PopGroup.weekly_income`](../../src/econsimulator/pops.py#L73):

```text
income = weekly_wages + weekly_dividends
```

`utility_index` is the raw Cobb-Douglas score calculated by
[`PopGroup.calculate_utility_index()`](../../src/econsimulator/pops.py#L183).
`standard_of_living` scales that utility with
[`SOL_BASE`](../../src/econsimulator/pops.py#L53). `last_income`,
`consumption`, and `consumption_spending` are the memory used by
[`PopGroup.plan_consumption()`](../../src/econsimulator/pops.py#L122) in the
next week.

Profession ordering is determined by
[`_profession_order()`](../../src/econsimulator/history.py#L193), which follows
the [`Profession`](../../src/econsimulator/pops.py#L11) enum order.

## Series Helpers

[`SimulationHistory.weeks()`](../../src/econsimulator/history.py#L158):

```text
weeks = [point.week for point in points]
```

[`SimulationHistory.series()`](../../src/econsimulator/history.py#L163)
supports:

```text
"average_sol" -> [point.average_sol]
"gdp" -> [point.gdp]
"investment_pool" -> [point.investment_pool]
```

[`SimulationHistory.building_series()`](../../src/econsimulator/history.py#L174):

```text
building_series =
    [point.building_levels.get(building_key, 0) for point in points]
```

These helpers are used by the chart writer.

## CSV Export Strategy

[`write_history_exports()`](../../src/econsimulator/history_export.py#L11)
writes four separate CSV files:

- `history_summary.csv`
- `history_goods.csv`
- `history_buildings.csv`
- `history_pops.csv`

The exporter also deletes the old legacy `history.csv` if it exists:

```text
if output_dir / "history.csv" exists:
    unlink it
```

That cleanup is in [`write_history_exports()`](../../src/econsimulator/history_export.py#L26).

## CSV Formatting Formula

[`_fmt()`](../../src/econsimulator/history_export.py#L178) formats floats:

```text
formatted = f"{value:.6f}"
```

Integers such as `week` and `completed_projects` are written without `_fmt()`.

## CSV Columns

`history_summary.csv` columns are defined in
[`_write_summary()`](../../src/econsimulator/history_export.py#L33).

`history_goods.csv` columns are defined in
[`_write_goods()`](../../src/econsimulator/history_export.py#L69).

`history_buildings.csv` columns are defined in
[`_write_buildings()`](../../src/econsimulator/history_export.py#L100).

`history_pops.csv` columns are defined in
[`_write_pops()`](../../src/econsimulator/history_export.py#L139).

`history_pops.csv` expands consumption memory into one column per market good:

```text
consumption_grain
consumption_fruit
consumption_cotton
consumption_wood
consumption_iron
consumption_coal
consumption_tools
...
spending_grain
spending_fruit
spending_cotton
spending_wood
spending_iron
spending_coal
spending_tools
...
```

The ordered good list follows
[`goods_in_display_order()`](../../src/econsimulator/goods.py#L35). The current
pop utility model only plans and records positive quantities for goods in
[`UTILITY_WEIGHTS`](../../src/econsimulator/pops.py#L45), so columns for raw
materials are usually zero in pop rows.
