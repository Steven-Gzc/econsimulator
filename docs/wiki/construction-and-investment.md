# Construction and Auto-Investment

Construction is represented by [`ConstructionProject`](../../src/econsimulator/world.py#L32),
the world's [`construction_queue`](../../src/econsimulator/world.py#L122), and
the private [`investment_pool`](../../src/econsimulator/world.py#L121).

Auto-investment is controlled by
[`WorldState.auto_private_investment`](../../src/econsimulator/world.py#L123)
and [`AutoInvestmentPolicy`](../../src/econsimulator/world.py#L24).

## Construction Project Formula

Every [`ConstructionProject`](../../src/econsimulator/world.py#L32) builds one
level of one building type.

Project defaults:

```text
progress = 0
weeks_required = 4
spent = 0
```

Those defaults are defined on
[`ConstructionProject`](../../src/econsimulator/world.py#L32).

Weekly construction goods are computed by
[`ConstructionProject.weekly_goods()`](../../src/econsimulator/world.py#L47):

```text
weekly_good_quantity[good] =
    building_type.construction_cost[good] / weeks_required
```

## Construction Execution Formula

Construction is executed by
[`Simulator._execute_construction()`](../../src/econsimulator/simulator.py#L88).

Desired weekly cost:

```text
desired_cost =
    sum(weekly_good_quantity[good] * market[good].price)
```

Goods fulfillment:

```text
fulfillment =
    min(market[good].buyer_fulfillment for good in weekly_goods)
```

That fulfillment helper is
[`Simulator._goods_fulfillment()`](../../src/econsimulator/simulator.py#L118).
If a project has no goods, it returns `1`.

Affordability:

```text
if desired_cost <= 0:
    affordability = 1
else:
    affordability = min(1, investment_pool / desired_cost)
```

Progress and spending:

```text
progress_gain =
    (1 / weeks_required) * fulfillment * affordability

actual_spending =
    desired_cost * fulfillment * affordability

investment_pool -= actual_spending
project.spent += actual_spending
project.progress += progress_gain
```

Completion:

```text
if project.progress >= 1:
    state.add_building_level(project.building_key)
else:
    keep project in queue
```

## Buildable Capacity Formula

Local building capacity is in [`State.available_levels()`](../../src/econsimulator/world.py#L79).

For arable buildings:

```text
used =
    sum(level for buildings with same arable_land key)

available =
    max(0, arable_land[building_type.arable_land] - used)
```

For deposit buildings:

```text
used =
    sum(level for buildings with same deposit good)

available =
    max(0, deposits[building_type.deposit] - used)
```

For buildings without arable land or deposit caps:

```text
available = 999_999
```

That sentinel is returned by
[`State.available_levels()`](../../src/econsimulator/world.py#L96).

Buildable capacity after caps and queue is in
[`WorldState.available_buildable_levels()`](../../src/econsimulator/world.py#L131):

```text
local_capacity = state.available_levels(building_type)

if building_key in auto_investment_policy.building_caps:
    local_capacity =
        min(local_capacity, max(0, cap - current_level))

available_buildable_levels =
    max(0, local_capacity - queued_levels)
```

Queued levels:

```text
queued_levels =
    count(project for project in construction_queue
          if project.building_key == building_key)
```

Implemented by [`WorldState.queued_levels()`](../../src/econsimulator/world.py#L126).

## Manual Queue Strategy

[`WorldState.queue_construction()`](../../src/econsimulator/world.py#L144)
validates:

```text
building_key must exist in BUILDING_TYPES
levels must be positive
available_buildable_levels >= requested levels
```

It then appends one [`ConstructionProject`](../../src/econsimulator/world.py#L32)
per requested level.

## Auto-Investment Policy

[`AutoInvestmentPolicy`](../../src/econsimulator/world.py#L24) stores:

```text
min_expected_staffing = 0.5
building_caps = {}
```

The policy is attached to
[`WorldState.auto_investment_policy`](../../src/econsimulator/world.py#L124).

`sample1.txt` configures:

```toml
[auto_investment]
enabled = true
min_expected_staffing = 0.5

[building_caps]
service_center = 20
```

That config is parsed by
[`_load_auto_investment()`](../../src/econsimulator/world_config.py#L150).

## Auto-Investment Strategy

[`Simulator._maybe_queue_private_investment()`](../../src/econsimulator/simulator.py#L134)
uses this strategy:

1. Stop if [`WorldState.auto_private_investment`](../../src/econsimulator/world.py#L123)
   is false.
2. Stop if `construction_queue` is not empty.
3. Rank all [`BUILDING_TYPES`](../../src/econsimulator/buildings.py#L174)
   by investment score, descending.
4. Skip a building if `available_buildable_levels <= 0`.
5. Skip a building if expected staffing is below
   `auto_investment_policy.min_expected_staffing`.
6. Queue the first building whose weekly cost is affordable.

Affordability rule:

```text
investment_pool >= weekly_cost * 2
```

The hard-coded multiplier `2` is in
[`Simulator._maybe_queue_private_investment()`](../../src/econsimulator/simulator.py#L149).

## Investment Score Formula

[`Simulator._investment_score()`](../../src/econsimulator/simulator.py#L154)
computes:

```text
output_score =
    sum(output_quantity * market[good].price_multiplier)

input_score =
    sum(input_quantity * market[good].price_multiplier)

investment_score = output_score - input_score * 0.65
```

The hard-coded input penalty is `0.65`.

This is a simple price-signal heuristic. It is not a real expected-profit
forecast.

## Weekly Cost Formula for Auto-Investment

[`Simulator._construction_weekly_cost()`](../../src/econsimulator/simulator.py#L166):

```text
weekly_cost =
    sum(
        construction_cost[good] / 4 * market[good].price
    )
```

The divisor `4` mirrors the default
[`ConstructionProject.weeks_required`](../../src/econsimulator/world.py#L38).

## Expected Staffing Formula

[`Simulator._expected_staffing_ratio()`](../../src/econsimulator/simulator.py#L172)
estimates whether a new level can be staffed.

```text
required = building_type.method.workforce
total_required = sum(required.values())
```

If `total_required <= 0`, expected staffing is `1`.

For each profession:

```text
available = pops.get_profession_unemployed(profession)
hired = min(available, requested)
remaining = requested - hired
```

If remaining workers are needed and the profession is not peasants:

```text
converted = min(peasant_pool, remaining)
peasant_pool -= converted
hired += converted
```

Final formula:

```text
expected_staffing_ratio =
    min(1, staffed / total_required)
```

The unemployment read is
[`PopCollection.get_profession_unemployed()`](../../src/econsimulator/pops.py#L150).

## Investment Pool Sources

The investment pool receives 20 percent of positive building profit in
[`Simulator._run_week()`](../../src/econsimulator/simulator.py#L63):

```text
if building.last_profit > 0:
    investment_pool += building.last_profit * 0.20
```

Construction spending subtracts from the same pool in
[`Simulator._execute_construction()`](../../src/econsimulator/simulator.py#L104).
