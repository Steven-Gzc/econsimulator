# EconSimulator

EconSimulator is a tiny simulation of a closed economy with no public sector,
inspired by [Victoria 3](https://www.paradoxinteractive.com/games/victoria-3/about):

```text
pops need goods -> buildings produce goods -> local prices move ->
wages/dividends change -> pops consume -> private construction expands supply
```

It is intentionally small. It has one closed market, one state, fixed technology, one production method per building, no companies, no infrastructure, no migration, no race/culture, and no education requirements.

This mini project (partially) simulates the effect of reinvestment on the development of an economy (See Sample_4 512 weeks run). It also shows that when standard of living and GDP become bounded, the output of a developed economy is eventually determined by the current technology: with fixed production methods and no new technical frontier, reinvestment can expand capacity only until labor, resources, and production recipes stop offering meaningful growth. 


## Equi-Utility Consumption Method

The simulator uses a small equi-utility idea for pop consumption. Instead of
letting cash directly raise standard of living, each pop group evaluates a
consumer basket of `grain`, `clothes`, `furniture`, and `services`. A reference
need is calculated for each good from pop size and profession. Actual
consumption is then normalized against that reference need, and utility is
computed with a Cobb-Douglas-style product:

```text
utility_index =
    product(normalized_consumption[good] ** utility_weight[good])
```

Standard of living is a scaled version of this utility:

```text
standard_of_living = max(1, SOL_BASE * utility_index)
```

For demand planning, pops look at last week's income, last week's consumption,
last week's spending shares, and current market prices. They estimate marginal
utility per dollar for each consumer good, then move partway from the old
spending pattern toward the goods with better marginal utility per dollar. This
is not a full household optimization solver, but it makes consumption adjust
gradually along the utility surface instead of following a fixed needs table.

See the detailed formulas in
[Pops, Labor, Demand, Utility, and SoL](docs/wiki/pops-labor-needs-sol.md).

## Market and Production Strategy

Prices are runtime state. Scripted worlds can preset them through
`[market_prices]`, and each week the local market moves prices gradually upward
when demand exceeds supply and downward when supply exceeds demand. Buildings
now separate built `level` from `target_operating_levels` and actual
`operating_levels`: profitable buildings expand toward built capacity, while
unprofitable or unsold-output buildings shrink operating targets and can
eventually abandon persistently underused built levels.

## Goods Supply Chain

The current economy has one fixed production method per building:

```mermaid
flowchart LR
    grain_farm["grain_farm"] --> grain["grain"]
    fruit_plantation["fruit_plantation"] --> fruit["fruit"]
    cotton_plantation["cotton_plantation"] --> cotton["cotton"]
    logging_camp["logging_camp"] --> wood["wood"]
    iron_mine["iron_mine"] --> iron["iron"]
    coal_mine["coal_mine"] --> coal["coal"]
    wood --> tool_workshop["tool_workshop"]
    iron --> tool_workshop
    coal --> tool_workshop
    tool_workshop --> tools["tools"]
    cotton --> textile_mill["textile_mill"]
    coal --> textile_mill
    tools --> textile_mill
    textile_mill --> clothes["clothes"]
    wood --> furniture_workshop["furniture_workshop"]
    tools --> furniture_workshop
    furniture_workshop --> furniture["furniture"]
    service_center["service_center"] --> services["services"]
    wood --> construction["construction"]
    tools --> construction
    grain --> pops["pops"]
    clothes --> pops
    furniture --> pops
    services --> pops
```

Per-level recipes:

| Building | Inputs | Outputs |
| --- | --- | --- |
| `grain_farm` | none | `90 grain` |
| `fruit_plantation` | none | `65 fruit` |
| `cotton_plantation` | none | `70 cotton` |
| `logging_camp` | none | `75 wood` |
| `iron_mine` | `5 tools` | `65 iron` |
| `coal_mine` | `4 tools` | `60 coal` |
| `tool_workshop` | `20 wood`, `15 iron`, `6 coal` | `38 tools` |
| `textile_mill` | `45 cotton`, `5 tools`, `5 coal` | `75 clothes` |
| `furniture_workshop` | `35 wood`, `5 tools` | `45 furniture` |
| `service_center` | none | `80 services` |

Construction consumes `wood` and `tools`. Pop utility currently consumes
`grain`, `clothes`, `furniture`, and `services`.

## Sample4 512-Week Run

This run starts from `sample4.txt`, advances 512 weeks, and writes outputs to
`outputs/sample4_512`:

```zsh
python examples/run_sample_world.py sample4.txt --weeks 512 --output-dir outputs/sample4_512
```

At the final recorded week, `518`, average SoL is `1.03`, weekly GDP is
`46,568`, and the construction queue has `1` project. Under the adaptive
production strategy, several unprofitable industries have reduced their
operating targets while grain farms and services carry most fulfilled output.

![Average SoL vs time for sample4_512](outputs/sample4_512/average_sol_vs_time.png)

![Building levels vs time for sample4_512](outputs/sample4_512/building_levels_vs_time.png)

![Goods traded value vs time for sample4_512](outputs/sample4_512/goods_traded_value_vs_time.png)

## Project Layout

```text
src/econsimulator/
  goods.py       Goods and base prices
  market.py      Closed local market and runtime price movement
  pops.py        Professions, labor mobility, needs, wages, dividends
  buildings.py   Building types, production methods, operating strategy
  world.py       World generator, laws, resources, construction queue
  simulator.py   Weekly runtime plus TXT world load/save
  reports.py     CLI report formatting
  cli.py         Interactive control board
  history.py     Time series collection
  history_export.py
                 Detailed CSV history exports
  matplotlib_charts.py
                 Matplotlib graph writer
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


## Setup

```zsh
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

Run from a saved world file:

```zsh
python econsim.py --world sample4.txt --weeks 128 --no-interactive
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
load <path>             Load a TXT world file into the runtime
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
goods_traded_quantity_vs_time.svg
goods_traded_quantity_vs_time.png
goods_traded_value_vs_time.svg
goods_traded_value_vs_time.png
history_summary.csv
history_goods.csv
history_buildings.csv
history_pops.csv
```
