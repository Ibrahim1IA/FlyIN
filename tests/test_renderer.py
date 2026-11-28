"""Tests of the terminal renderer."""

import io
from pathlib import Path

from src.core.simulation import Simulation
from src.parsing.parser import MapParser
from src.visual.renderer import TerminalRenderer

MAPS = Path(__file__).resolve().parent.parent / "maps"


def render(map_name: str, visual: bool, color: bool = False) -> str:
    """Run a subject map and return what the renderer prints."""
    path = str(MAPS / map_name)
    simulation = Simulation(MapParser(path).parse_map())
    simulation.run()
    stream = io.StringIO()
    TerminalRenderer(simulation, use_color=color, visual=visual,
                     map_path=path, stream=stream).render()
    return stream.getvalue()


def test_default_mode_is_the_mandatory_format() -> None:
    """Without --visual, the output is exactly the subject format."""
    assert render("easy/01_linear_path.txt", visual=False).splitlines() == [
        "D1-waypoint1",
        "D1-waypoint2 D2-waypoint1",
        "D1-goal D2-waypoint2",
        "D2-goal",
    ]


def test_visual_mode_blocks_and_report() -> None:
    """--visual prints a block per turn, icons and the final report."""
    output = render("medium/03_priority_puzzle.txt", visual=True)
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
    output = render("hard/03_ultimate_challenge.txt", visual=True,
                    color=True)
    assert "whitepriority" not in output
    assert "\033[38;5;51mpriority_hub\033[0m" in output
