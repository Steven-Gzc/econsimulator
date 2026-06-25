# World and Sample Config

World state is defined in [`world.py`](../../src/econsimulator/world.py).
Editable sample worlds are loaded and saved by the runtime in
[`simulator.py`](../../src/econsimulator/simulator.py).

## Laws

[`LawSet`](../../src/econsimulator/world.py#L14) is fixed:

```text
economy = "Laissez-faire"
trade = "Closed local market"
taxation = "Ignored"
construction_control = "Private investment pool"
```

These strings are descriptive only. They do not currently switch behavior.

## World State

[`WorldState`](../../src/econsimulator/world.py#L112) stores:

- `week`
- `state`
- `market`
- `pops`
- `laws`
- `investment_pool`
- `construction_queue`
- `auto_private_investment`
- `auto_investment_policy`

The default `investment_pool` is `8_000`, defined on
[`WorldState`](../../src/econsimulator/world.py#L121).

## State Resource Strategy

[`State`](../../src/econsimulator/world.py#L56) stores:

- `name`
- `arable_land`
- `deposits`
- `buildings`

Capacity formulas are documented in
[Construction and Auto-Investment](construction-and-investment.md#buildable-capacity-formula).

## Adding Building Levels

[`State.add_building_level()`](../../src/econsimulator/world.py#L98):

```text
if available_levels(building_type) < levels:
    raise ValueError

if building does not exist:
    append Building(building_type, level=levels)
else:
    building.level += levels
```

The direct `available_levels()` check uses land/deposit capacity. Manual queue
validation uses [`WorldState.available_buildable_levels()`](../../src/econsimulator/world.py#L131),
which also includes configured caps and queued projects.

## Default World Generator

[`WorldGenerator.default()`](../../src/econsimulator/world.py#L165) creates
`One County`.

Randomized land ranges:

```text
grain arable land: randint(18, 24)
fruit arable land: randint(6, 10)
cotton arable land: randint(6, 10)
```

Randomized deposit ranges:

```text
wood deposits: randint(10, 14)
iron deposits: randint(8, 12)
coal deposits: randint(8, 12)
```

Starter buildings:

```text
grain_farm = 7
fruit_plantation = 2
cotton_plantation = 2
logging_camp = 4
iron_mine = 3
coal_mine = 2
tool_workshop = 2
textile_mill = 1
furniture_workshop = 1
service_center = 1
```

Starter pops:

```text
peasants = 18,000 cash 5,000
farmers = 4,500 cash 3,000
laborers = 4,500 cash 3,000
machinists = 1,200 cash 2,000
capitalists = 300 cash 10,000
```

## Simulator World File Loader

[`Simulator.from_world_file()`](../../src/econsimulator/simulator.py)
loads a TOML-formatted text file and returns a ready
[`Simulator`](../../src/econsimulator/simulator.py).

Runtime metadata fields:

```text
simulator.world
simulator.source_path
simulator.chart_building_keys
simulator.description
```

The loader creates:

```text
State(...)
LocalMarket()
PopCollection(...)
WorldState(...)
opening construction queue and saved construction queue
chart building list
```

An existing runtime can be replaced in place with
[`Simulator.load_world()`](../../src/econsimulator/simulator.py), which resets
`last_stats` and swaps in the loaded `WorldState`.

## Config Validation Strategy

[`_required_str()`](../../src/econsimulator/simulator.py):

```text
value must be a non-empty string
```

[`_int_table()`](../../src/econsimulator/simulator.py):

```text
section must be a table
keys must be strings
values must be integers
values must be >= 0
```

[`_deposit_table()`](../../src/econsimulator/simulator.py):

```text
deposit keys must be valid Good values
```

[`_load_pops()`](../../src/econsimulator/simulator.py):

```text
profession keys must be valid Profession values
each pop table must contain non-negative size and cash
optional pop memory fields must be non-negative numbers
last_consumption and last_consumption_spending keys must be valid goods
```

[`_load_market_prices()`](../../src/econsimulator/simulator.py):

```text
market_prices keys must be valid Good values
values must be non-negative numbers
```

[`_load_building_states()`](../../src/econsimulator/simulator.py):

```text
building_state keys must be valid building keys
target_operating_levels and operating_levels default from current building state
underused_weeks and unprofitable_weeks must be non-negative integers
cash_reserve defaults to the building's current cash reserve
target_operating_levels and operating_levels are clamped to built level
```

[`_load_construction_queue()`](../../src/econsimulator/simulator.py):

```text
construction_queue must be an array of tables
building_key must be a valid building key
weeks_required must be positive
progress and spent default to 0
```

[`_load_chart_building_keys()`](../../src/econsimulator/simulator.py):

```text
charts.building_keys must be a list of valid building keys
default = list(BUILDING_TYPES)
```

[`_load_auto_investment()`](../../src/econsimulator/simulator.py):

```text
enabled default = true
min_expected_staffing default = 0.5
0 <= min_expected_staffing <= 1
building_caps keys must be valid building keys
```

The old top-level `auto_private_investment` key is still accepted for backward
compatibility, but `[auto_investment].enabled` is preferred.

## Sample Config Sections

Supported sections:

```toml
name = "Example"
description = "..."
week = 12
investment_pool = 12000

[auto_investment]
enabled = true
min_expected_staffing = 0.5

[building_caps]
service_center = 20

[arable_land]
grain = 42

[deposits]
wood = 18

[market_prices]
grain = 18.0

[buildings]
grain_farm = 8

[building_state.grain_farm]
target_operating_levels = 7.5
operating_levels = 7.0
underused_weeks = 0
unprofitable_weeks = 0
cash_reserve = 1200

[pops.peasants]
size = 25000
cash = 4000
last_income = 0
utility_index = 1
weekly_needs_satisfaction = 1

[pops.peasants.last_consumption]
grain = 875
clothes = 150
furniture = 37.5
services = 100

[pops.peasants.last_consumption_spending]
grain = 9000
clothes = 3000
furniture = 1500
services = 2500

[opening_construction]
grain_farm = 2

[[construction_queue]]
building_key = "tool_workshop"
progress = 0.5
weeks_required = 4
spent = 1200

[charts]
building_keys = ["grain_farm"]
```

## Saved World Strategy

[`Simulator.save_world()`](../../src/econsimulator/simulator.py) serializes a
running [`WorldState`](../../src/econsimulator/world.py#L112) back into the
same editable text format accepted by
[`Simulator.from_world_file()`](../../src/econsimulator/simulator.py).

The save format includes:

- `week`, `investment_pool`, auto-investment settings, and building caps
- arable land, deposits, current market prices, and current building levels
- building `target_operating_levels`, `operating_levels`, `underused_weeks`,
  `unprofitable_weeks`, and `cash_reserve`
- pop size, cash, `last_income`, `utility_index`, `weekly_needs_satisfaction`,
  `last_consumption`, and `last_consumption_spending`
- any partially completed `[[construction_queue]]` projects
- chart building keys for the sample runner

The command-line APIs are documented in
[Sample Worlds](sample-worlds.md#saved-world-command).
