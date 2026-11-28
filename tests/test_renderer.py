"""Tests of the terminal renderer."""

import io
from pathlib import Path

from src.core.simulation import Simulation
from src.parsing.parser import MapParser
from src.visual.renderer import TerminalRenderer

MAPS = Path(__file__).resolve().parent.parent / "maps"


def render(map_name: str, color: bool = False) -> str:
    """Run a subject map and return what the renderer prints."""
    path = str(MAPS / map_name)
    simulation = Simulation(MapParser(path).parse_map())
    simulation.run()
    stream = io.StringIO()
    TerminalRenderer(simulation, use_color=color, map_path=path,
                     stream=stream).render()
    return stream.getvalue()


def test_linear_path_display() -> None:
    """The whole display of the simplest map, without colors."""
    assert render("easy/01_linear_path.txt").splitlines() == [
        "══════════════════════════════════════",
        "       FLY-IN DRONE SIMULATION",
        "══════════════════════════════════════",
        "",
        "Turn 1",
        "🛸 D1 ➤ waypoint1 🔲",
        "",
        "Turn 2",
        "🛸 D1 ➤ waypoint2 🔲",
        "🛸 D2 ➤ waypoint1 🔲",
        "",
        "Turn 3",
        "🛸 D1 ➤ goal 🏁",
        "🛸 D2 ➤ waypoint2 🔲",
        "",
        "Turn 4",
        "🛸 D2 ➤ goal 🏁",
        "",
        "═════════════════════════════════════════",
        " 📌 FLY-IN DRONE SIMULATION REPORT 📌",
        "",
        " Level: easy",
        " The path: 01_linear_path",
        " Optimum: 4 turns",
        " Max turns allowed to hit the target: 5 ✅",
        "",
        " There were a total of 2 drones",
        " The simulation did a total of 4 turns",
        "═════════════════════════════════════════",
    ]


def test_blocks_icons_and_report() -> None:
    """A block per turn, zone-type icons, transit and the final report."""
    output = render("medium/03_priority_puzzle.txt")
    assert "FLY-IN DRONE SIMULATION" in output
    assert "Turn 1\n🛸 D1 ➤ fast_junction ⭐" in output
    assert "➤ slow_path1 ⚠️" in output
    assert "in flight to slow_path1" in output
    assert "🛸 D1 ➤ goal 🏁" in output
    assert " Level: medium" in output
    assert " The path: 03_priority_puzzle" in output
    assert " Max turns allowed to hit the target: 7 ✅" in output
    assert " The simulation did a total of 6 turns" in output


def test_colors_never_leak_color_names() -> None:
    """Zone names are wrapped in ANSI codes, never prefixed by a name."""
    output = render("hard/03_ultimate_challenge.txt", color=True)
    assert "whitepriority" not in output
    assert "\033[38;5;51mpriority_hub\033[0m" in output
