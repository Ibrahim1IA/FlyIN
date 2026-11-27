"""Tests of the planner and of the simulation output."""

from pathlib import Path

import pytest

from src.core.errors import NoPathError, ValidationError
from src.core.models import MapData
from src.core.simulation import Simulation
from src.core.validator import SimulationValidator
from src.parsing.parser import MapParser

MAPS = Path(__file__).resolve().parent.parent / "maps"

# Reference optimum of every map shipped with the subject (VII.6).
OPTIMUMS: dict[str, int] = {
    "easy/01_linear_path.txt": 4,
    "easy/02_simple_fork.txt": 4,
    "easy/03_basic_capacity.txt": 4,
    "medium/01_dead_end_trap.txt": 8,
    "medium/02_circular_loop.txt": 10,
    "medium/03_priority_puzzle.txt": 6,
    "hard/01_maze_nightmare.txt": 13,
    "hard/02_capacity_hell.txt": 16,
    "hard/03_ultimate_challenge.txt": 26,
}


def load(tmp_path: Path, content: str) -> MapData:
    """Parse a map given as text."""
    path = tmp_path / "map.txt"
    path.write_text(content, encoding="utf-8")
    return MapParser(str(path)).parse_map()


def simulate(map_data: MapData) -> list[str]:
    """Run the simulation, validate it and return its output lines."""
    simulation = Simulation(map_data)
    turns = simulation.run()
    lines = simulation.output_lines()
    assert len(lines) == turns
    assert SimulationValidator(map_data).validate(lines) == turns
    return lines


@pytest.mark.parametrize("name", sorted(OPTIMUMS))
def test_subject_maps_within_25_percent(name: str) -> None:
    """Every subject map is valid and within 1.25 x the optimum."""
    map_data = MapParser(str(MAPS / name)).parse_map()
    lines = simulate(map_data)
    assert len(lines) <= 1.25 * OPTIMUMS[name]


def test_linear_path_output(tmp_path: Path) -> None:
    """Single file: the column advances one step per turn."""
    lines = simulate(MapParser(
        str(MAPS / "easy/01_linear_path.txt")).parse_map())
    assert lines == [
        "D1-waypoint1",
        "D1-waypoint2 D2-waypoint1",
        "D1-goal D2-waypoint2",
        "D2-goal",
    ]


def test_restricted_queue_example_of_subject(tmp_path: Path) -> None:
    """Two drones queueing for a restricted connection (VII.3)."""
    map_data = load(tmp_path, (
        "nb_drones: 2\n"
        "start_hub: start 0 0\n"
        "end_hub: restrictedZone 1 0 [zone=restricted]\n"
        "connection: start-restrictedZone\n"
    ))
    assert simulate(map_data) == [
        "D1-start-restrictedZone",
        "D1-restrictedZone D2-start-restrictedZone",
        "D2-restrictedZone",
    ]


def test_blocked_zone_is_avoided(tmp_path: Path) -> None:
    """The short path through a blocked zone is never used."""
    map_data = MapParser(
        str(MAPS / "custom/blocked_and_restricted.txt")).parse_map()
    for line in simulate(map_data):
        assert "shortcut" not in line


def test_priority_zone_preferred_on_tie(tmp_path: Path) -> None:
    """Between two equally fast paths, the priority one is taken."""
    map_data = load(tmp_path, (
        "nb_drones: 1\n"
        "start_hub: start 0 0\n"
        "end_hub: goal 2 0\n"
        "hub: plain 1 1\n"
        "hub: fast 1 -1 [zone=priority]\n"
        "connection: start-plain\n"
        "connection: plain-goal\n"
        "connection: start-fast\n"
        "connection: fast-goal\n"
    ))
    assert simulate(map_data) == ["D1-fast", "D1-goal"]


def test_capacity_forces_split_on_two_paths(tmp_path: Path) -> None:
    """Drones are distributed over disjoint paths when it is faster."""
    lines = simulate(MapParser(
        str(MAPS / "easy/02_simple_fork.txt")).parse_map())
    used = " ".join(lines)
    assert "path_a" in used and "path_b" in used


@pytest.mark.parametrize("name", ["disconnected", "blocked_only_path"])
def test_unreachable_end_is_reported(name: str) -> None:
    """A valid but unsolvable map raises a clear NoPathError."""
    map_data = MapParser(str(MAPS / "invalid" / f"{name}.txt")).parse_map()
    with pytest.raises(NoPathError, match="no path"):
        Simulation(map_data).run()


def test_many_drones(tmp_path: Path) -> None:
    """Any number of drones: the throughput bound is reached."""
    map_data = MapParser(
        str(MAPS / "easy/01_linear_path.txt")).parse_map()
    map_data.nb_drones = 100
    # 3 moves for the first drone, then one delivery per turn.
    assert len(simulate(map_data)) == 3 + 99


def test_start_and_end_have_no_capacity(tmp_path: Path) -> None:
    """All drones may arrive in the end zone on the same turn."""
    map_data = load(tmp_path, (
        "nb_drones: 5\n"
        "start_hub: start 0 0 [max_drones=1]\n"
        "end_hub: goal 1 0 [max_drones=1]\n"
        "connection: start-goal [max_link_capacity=5]\n"
    ))
    assert simulate(map_data) == ["D1-goal D2-goal D3-goal D4-goal D5-goal"]


# ----------------------------------------------------------------------
# Validator: it must catch every kind of illegal output.
# ----------------------------------------------------------------------

LINE_MAP = (
    "nb_drones: 2\n"
    "start_hub: start 0 0\n"
    "hub: a 1 0\n"
    "hub: r 2 0 [zone=restricted]\n"
    "hub: wall 1 1 [zone=blocked]\n"
    "end_hub: goal 3 0\n"
    "connection: start-a [max_link_capacity=2]\n"
    "connection: a-r\n"
    "connection: r-goal\n"
    "connection: start-wall\n"
    "connection: wall-goal\n"
)


@pytest.mark.parametrize("lines, message", [
    (["D1-a D2-a"], "2 drones in zone 'a'"),
    (["D1-r"], "missing connection"),
    (["D1-wall"], "blocked"),
    (["D1-a", "D1-r"], "without the one-turn transit"),
    (["D1-a", "D1-a-r", ""], "waits on a connection"),
    (["D1-a", "D1-a-r", "D1-goal"], "must land"),
    (["D1-a D1-a"], "moves twice"),
    (["D9-a"], "unknown drone"),
    (["X1-a"], "malformed"),
    (["D1-a"], "not delivered"),
])
def test_validator_rejects(
    tmp_path: Path, lines: list[str], message: str
) -> None:
    """Each rule break is detected."""
    map_data = load(tmp_path, LINE_MAP)
    with pytest.raises(ValidationError, match=message):
        SimulationValidator(map_data).validate(lines)


def test_validator_link_capacity(tmp_path: Path) -> None:
    """Two drones on a capacity-1 connection in the same turn."""
    map_data = load(tmp_path, (
        "nb_drones: 2\n"
        "start_hub: start 0 0\n"
        "end_hub: goal 1 0\n"
        "connection: start-goal\n"
    ))
    with pytest.raises(ValidationError, match="on connection"):
        SimulationValidator(map_data).validate(["D1-goal D2-goal"])
