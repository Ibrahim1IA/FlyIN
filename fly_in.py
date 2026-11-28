"""Fly-in entry point.

Usage::

    python3 fly_in.py <map_file> [--visual] [--no-color | --color]
                                 [--delay SECONDS] [--check]
"""

import argparse
import os
import sys

from src.core.errors import FlyInError
from src.core.simulation import Simulation
from src.core.validator import SimulationValidator
from src.parsing.parser import MapParser
from src.visual.renderer import TerminalRenderer


class FlyInApp:
    """Command line application: parse, simulate, render."""

    def __init__(self, argv: list[str]) -> None:
        """Parse the command line arguments.

        Args:
            argv: Arguments without the program name.
        """
        self.args: argparse.Namespace = self._build_parser().parse_args(argv)

    @staticmethod
    def _build_parser() -> argparse.ArgumentParser:
        """Describe the accepted command line options."""
        parser = argparse.ArgumentParser(
            prog="fly_in.py",
            description="Route a fleet of drones from the start zone to "
                        "the end zone in as few turns as possible.")
        parser.add_argument("map_file", help="path of the map file")
        parser.add_argument(
            "-v", "--visual", action="store_true",
            help="readable report: one block per turn, icons, summary")
        colors = parser.add_mutually_exclusive_group()
        colors.add_argument(
            "--color", dest="color", action="store_true", default=None,
            help="force colors (default: only on a terminal)")
        colors.add_argument(
            "--no-color", dest="color", action="store_false",
            help="disable colors")
        parser.add_argument(
            "--delay", type=float, default=0.0, metavar="SECONDS",
            help="pause between two turns (animation)")
        parser.add_argument(
            "--check", action="store_true",
            help="re-validate the output with the rule checker and print "
                 "a summary on stderr")
        return parser

    def run(self) -> int:
        """Run the program.

        Returns:
            The process exit status (0 on success).
        """
        args = self.args
        try:
            map_data = MapParser(args.map_file).parse_map()
            simulation = Simulation(map_data)
            simulation.run()
            use_color = (sys.stdout.isatty() if args.color is None
                         else bool(args.color))
            TerminalRenderer(
                simulation, use_color=use_color, visual=args.visual,
                delay=args.delay, map_path=args.map_file).render()
            if args.check:
                turns = SimulationValidator(map_data).validate(
                    simulation.output_lines())
                print(f"[check] valid simulation: {map_data.nb_drones} "
                      f"drones delivered in {turns} turns", file=sys.stderr)
        except FlyInError as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1
        except KeyboardInterrupt:
            print("\nInterrupted.", file=sys.stderr)
            return 130
        except BrokenPipeError:
            # Output piped into a program that stopped reading (e.g. head):
            # silence the final flush of Python instead of crashing.
            devnull = os.open(os.devnull, os.O_WRONLY)
            os.dup2(devnull, sys.stdout.fileno())
            return 1
        return 0


def main() -> int:
    """Program entry point."""
    return FlyInApp(sys.argv[1:]).run()


if __name__ == "__main__":
    sys.exit(main())
