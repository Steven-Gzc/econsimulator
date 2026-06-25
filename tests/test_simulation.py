"""Smoke tests for the core simulator."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from econsimulator.buildings import BUILDING_TYPES, Building
from econsimulator.goods import Good
from econsimulator.history import SimulationHistory
from econsimulator.history_export import write_history_exports
from econsimulator.market import GoodMarketState, LocalMarket
from econsimulator.pops import PopCollection, PopGroup, Profession
from econsimulator.simulator import Simulator
from econsimulator.world import WorldGenerator


class SimulationTests(TestCase):
    def test_world_initializes_with_closed_market_and_buildings(self) -> None:
        world = WorldGenerator.default(seed=1)

        self.assertGreater(world.pops.total_population, 0)
        self.assertIn(Good.GRAIN, world.market.goods)
        self.assertGreater(len(world.state.buildings), 0)
        self.assertEqual(world.laws.economy, "Laissez-faire")

    def test_simulation_runs_and_sets_prices(self) -> None:
        simulator = Simulator(WorldGenerator.default(seed=2))
        simulator.step(4)

        self.assertEqual(simulator.world.week, 4)
        self.assertGreater(simulator.last_stats.gdp, 0)
        for good_state in simulator.world.market.goods.values():
            self.assertGreater(good_state.price, 0)

    def test_market_prices_move_with_runtime_imbalance(self) -> None:
        good_market = GoodMarketState(good=Good.GRAIN, base_price=20.0)
        starting_price = good_market.price

        good_market.add_supply(10.0)
        good_market.add_demand(20.0)
        good_market.resolve()

        shortage_price = good_market.price
        self.assertGreater(shortage_price, starting_price)

        good_market.reset_orders()
        good_market.add_supply(30.0)
        good_market.add_demand(10.0)
        good_market.resolve()

        self.assertLess(good_market.price, shortage_price)

    def test_building_shrinks_target_when_output_is_unsold(self) -> None:
        building = Building(
            building_type=BUILDING_TYPES["service_center"],
            level=2,
            target_operating_levels=2.0,
        )
        market = LocalMarket()
        pops = PopCollection(
            groups={
                Profession.LABORERS: PopGroup(Profession.LABORERS, size=2_000.0, cash=0.0),
                Profession.MACHINISTS: PopGroup(Profession.MACHINISTS, size=200.0, cash=0.0),
                Profession.CAPITALISTS: PopGroup(Profession.CAPITALISTS, size=50.0, cash=0.0),
            }
        )

        building.staff(pops)
        building.add_orders(market)
        market.resolve()
        building.execute_week(market, pops)

        self.assertLess(building.target_operating_levels or 0.0, 2.0)
        self.assertEqual(building.last_sell_through, 0.0)

    def test_underused_building_closes_one_level_after_grace_period(self) -> None:
        building = Building(
            building_type=BUILDING_TYPES["grain_farm"],
            level=8,
            target_operating_levels=5.0,
        )
        pops = PopCollection(
            groups={
                Profession.FARMERS: PopGroup(Profession.FARMERS, size=10_000.0, cash=0.0),
                Profession.LABORERS: PopGroup(Profession.LABORERS, size=2_000.0, cash=0.0),
                Profession.CAPITALISTS: PopGroup(Profession.CAPITALISTS, size=50.0, cash=0.0),
            }
        )

        for _ in range(16):
            market = LocalMarket()
            pops.reset_week()
            building.reset_week()
            building.staff(pops)
            building.add_orders(market)
            market.resolve()
            building.execute_week(market, pops)

        self.assertEqual(building.level, 7)

    def test_construction_project_can_complete(self) -> None:
        world = WorldGenerator.default(seed=3)
        world.auto_private_investment = False
        simulator = Simulator(world)
        before = world.state.building_levels("grain_farm")

        world.queue_construction("grain_farm")
        simulator.step(20)

        self.assertGreaterEqual(world.state.building_levels("grain_farm"), before + 1)

    def test_every_building_type_has_a_recipe(self) -> None:
        for building_type in BUILDING_TYPES.values():
            self.assertTrue(building_type.method.outputs)
            self.assertTrue(building_type.method.workforce)

    def test_sample1_world_file_can_run(self) -> None:
        sample_path = Path(__file__).resolve().parents[1] / "sample1.txt"
        simulator = Simulator.from_world_file(sample_path)

        simulator.step(256)

        self.assertEqual(simulator.world.state.name, "Edible Valley")
        self.assertGreaterEqual(len(simulator.world.construction_queue), 0)
        self.assertEqual(simulator.source_path, sample_path.resolve())
        self.assertIn("grain_farm", simulator.chart_building_keys)
        self.assertLessEqual(simulator.world.state.building_levels("service_center"), 20)
        self.assertGreater(simulator.world.week, 0)
        self.assertGreater(simulator.last_stats.gdp, 0)

    def test_detailed_history_exports_separate_csv_files(self) -> None:
        simulator = Simulator(WorldGenerator.default(seed=4))
        history = SimulationHistory()
        history.record(simulator)
        simulator.step(2)
        history.record(simulator)

        with TemporaryDirectory() as directory:
            paths = write_history_exports(history, Path(directory))
            names = {path.name for path in paths}

            self.assertEqual(
                names,
                {
                    "history_summary.csv",
                    "history_goods.csv",
                    "history_buildings.csv",
                    "history_pops.csv",
                },
            )
            self.assertIn("price", (Path(directory) / "history_goods.csv").read_text())
            self.assertIn("traded_quantity", (Path(directory) / "history_goods.csv").read_text())
            self.assertIn("traded_value", (Path(directory) / "history_goods.csv").read_text())
            self.assertIn("staffing_ratio", (Path(directory) / "history_buildings.csv").read_text())
            self.assertIn("operating_levels", (Path(directory) / "history_buildings.csv").read_text())
            self.assertIn("sell_through", (Path(directory) / "history_buildings.csv").read_text())
            self.assertIn("standard_of_living", (Path(directory) / "history_pops.csv").read_text())
            self.assertIn("utility_index", (Path(directory) / "history_pops.csv").read_text())

    def test_utility_sol_does_not_use_cash_stock_directly(self) -> None:
        pop = PopGroup(Profession.CAPITALISTS, size=100.0, cash=1_000_000.0)

        self.assertEqual(pop.standard_of_living, 10.0)

    def test_saved_world_round_trips_pop_memory(self) -> None:
        simulator = Simulator(WorldGenerator.default(seed=5))
        simulator.step(3)
        building = simulator.world.state.find_building("grain_farm")
        self.assertIsNotNone(building)
        assert building is not None
        building.target_operating_levels = 2.5
        building.underused_weeks = 4
        building.unprofitable_weeks = 3
        building.cash_reserve = -25.0

        with TemporaryDirectory() as directory:
            path = Path(directory) / "saved.txt"
            simulator.save_world(path, chart_building_keys=["grain_farm"])
            loaded_simulator = Simulator.from_world_file(path)

            saved_pop = simulator.world.pops.get(Profession.LABORERS)
            loaded_pop = loaded_simulator.world.pops.get(Profession.LABORERS)
            self.assertEqual(loaded_simulator.world.week, simulator.world.week)
            self.assertEqual(loaded_simulator.chart_building_keys, ["grain_farm"])
            self.assertAlmostEqual(loaded_pop.utility_index, saved_pop.utility_index, places=6)
            self.assertAlmostEqual(loaded_pop.last_income, saved_pop.last_income, places=6)
            self.assertIn(Good.GRAIN, loaded_pop.last_consumption)
            loaded_building = loaded_simulator.world.state.find_building("grain_farm")
            self.assertIsNotNone(loaded_building)
            assert loaded_building is not None
            self.assertAlmostEqual(loaded_building.target_operating_levels or 0.0, 2.5, places=6)
            self.assertEqual(loaded_building.underused_weeks, 4)
            self.assertEqual(loaded_building.unprofitable_weeks, 3)
            self.assertAlmostEqual(loaded_building.cash_reserve, -25.0, places=6)

    def test_simulator_can_load_world_into_existing_runtime(self) -> None:
        sample_path = Path(__file__).resolve().parents[1] / "sample1.txt"
        simulator = Simulator(WorldGenerator.default(seed=6))

        simulator.load_world(sample_path)

        self.assertEqual(simulator.world.state.name, "Edible Valley")
        self.assertEqual(simulator.source_path, sample_path.resolve())
        self.assertEqual(simulator.last_stats.gdp, 0.0)
