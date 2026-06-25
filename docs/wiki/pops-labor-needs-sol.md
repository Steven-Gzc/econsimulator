# Pops, Labor, Demand, Utility, and SoL

Population logic lives in [`pops.py`](../../src/econsimulator/pops.py). The
main entities are [`Profession`](../../src/econsimulator/pops.py#L11),
[`PopGroup`](../../src/econsimulator/pops.py#L68), and
[`PopCollection`](../../src/econsimulator/pops.py#L220).

## Professions

Current professions:

- `peasants`
- `farmers`
- `laborers`
- `machinists`
- `capitalists`

They are defined by [`Profession`](../../src/econsimulator/pops.py#L11). There
is no race, culture, migration, literacy, education, or qualification gate.

## Wage Constants

Base weekly wage:

```text
BASE_WEEKLY_WAGE = 1.0
```

Defined as [`BASE_WEEKLY_WAGE`](../../src/econsimulator/pops.py#L34).

Profession wage weights are defined by
[`PROFESSION_WAGE_WEIGHTS`](../../src/econsimulator/pops.py#L25):

| Profession | Weight |
| --- | ---: |
| peasants | 0.5 |
| farmers | 1.0 |
| laborers | 1.0 |
| machinists | 1.6 |
| capitalists | 2.4 |

The building wage formula is documented in
[Buildings and Production](buildings-and-production.md#wage-formula).

## Reference Needs

Reference needs are not fixed demand anymore. They are the denominator for
normalized consumption and Cobb-Douglas utility.

## Equiutility Curve Design Note

In microeconomics, an equiutility curve is usually discussed as an
[indifference curve](https://en.wikipedia.org/wiki/Indifference_curve): a set
of consumption bundles that produce the same utility level. Consumer-choice
models combine those curves with a budget constraint and move toward the most
preferred affordable bundle. Cobb-Douglas utility is a common smooth utility
form for this because it values a basket of goods and has diminishing marginal
utility for each good; see the standard
[Cobb-Douglas utility form](https://en.wikipedia.org/wiki/Cobb%E2%80%93Douglas_production_function#Cobb%E2%80%93Douglas_utilities)
and the [consumer-choice setup](https://en.wikipedia.org/wiki/Consumer_choice).

EconSimulator does not solve the full utility maximization problem each week.
Instead, [`PopGroup.plan_consumption()`](../../src/econsimulator/pops.py#L122)
uses last week's consumption as the current point on the utility surface and
moves partway toward goods with higher marginal utility per dollar. That makes
the behavior local and gradual, which is easier to inspect in weekly history.

Base weekly reference needs per person are defined by
[`BASE_NEEDS_PER_PERSON`](../../src/econsimulator/pops.py#L37):

| Good | Amount per Person |
| --- | ---: |
| grain | 0.035 |
| clothes | 0.006 |
| furniture | 0.0015 |
| services | 0.004 |

Profession need multipliers are defined by
[`PROFESSION_NEED_MULTIPLIERS`](../../src/econsimulator/pops.py#L59):

| Profession | Needs Multiplier |
| --- | ---: |
| peasants | 0.75 |
| farmers | 1.0 |
| laborers | 1.0 |
| machinists | 1.25 |
| capitalists | 3.0 |

[`PopGroup.desired_needs()`](../../src/econsimulator/pops.py#L113) computes
reference quantities:

```text
reference_need[good] =
    BASE_NEEDS_PER_PERSON[good]
    * pop.size
    * PROFESSION_NEED_MULTIPLIERS[pop.profession]
```

## Utility Weights

Cobb-Douglas utility weights are defined by
[`UTILITY_WEIGHTS`](../../src/econsimulator/pops.py#L45):

| Good | Utility Weight |
| --- | ---: |
| grain | 0.45 |
| clothes | 0.25 |
| furniture | 0.15 |
| services | 0.15 |

Other utility constants:

- [`UTILITY_EPSILON = 0.01`](../../src/econsimulator/pops.py#L52)
- [`SOL_BASE = 10.0`](../../src/econsimulator/pops.py#L53)
- [`CONSUMPTION_ADJUSTMENT_RATE = 0.25`](../../src/econsimulator/pops.py#L54)
- [`PROPENSITY_TO_CONSUME = 0.95`](../../src/econsimulator/pops.py#L55)
- [`SUBSISTENCE_BUDGET_PER_PERSON = 0.5`](../../src/econsimulator/pops.py#L56)

## Cobb-Douglas Utility Formula

[`PopGroup.calculate_utility_index()`](../../src/econsimulator/pops.py#L183)
calculates utility over normalized consumption:

```text
if size <= 0:
    utility_index = 1

normalized_consumption[good] =
    max(
        actual_consumption[good] / max(reference_need[good], UTILITY_EPSILON),
        UTILITY_EPSILON
    )

utility_index =
    product(
        normalized_consumption[good] ** UTILITY_WEIGHTS[good]
        for good in UTILITY_WEIGHTS
    )
```

The `UTILITY_EPSILON` floor prevents zero consumption from collapsing utility
to exactly zero and prevents division by zero.

## Standard of Living Formula

[`PopGroup.standard_of_living`](../../src/econsimulator/pops.py#L98) now uses
utility only:

```text
standard_of_living =
    max(1, SOL_BASE * utility_index)
```

Cash stock no longer directly raises SoL. Cash still matters indirectly because
it helps pops pay for fulfilled planned consumption.

## Consumption Budget Formula

[`PopGroup.consumption_budget()`](../../src/econsimulator/pops.py#L141) sets a
budget using previous income plus a subsistence floor:

```text
income_budget = last_income * PROPENSITY_TO_CONSUME
subsistence_budget = size * SUBSISTENCE_BUDGET_PER_PERSON
consumption_budget = max(income_budget, subsistence_budget)
```

This means a pop group can still demand and consume at a minimal level even if
last week's income was zero, modeling simple subsistence production.

## Adaptive Demand Strategy

Each week, [`Simulator._add_pop_needs_orders()`](../../src/econsimulator/simulator.py#L78)
passes current known prices to
[`PopGroup.plan_consumption()`](../../src/econsimulator/pops.py#L122). These are
the prices carried by the market before the current week's resolution.

The pop uses three signals:

1. `last_income`
2. `last_consumption`
3. `last_consumption_spending`

Previous spending shares are computed by
[`PopGroup._previous_spending_shares()`](../../src/econsimulator/pops.py#L197):

```text
if sum(last_consumption_spending) <= 0:
    previous_share[good] = UTILITY_WEIGHTS[good]
else:
    previous_share[good] =
        last_consumption_spending[good] / sum(last_consumption_spending)
```

Marginal utility per dollar is computed by
[`PopGroup._target_spending_shares()`](../../src/econsimulator/pops.py#L206):

```text
normalized =
    max(last_consumption[good] / max(reference_need[good], UTILITY_EPSILON),
        UTILITY_EPSILON)

marginal_utility = UTILITY_WEIGHTS[good] / normalized
bang_per_buck = marginal_utility / max(price[good], UTILITY_EPSILON)
```

Target spending shares:

```text
target_share[good] =
    bang_per_buck[good] / sum(bang_per_buck)
```

Planned shares in [`PopGroup.plan_consumption()`](../../src/econsimulator/pops.py#L122):

```text
planned_share[good] =
    (1 - CONSUMPTION_ADJUSTMENT_RATE) * previous_share[good]
    + CONSUMPTION_ADJUSTMENT_RATE * target_share[good]
```

Planned demand:

```text
planned_consumption[good] =
    consumption_budget
    * planned_share[good]
    / max(price[good], UTILITY_EPSILON)
```

The adjustment rate prevents pops from instantly jumping to a new optimum. They
move marginally toward goods with higher marginal utility per dollar.

## Fulfilled Consumption Strategy

After market resolution, [`Simulator._execute_pop_consumption()`](../../src/econsimulator/simulator.py#L123)
uses market buyer fulfillment:

```text
fulfilled_quantity[good] =
    planned_consumption[good] * market[good].buyer_fulfillment

fulfilled_cost =
    sum(fulfilled_quantity[good] * market[good].price)
```

Spendable funds include a subsistence floor:

```text
spendable = max(pop.cash, pop.consumption_budget())
affordability =
    1 if fulfilled_cost <= 0
    else min(1, spendable / fulfilled_cost)

actual_quantity[good] =
    fulfilled_quantity[good] * affordability

actual_spending[good] =
    actual_quantity[good] * market[good].price
```

[`PopGroup.record_consumption()`](../../src/econsimulator/pops.py#L160) then
records actual consumption and spending, updates utility, and sets
`last_income` for next week:

```text
cash_payment = min(cash, total_spending)
cash -= cash_payment
weekly_expenses += total_spending
last_consumption = actual_quantities
last_consumption_spending = actual_spending
utility_index = calculate_utility_index(last_consumption)
weekly_needs_satisfaction = min(1, utility_index)
last_income = weekly_income
```

If total spending exceeds cash, only available cash is subtracted. The remaining
spending is treated as subsistence consumption rather than debt.

## Labor and Recruitment Strategy

Unemployment:

```text
unemployed = max(0, size - employed)
```

Defined by [`PopGroup.unemployed`](../../src/econsimulator/pops.py#L86).

Recruitment is handled by [`PopCollection.recruit()`](../../src/econsimulator/pops.py#L258):

1. Hire unemployed workers of the requested profession first.
2. If there is still a shortage and the requested profession is not peasants,
   convert unemployed peasants into the requested profession.
3. Increase the target profession's `employed` count.

Formula:

```text
hired_from_target = min(target.unemployed, requested)
remaining = requested - hired_from_target
converted_peasants = min(peasants.unemployed, remaining)
total_hired = hired_from_target + converted_peasants
```

Peasant conversion mutates population:

```text
peasants.size -= converted_peasants
target.size += converted_peasants
```

## Income Formula

[`PopGroup.weekly_income`](../../src/econsimulator/pops.py#L92) is:

```text
weekly_income = weekly_wages + weekly_dividends
```

Wages are added by [`PopGroup.receive_wages()`](../../src/econsimulator/pops.py#L148).
Dividends are added by [`PopGroup.receive_dividends()`](../../src/econsimulator/pops.py#L154).
Both increase `cash`.

## Average SoL Formula

[`average_standard_of_living()`](../../src/econsimulator/history.py#L180)
computes population-weighted average SoL:

```text
average_sol =
    sum(pop.standard_of_living * pop.size for pop in pops)
    / total_population
```

If `total_population <= 0`, it returns `0`.
