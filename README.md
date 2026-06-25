# EconSimulator

EconSimulator is a tiny closed-economy simulation inspired by
[Victoria 3](https://www.paradoxinteractive.com/games/victoria-3/about). It has
one local market, one state, fixed technology, one production method per
building, no companies, no infrastructure, no migration, no race/culture, and
no education requirements.

```text
pops plan demand -> buildings place supply -> local prices move ->
wages/dividends change -> pops consume -> private investment expands capacity
```

The project is intentionally small, but it now captures one useful pattern: in
a fixed-technology economy, reinvestment can expand capacity only until labor,
resources, recipes, and market demand stop offering meaningful growth. Once SoL
and GDP are bounded, long-run output is mostly determined by the current
technology and supply chain.

## 1. Demand Calculation

Demand comes from pop groups. Each group plans consumption for `grain`,
`clothes`, `furniture`, and `services`.

The weekly consumption budget is:

```text
income_budget = last_income * PROPENSITY_TO_CONSUME
subsistence_budget = size * SUBSISTENCE_BUDGET_PER_PERSON
budget = max(income_budget, subsistence_budget)
```

Pops do not use a fixed needs table as direct demand. Instead, they compare
last week's consumption against a reference basket, estimate marginal utility
per dollar at current prices, and move partway toward the better basket:

```text
previous_shares = normalized(last_consumption_spending)
target_share[good] = normalized(marginal_utility[good] / price[good])

planned_share[good] =
    (1 - CONSUMPTION_ADJUSTMENT_RATE) * previous_shares[good]
    + CONSUMPTION_ADJUSTMENT_RATE * target_share[good]

planned_quantity[good] =
    budget * planned_share[good] / price[good]
```

Standard of living is based on fulfilled consumption, not cash stock. The model
uses a Cobb-Douglas-style utility index:

```text
utility_index =
    product(normalized_consumption[good] ** UTILITY_WEIGHTS[good])

standard_of_living = max(1, SOL_BASE * utility_index)
```

The detailed formulas live in
[Pops, Labor, Demand, Utility, and SoL](docs/wiki/pops-labor-needs-sol.md).

## 2. Supply

Supply comes from buildings. Each building has built `level`,
`target_operating_levels`, and actual `operating_levels`.

```text
required_workforce[profession] =
    workforce_per_level[profession] * target_operating_levels

operating_levels =
    min(target_operating_levels, staffed_levels_by_profession)
```

Input demand and output supply are based on `operating_levels`, not full built
capacity:

```text
input_demand[good] += input_per_level[good] * operating_levels
output_supply[good] += output_per_level[good] * operating_levels
```

After the market resolves, input shortages reduce production:

```text
production_levels = operating_levels * input_fulfillment
produced_quantity[good] = output_per_level[good] * production_levels
sold_quantity[good] = produced_quantity[good] * seller_fulfillment
```

Buildings then compare revenue against input costs and wages. Profitable
buildings expand their target by `EXPANSION_LEVEL_STEP = 0.1`; unprofitable or
unsold-output buildings contract by `CONTRACTION_LEVEL_STEP = 0.2`. If a
building operates at least `1.5` levels below its built level for `16` straight
weeks, it abandons one built level.

The current supply chain has one fixed production method per building:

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

## 3. Market and Price

The market is closed and local. There are no imports, exports, trade routes, or
inventories. Each week, buildings, pops, and construction projects place buy or
sell orders. The market resolves fulfillment:

```text
buyer_fulfillment = min(1, supply / demand)
seller_fulfillment = min(1, demand / supply)
traded_quantity = min(supply, demand)
traded_value = traded_quantity * price
```

Prices are runtime state, not recalculated from a fixed fair price. A scripted
world can preset them with `[market_prices]`; omitted goods start from
`BASE_PRICES`.

When demand exceeds supply:

```text
imbalance = (demand - supply) / demand
price *= 1 + PRICE_ADJUSTMENT_RATE * imbalance
```

When supply exceeds demand:

```text
imbalance = (supply - demand) / supply
price *= 1 - PRICE_ADJUSTMENT_RATE * imbalance
```

Prices are clamped between `MIN_PRICE_MULTIPLIER = 0.10` and
`MAX_PRICE_MULTIPLIER = 10.0` times the default price. The current adjustment
rate is `PRICE_ADJUSTMENT_RATE = 0.08`.

The full mechanics wiki starts at [docs/MECHANICS.md](docs/MECHANICS.md).

## 4. Sample4 and What We Found

Sample 4 is a warm-start world advanced from earlier samples. Rerun it with:

```zsh
python examples/run_sample_world.py sample4.txt --weeks 512 --output-dir outputs/sample4_512
```

Fresh run result:

```text
final recorded week: 518
average SoL: 1.026290
weekly GDP: 46,568.250062
construction queue: 1
population: 70,900
```

The rebuilt supply strategy makes the result harsher but more informative.
Several industries become unprofitable, contract their operating targets to
zero, and eventually sit at one built level with no active production. Grain
farms and services carry almost all fulfilled trade by the final week:

```text
grain:    989.737 traded at price 39.595
services: 80.000 traded at price 92.243
```

Meanwhile, `wood`, `tools`, `clothes`, and `furniture` hit high prices but have
zero final supply. This shows a limitation and a finding:

- The finding: reinvestment alone cannot overcome fixed technology and broken
  supply-chain links. Once the active production structure is bounded, SoL and
  GDP are bounded too.
- The limitation: a building that contracts to zero target currently has no
  reactivation heuristic. Future versions probably need expected-profit
  reentry, inventories, credit/bankruptcy, or technology changes.

![Average SoL vs time for sample4_512](outputs/sample4_512/average_sol_vs_time.png)

![Building levels vs time for sample4_512](outputs/sample4_512/building_levels_vs_time.png)

![Goods traded value vs time for sample4_512](outputs/sample4_512/goods_traded_value_vs_time.png)

## 5. Sample Usage

Install dependencies:

```zsh
python -m pip install -r requirements.txt
```

Run the interactive CLI:

```zsh
python econsim.py
```

Useful CLI commands:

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

Run a saved world without the interactive board:

```zsh
python econsim.py --world sample4.txt --weeks 128 --no-interactive
```

Generate sample graphs and CSV history:

```zsh
python examples/run_sample_world.py sample1.txt --weeks 156
```

Save a warm-start world:

```zsh
python examples/run_sample_world.py sample1.txt --weeks 4 --save-world sample2.txt
```

Sample runner outputs include:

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

Run tests:

```zsh
PYTHONPATH=src python -m unittest discover -s tests
```

Useful entry points:

```text
econsim.py                       No-install CLI runner
examples/run_sample_world.py     Sample chart and CSV runner
sample1.txt                      Deterministic base world
sample2.txt                      Warm-start sample after 4 weeks
sample4.txt                      Warm-start sample used above
docs/API.md                      Config and runner API notes
docs/MECHANICS.md                Mechanics wiki index
```
