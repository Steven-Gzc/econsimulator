# Sample Worlds

The sample-world command is
[`examples/run_sample_world.py`](../../examples/run_sample_world.py).
The default sample file is [`sample1.txt`](../../sample1.txt).
The warm-start sample file is [`sample2.txt`](../../sample2.txt).

## Command

```zsh
python examples/run_sample_world.py sample1.txt --weeks 156
```

Optional output directory:

```zsh
python examples/run_sample_world.py sample1.txt --weeks 156 --output-dir outputs/my_run
```

## Saved World Command

Save the final economy state after a run:

```zsh
python examples/run_sample_world.py sample1.txt --weeks 4 --save-world sample2.txt
```

The saved file can be used as a later input:

```zsh
python examples/run_sample_world.py sample2.txt --weeks 156
```

The interactive CLI also supports saving the current economy:

```text
save outputs/manual_state.txt
```

## Runner Strategy

[`main()`](../../examples/run_sample_world.py#L25):

1. Parse `world_file`, `--weeks`, `--output-dir`, and optional `--save-world`.
2. Load the sample world with [`Simulator.from_world_file()`](../../src/econsimulator/simulator.py).
3. Reuse the loaded [`Simulator`](../../src/econsimulator/simulator.py).
4. Run and record history with [`run_history()`](../../examples/run_sample_world.py#L43).
5. Write CSV files and charts with [`write_outputs()`](../../examples/run_sample_world.py#L57).
6. Save a world file with [`Simulator.save_world()`](../../src/econsimulator/simulator.py) when requested.
7. Print generated artifact paths with [`print_run_summary()`](../../examples/run_sample_world.py#L70).

## Run History Formula

[`run_history()`](../../examples/run_sample_world.py#L43):

```text
if weeks < 0:
    raise ValueError

history.record(simulator)  # week 0

for each week:
    simulator.step()
    history.record(simulator)
```

The number of recorded points is:

```text
weeks + 1
```

## Output Strategy

[`write_outputs()`](../../examples/run_sample_world.py#L57):

```text
mkdir output_dir
csv_paths = write_history_exports(history, output_dir)
write_sample_charts(history, output_dir, building_keys)
return csv_paths
```

Charts are written by
[`write_sample_charts()`](../../src/econsimulator/matplotlib_charts.py#L16).

CSV files are written by
[`write_history_exports()`](../../src/econsimulator/history_export.py#L11).

## Sample1 Setup

[`sample1.txt`](../../sample1.txt) defines `Edible Valley`.

Top-level:

```toml
name = "Edible Valley"
description = "A deterministic agriculture-heavy one-state sample world."
investment_pool = 12000
```

Auto-investment:

```toml
[auto_investment]
enabled = true
min_expected_staffing = 0.5

[building_caps]
service_center = 20
```

Land:

```toml
[arable_land]
grain = 42
fruit = 18
cotton = 16
```

Deposits:

```toml
[deposits]
wood = 18
iron = 12
coal = 12
```

Starter buildings:

```toml
[buildings]
grain_farm = 8
fruit_plantation = 3
cotton_plantation = 2
logging_camp = 4
iron_mine = 2
coal_mine = 2
tool_workshop = 1
textile_mill = 1
furniture_workshop = 1
service_center = 1
```

Starter pops:

```text
peasants: 25,000 cash 4,000
farmers: 5,500 cash 3,500
laborers: 4,000 cash 2,500
machinists: 700 cash 1,700
capitalists: 250 cash 12,000
```

Opening construction:

```toml
[opening_construction]
grain_farm = 2
fruit_plantation = 1
logging_camp = 1
tool_workshop = 1
```

Chart building keys are listed in `[charts].building_keys`.

## Sample1 Behavior Notes

In a long run, `service_center` no longer expands forever. Auto-investment is
still capped by `min_expected_staffing = 0.5` and `service_center = 20`, while
the building runtime can also reduce `target_operating_levels` when services
are unsold or unprofitable. If a built level remains underused long enough, the
closure strategy can abandon one level.

## Sample2 Setup

[`sample2.txt`](../../sample2.txt) is a warm-start copy of
[`sample1.txt`](../../sample1.txt) after 4 simulated weeks:

```zsh
python examples/run_sample_world.py sample1.txt --weeks 4 --save-world sample2.txt
```

It keeps the same one-state economy shape but starts with non-empty pop
consumption memory, current market prices, accumulated cash changes, and any
partially completed construction queue. Saved worlds also preserve building
operating targets, underuse counters, unprofitable counters, and cash reserves.
This makes `sample2.txt` useful for testing adaptive consumption and production
behavior without beginning from an empty memory state.

## Sample3 Setup

`sample3.txt` copies [`sample2.txt`](../../sample2.txt)
and doubles each pop group's aggregate size, cash, last income, consumption
memory, and spending memory. Buildings, land, deposits, prices, and the
construction queue are unchanged from `sample2`, so it starts with the same
industrial base under twice the population pressure.

## Sample4 Setup

[`sample4.txt`](../../sample4.txt) is `sample3.txt`
advanced by 2 simulated weeks and saved with:

```zsh
python examples/run_sample_world.py sample3.txt --weeks 2 --save-world sample4.txt
```
