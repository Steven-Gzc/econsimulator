# Runtime Loop

The runtime advances the economy one week at a time through
[`Simulator.step()`](../../src/econsimulator/simulator.py#L32). A call to
`step(weeks=N)` repeats the private weekly method
[`Simulator._run_week()`](../../src/econsimulator/simulator.py#L42) exactly `N`
times and returns the final [`WeeklyStats`](../../src/econsimulator/simulator.py#L13)
object.

## Weekly Strategy

The weekly strategy is a fixed clearing-cycle:

1. Reset market orders with [`LocalMarket.reset_orders()`](../../src/econsimulator/market.py#L100).
2. Reset pop accounting with [`PopCollection.reset_week()`](../../src/econsimulator/pops.py#L246).
3. Reset and staff every building with [`Building.reset_week()`](../../src/econsimulator/buildings.py#L94) and [`Building.staff()`](../../src/econsimulator/buildings.py#L105).
4. Add building input and output orders with [`Building.add_orders()`](../../src/econsimulator/buildings.py#L114).
5. Add pop consumer demand from [`PopGroup.plan_consumption()`](../../src/econsimulator/pops.py#L122).
6. Add construction demand from [`ConstructionProject.weekly_goods()`](../../src/econsimulator/world.py#L47).
7. Resolve all goods markets with [`LocalMarket.resolve()`](../../src/econsimulator/market.py#L116).
8. Execute building production with [`Building.execute_week()`](../../src/econsimulator/buildings.py#L124).
9. Execute construction with [`Simulator._execute_construction()`](../../src/econsimulator/simulator.py#L88).
10. Execute pop consumption with [`Simulator._execute_pop_consumption()`](../../src/econsimulator/simulator.py#L123).
11. Queue private auto-investment with [`Simulator._maybe_queue_private_investment()`](../../src/econsimulator/simulator.py#L134).
12. Increment [`WorldState.week`](../../src/econsimulator/world.py#L116).

This order matters. Prices are resolved after all buy/sell orders are added,
but before production, construction, and consumption spend money. That makes the
market a weekly clearing model, not a continuous-time inventory model.

## Consumer Demand Strategy

[`Simulator._add_pop_needs_orders()`](../../src/econsimulator/simulator.py#L72)
reads the market's current prices and asks each pop group for planned
consumption:

```text
prices[good] = market[good].price
demand[good] = pop_group.plan_consumption(prices)[good]
market.add_demand(good, demand[good])
```

[`PopGroup.plan_consumption()`](../../src/econsimulator/pops.py#L122) uses the
previous week's income and consumption memory. It does not directly use the
reference-needs table as fixed demand. The detailed formulas are documented in
[Pops, Labor, Demand, Utility, and SoL](pops-labor-needs-sol.md#adaptive-demand-strategy).

## Consumption Settlement Strategy

[`Simulator._execute_pop_consumption()`](../../src/econsimulator/simulator.py#L123)
applies the resolved buyer fulfillment and affordability after markets clear:

```text
fulfilled_quantity[good] =
    planned_consumption[good] * market[good].buyer_fulfillment

spendable = max(pop.cash, pop.consumption_budget())
affordability =
    1 if fulfilled_cost <= 0
    else min(1, spendable / fulfilled_cost)

actual_quantity[good] =
    fulfilled_quantity[good] * affordability
```

[`PopGroup.record_consumption()`](../../src/econsimulator/pops.py#L160) stores
the fulfilled consumption, updates Cobb-Douglas utility, and carries
`weekly_income` into `last_income` for the next week's demand planning.

## Aggregate Weekly Stats

[`WeeklyStats`](../../src/econsimulator/simulator.py#L13) stores:

- `gdp`: sum of all buildings' `last_revenue`
- `wages`: sum of all buildings' `last_wage_bill`
- `dividends`: sum of all buildings' `last_dividends`
- `profits`: sum of all buildings' `last_profit`
- `construction_spending`: total investment-pool money spent on projects
- `completed_projects`: count of projects completed this week

The formulas are applied in [`Simulator._run_week()`](../../src/econsimulator/simulator.py#L57):

```text
gdp += building.last_revenue
wages += building.last_wage_bill
dividends += building.last_dividends
profits += building.last_profit
```

If `building.last_profit > 0`, private investment receives:

```text
investment_pool += building.last_profit * 0.20
```

That hard-coded `0.20` is the private reinvestment share in
[`Simulator._run_week()`](../../src/econsimulator/simulator.py#L63).

## Strategy Notes

- The model has no inventories. Unmet demand is represented by buyer
  fulfillment, not stock depletion.
- Buildings are staffed before prices are resolved.
- Wages are fixed by profession and production method. They do not currently
  respond to labor scarcity.
- Auto-investment only considers a new project when the construction queue is
  empty.
