# EconSimulator Mechanics Wiki

This page is the index for the simulator's mechanics documentation. Each page
explains the strategy and formulas for one part of the model, with citations to
the code symbols that implement them.

## Pages

- [Runtime Loop](wiki/runtime-loop.md)
- [Goods and Market](wiki/goods-and-market.md)
- [Pops, Labor, Needs, and SoL](wiki/pops-labor-needs-sol.md)
- [Buildings and Production](wiki/buildings-and-production.md)
- [Construction and Auto-Investment](wiki/construction-and-investment.md)
- [World and Sample Config](wiki/world-and-config.md)
- [History Outputs](wiki/history-outputs.md)
- [Sample Worlds](wiki/sample-worlds.md)
- [Model Limitations](wiki/model-limitations.md)

## Reading Order

Start with [Runtime Loop](wiki/runtime-loop.md), then read [Goods and
Market](wiki/goods-and-market.md), [Pops, Labor, Needs, and
SoL](wiki/pops-labor-needs-sol.md), and [Buildings and
Production](wiki/buildings-and-production.md). Those four pages describe the
core weekly economy. The construction, config, and history pages describe the
supporting systems around that loop.

## Current Scope

The model includes one closed local market, one state, fixed laws, fixed
technology, one production method per building, simple professions, private
ownership through capitalist dividends, and a laissez-faire investment pool.

The model excludes infrastructure, companies, trade, government budgets, taxes,
interest groups, law changes, technology changes, race, culture, migration, and
education/qualification gates.
