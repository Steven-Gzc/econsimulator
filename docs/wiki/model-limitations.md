# Model Limitations

This page documents known simplifications and artifacts in the current model.

## No Inventories

Markets clear weekly through `supply`, `demand`, price, and fulfillment in
[`GoodMarketState`](../../src/econsimulator/market.py#L21). Unfulfilled demand
or unsold supply does not carry into a future week.

## No Trade

[`LocalMarket`](../../src/econsimulator/market.py#L88) is closed. There are no
imports, exports, trade routes, tariffs, or external prices.

## Limited Substitution

Consumer demand now adjusts through
[`PopGroup.plan_consumption()`](../../src/econsimulator/pops.py#L122), which
uses previous consumption, previous spending, current prices, and
[`UTILITY_WEIGHTS`](../../src/econsimulator/pops.py#L45). This creates a small
marginal move toward higher utility per dollar, but it is still much simpler
than a full household optimization model. Goods resolve independently in
[`LocalMarket.resolve()`](../../src/econsimulator/market.py#L116), and the
current utility basket only includes grain, clothes, furniture, and services.

## Fixed Wages

Wages use [`BASE_WEEKLY_WAGE`](../../src/econsimulator/pops.py#L34),
[`PROFESSION_WAGE_WEIGHTS`](../../src/econsimulator/pops.py#L25), and
`ProductionMethod.wage_multiplier` in
[`Building._pay_wages()`](../../src/econsimulator/buildings.py#L158).

There is no wage bargaining, wage competition, or starvation wage floor.

## Standard of Living Is Consumption Utility Only

[`PopGroup.standard_of_living`](../../src/econsimulator/pops.py#L94) no longer
uses cash stock directly:

```text
standard_of_living = max(1, SOL_BASE * utility_index)
```

The underlying [`utility_index`](../../src/econsimulator/pops.py#L77) comes
from [`PopGroup.calculate_utility_index()`](../../src/econsimulator/pops.py#L183)
and its Cobb-Douglas consumer basket. This prevents pure cash accumulation from
raising SoL when physical consumption is capped, but it also means omitted goods
and services have no direct welfare effect.

## Subsistence Consumption Is Virtual

[`PopGroup.consumption_budget()`](../../src/econsimulator/pops.py#L141)
includes
[`SUBSISTENCE_BUDGET_PER_PERSON`](../../src/econsimulator/pops.py#L56), so pops
can consume a small amount even when last week's income is zero. If spending
exceeds cash in
[`PopGroup.record_consumption()`](../../src/econsimulator/pops.py#L160), the
unpaid portion is treated as subsistence consumption rather than debt. This is
useful for warm-up behavior, but it is not a full subsistence-farm production
system.

## No Bankruptcy

Buildings can accumulate negative
[`cash_reserve`](../../src/econsimulator/buildings.py). The production strategy
can shrink [`target_operating_levels`](../../src/econsimulator/buildings.py)
and abandon one built level after prolonged underuse, but there is still no
creditor system, ownership transfer, debt service, liquidation, or bankruptcy
court rule.

## Simplified Ownership

All buildings default to capitalist ownership through
[`Building.owner_profession`](../../src/econsimulator/buildings.py#L47).
Positive profit sends dividends to that profession in
[`Building.execute_week()`](../../src/econsimulator/buildings.py#L144).

There is no ownership share system, manor house, financial district, state
ownership, worker ownership, or foreign ownership.

## Simplified Labor Mobility

[`PopCollection.recruit()`](../../src/econsimulator/pops.py#L166) can convert
peasants directly into needed professions. There is no education, qualification,
migration, hiring friction, or cultural discrimination.

## Auto-Investment Is Heuristic

[`Simulator._investment_score()`](../../src/econsimulator/simulator.py#L154)
uses:

```text
output_score - input_score * 0.65
```

This is not expected profit. It ignores labor costs, expected staffing beyond
the threshold filter, construction opportunity cost, and future price changes.

## Unlimited Non-Resource Building Capacity Unless Configured

[`State.available_levels()`](../../src/econsimulator/world.py#L79) returns
`999_999` for buildings without `arable_land` or `deposit`. Configured
`building_caps` in [`AutoInvestmentPolicy`](../../src/econsimulator/world.py#L24)
can restrict this for sample worlds.

## No Government System

[`LawSet`](../../src/econsimulator/world.py#L14) has descriptive fixed values,
but there are no taxes, institutions, legitimacy, bureaucracy, authority, or
government construction budgets.

## No Technology or Production Method Choice

Each [`BuildingType`](../../src/econsimulator/buildings.py#L29) has exactly one
[`ProductionMethod`](../../src/econsimulator/buildings.py#L12). There is no
technology tree or method switching.
