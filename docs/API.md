# EconSimulator API

This document tracks the project-facing APIs that are useful outside the core
runtime.

## Simulator World Files

Load a TOML-formatted `.txt` sample world through the simulator runtime:

```python
from pathlib import Path

from econsimulator.simulator import Simulator

simulator = Simulator.from_world_file(Path("sample1.txt"))
world = simulator.world
chart_building_keys = simulator.chart_building_keys
```

Supported sample config sections:

```toml
name = "Edible Valley"
description = "A deterministic agriculture-heavy one-state sample world."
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

[buildings]
grain_farm = 8

[pops.peasants]
size = 25000
cash = 4000
last_income = 0
utility_index = 1
weekly_needs_satisfaction = 1

[pops.peasants.last_consumption]
grain = 0
clothes = 0
furniture = 0
services = 0

[pops.peasants.last_consumption_spending]
grain = 0
clothes = 0
furniture = 0
services = 0

[opening_construction]
grain_farm = 2

[[construction_queue]]
building_key = "tool_workshop"
progress = 0.5
weeks_required = 4
spent = 1200

[charts]
building_keys = ["grain_farm", "service_center"]
```

Saved-world inputs may also include `week` and `[market_prices]`. Pop memory
fields are optional; if absent, the loader starts demand planning from an empty
consumption history.

## World Save

Save a running economy to the editable sample-world format:

```python
from pathlib import Path

from econsimulator.simulator import Simulator

simulator = Simulator.from_world_file(Path("sample1.txt"))
simulator.step(4)
simulator.save_world(
    Path("sample2.txt"),
    description="Saved after week 4.",
    chart_building_keys=["grain_farm", "service_center"],
)
```

The save file preserves the week, investment pool, current market prices,
building levels, pop consumption memory, and partial construction queue.

## History Recording

Record simulation state over time:

```python
from econsimulator.history import SimulationHistory
from econsimulator.simulator import Simulator

simulator = Simulator(world)
history = SimulationHistory()
history.record(simulator)
simulator.step(52)
history.record(simulator)
```

Each `HistoryPoint` contains:

- `week`
- `average_sol`
- `gdp`, `wages`, `dividends`, `profits`
- `construction_spending`, `completed_projects`
- `investment_pool`, `construction_queue`, `total_population`
- `goods`
- `buildings`
- `pops`

## CSV Export

Write detailed separate CSV files:

```python
from pathlib import Path

from econsimulator.history_export import write_history_exports

paths = write_history_exports(history, Path("outputs/sample1"))
```

Generated files:

- `history_summary.csv`
- `history_goods.csv`
- `history_buildings.csv`
- `history_pops.csv`

## Sample Runner

Run from the command line:

```zsh
python examples/run_sample_world.py sample1.txt --weeks 156
```

Optional output override:

```zsh
python examples/run_sample_world.py sample1.txt --weeks 156 --output-dir outputs/my_run
```

Optional saved-world output:

```zsh
python examples/run_sample_world.py sample1.txt --weeks 4 --save-world sample2.txt
```

## Interactive CLI

Run the board:

```zsh
python econsim.py
```

Useful save commands:

```text
step 12
save sample2.txt
```

Useful load commands:

```text
load sample2.txt
step 12
```

Non-interactive save:

```zsh
python econsim.py --world sample1.txt --weeks 4 --save-world sample2.txt --no-interactive
```
