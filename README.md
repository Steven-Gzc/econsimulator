# EconSimulator

EconSimulator is a tiny Python prototype of the core loop behind a one-state
political economy game:

```text
pops need goods -> buildings produce goods -> local prices move ->
wages/dividends change -> pops consume -> private construction expands supply
```

It is intentionally small. It has one closed market, one state, fixed
technology, one production method per building, no companies, no infrastructure,
no migration, no race/culture, and no education requirements.

## Setup

```zsh
cd /Users/steven/Documents/Develop/econsimulator
source .venv/bin/activate
python -m pip install -r requirements.txt
```

The graphing sample uses matplotlib.

## Run

Interactive control board:

```zsh
python econsim.py
```

Run a quick non-interactive simulation:

```zsh
python econsim.py --weeks 12 --no-interactive
```

You can also run the package module directly:

```zsh
PYTHONPATH=src python -m econsimulator
```

If you later install packaging tools such as `setuptools`, `pyproject.toml`
also defines a console script named `econsim`.

## CLI Commands

```text
status                  Show top-level economy summary
market                  Show local goods market
buildings               Show building accounting
pops                    Show pop groups and needs
construction            Show construction queue
resources               Show arable land and deposits
catalog                 Show buildable building types
build <key> [levels]    Queue private construction
step [weeks]            Advance the simulation
auto on|off             Toggle laissez-faire auto investment
save <path>             Save the current economy as a TXT world file
help                    Show help
quit                    Exit
```

Try:

```text
catalog
market
build textile_mill 1
step 8
buildings
pops
```

## Tests

```zsh
PYTHONPATH=src python -m unittest discover -s tests
```

## Sample Graph Run

Generate a deterministic agriculture-heavy sample run from `sample1.txt`:

```zsh
python examples/run_sample_world.py sample1.txt --weeks 156
```

Save a warm-start world after 4 weeks:

```zsh
python examples/run_sample_world.py sample1.txt --weeks 4 --save-world sample2.txt
```

Outputs are written to `outputs/sample1/` by default:

```text
average_sol_vs_time.svg
average_sol_vs_time.png
gdp_vs_time.svg
gdp_vs_time.png
building_levels_vs_time.svg
building_levels_vs_time.png
history_summary.csv
history_goods.csv
history_buildings.csv
history_pops.csv
```

## Project Layout

```text
src/econsimulator/
  goods.py       Goods and base prices
  market.py      Closed local market and price resolution
  pops.py        Professions, labor mobility, needs, wages, dividends
  buildings.py   Building types, fixed production methods, accounting
  world.py       World generator, laws, resources, construction queue
  simulator.py   Weekly runtime
  reports.py     CLI report formatting
  cli.py         Interactive control board
  history.py     Time series collection
  history_export.py
                 Detailed CSV history exports
  matplotlib_charts.py
                 Matplotlib graph writer
  world_config.py
                 Text world config loader
  world_save.py  Text world save writer
  charts.py      Legacy no-dependency SVG graph writer
econsim.py       No-install runner
sample1.txt      Deterministic sample world setup
sample2.txt      Warm-start sample saved from sample1 at week 4
sample3.txt      Sample2 copy with doubled pop groups
sample4.txt      Sample3 advanced by 2 weeks
examples/
  run_sample_world.py
docs/
  API.md         Public runner/config/history APIs
  MECHANICS.md   Mechanics wiki index
  wiki/          Detailed mechanics pages
tests/
  test_simulation.py
```
