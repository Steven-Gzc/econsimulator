"""Basic CLI control board for the simulator."""

from __future__ import annotations

import argparse
from pathlib import Path
import shlex
import sys

from econsimulator import reports
from econsimulator.buildings import BUILDING_TYPES
from econsimulator.simulator import Simulator
from econsimulator.world import WorldGenerator


HELP = """
Commands:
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
  save <path>             Save current economy as a TXT world file
  help                    Show this help
  quit                    Exit
""".strip()


def main(argv: list[str] | None = None) -> int:
    """Run the command-line interface."""

    parser = argparse.ArgumentParser(description="Run a tiny closed-market economy simulator.")
    parser.add_argument("--seed", type=int, default=7, help="world generation seed")
    parser.add_argument("--world", type=Path, help="load a TXT world file instead of generating a default world")
    parser.add_argument("--weeks", type=int, default=0, help="run this many weeks and print reports")
    parser.add_argument("--no-interactive", action="store_true", help="print summary and exit")
    parser.add_argument("--save-world", type=Path, help="save the final economy to a TXT world file")
    args = parser.parse_args(argv)

    simulator = (
        Simulator.from_world_file(args.world)
        if args.world
        else Simulator(WorldGenerator.default(seed=args.seed))
    )
    if args.weeks:
        simulator.step(args.weeks)
    if args.save_world:
        simulator.save_world(
            args.save_world,
            description=_save_description(simulator, args.seed),
        )
        print(f"saved world to {args.save_world}")
    if args.weeks or args.no_interactive:
        print(reports.summary(simulator))
        print()
        print(reports.market_report(simulator.world))
        return 0

    print("EconSimulator control board")
    print(HELP)
    print()
    print(reports.summary(simulator))
    return repl(simulator)


def repl(simulator: Simulator) -> int:
    """Interactive command loop."""

    while True:
        try:
            raw = input("econsim> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not raw:
            continue
        try:
            should_exit = handle_command(simulator, raw)
        except Exception as exc:  # pragma: no cover - keeps CLI forgiving
            print(f"error: {exc}", file=sys.stderr)
            continue
        if should_exit:
            return 0


def handle_command(simulator: Simulator, raw: str) -> bool:
    """Execute one CLI command. Returns True when the REPL should exit."""

    parts = shlex.split(raw)
    command = parts[0].lower()
    args = parts[1:]

    if command in {"quit", "exit", "q"}:
        return True
    if command in {"help", "h", "?"}:
        print(HELP)
    elif command == "status":
        print(reports.summary(simulator))
    elif command == "market":
        print(reports.market_report(simulator.world))
    elif command == "buildings":
        print(reports.buildings_report(simulator.world))
    elif command == "pops":
        print(reports.pops_report(simulator.world))
    elif command == "construction":
        print(reports.construction_report(simulator.world))
    elif command == "resources":
        print(reports.resources_report(simulator.world))
    elif command == "catalog":
        print(reports.catalog_report())
    elif command == "build":
        _handle_build(simulator, args)
    elif command in {"step", "run"}:
        weeks = int(args[0]) if args else 1
        simulator.step(weeks)
        print(reports.summary(simulator))
    elif command == "auto":
        _handle_auto(simulator, args)
    elif command == "load":
        _handle_load(simulator, args)
    elif command == "save":
        _handle_save(simulator, args)
    else:
        print(f"unknown command: {command}")
    return False


def _handle_build(simulator: Simulator, args: list[str]) -> None:
    if not args:
        print("usage: build <key> [levels]")
        return
    building_key = args[0]
    levels = int(args[1]) if len(args) > 1 else 1
    if building_key not in BUILDING_TYPES:
        print(f"unknown building key: {building_key}")
        print("try: catalog")
        return
    simulator.world.queue_construction(building_key, levels)
    print(f"queued {levels} level(s) of {building_key}")


def _handle_auto(simulator: Simulator, args: list[str]) -> None:
    if not args or args[0] not in {"on", "off"}:
        print("usage: auto on|off")
        return
    simulator.world.auto_private_investment = args[0] == "on"
    print(f"auto private investment: {args[0]}")


def _handle_load(simulator: Simulator, args: list[str]) -> None:
    if not args:
        print("usage: load <path>")
        return
    path = Path(args[0])
    simulator.load_world(path)
    print(f"loaded world from {path}")
    print(reports.summary(simulator))


def _handle_save(simulator: Simulator, args: list[str]) -> None:
    if not args:
        print("usage: save <path>")
        return
    path = Path(args[0])
    simulator.save_world(
        path,
        description=f"Saved from interactive CLI at week {simulator.world.week}.",
    )
    print(f"saved world to {path}")


def _save_description(simulator: Simulator, seed: int) -> str:
    if simulator.source_path:
        return f"Saved from {simulator.source_path.name} at week {simulator.world.week}."
    return f"Saved from CLI world seed {seed} at week {simulator.world.week}."
