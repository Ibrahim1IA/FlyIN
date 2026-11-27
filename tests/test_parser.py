"""Unit tests of the map parser."""

from pathlib import Path

import pytest

from src.core.errors import ParserError
from src.core.models import ZoneType
from src.parsing.parser import MapParser

MAPS = Path(__file__).resolve().parent.parent / "maps"
HEADER = (
    "nb_drones: 3\n"
    "start_hub: start 0 0 [color=green]\n"
    "end_hub: goal 5 0 [color=red]\n"
)


def parse(tmp_path: Path, content: str) -> MapParser:
    """Write ``content`` in a temporary map file and parse it."""
    path = tmp_path / "map.txt"
    path.write_text(content, encoding="utf-8")
    parser = MapParser(str(path))
    parser.parse_map()
    return parser


def test_full_example_from_subject(tmp_path: Path) -> None:
    """The example of chapter VI is parsed with every metadata."""
    content = (
        "nb_drones: 5\n\n"
        "start_hub: hub 0 0 [color=green]\n"
        "end_hub: goal 10 10 [color=yellow]\n"
        "hub: roof1 3 4 [zone=restricted color=red]\n"
        "hub: roof2 6 2 [zone=normal color=blue]\n"
        "hub: corridorA 4 3 [zone=priority color=green max_drones=2]\n"
        "hub: tunnelB 7 4 [zone=normal color=red]\n"
        "hub: obstacleX 5 5 [zone=blocked color=gray]\n"
        "connection: hub-roof1\n"
        "connection: hub-corridorA\n"
        "connection: roof1-roof2\n"
        "connection: roof2-goal\n"
        "connection: corridorA-tunnelB [max_link_capacity=2]\n"
        "connection: tunnelB-goal\n"
    )
    data = MapParser(str(_write(tmp_path, content))).parse_map()
    assert data.nb_drones == 5
    assert data.start_name == "hub" and data.end_name == "goal"
    assert data.zones["roof1"].zone_type is ZoneType.RESTRICTED
    assert data.zones["corridorA"].max_drones == 2
    assert data.zones["obstacleX"].zone_type is ZoneType.BLOCKED
    assert data.zones["roof2"].x == 6 and data.zones["roof2"].y == 2
    assert len(data.connections) == 6
    assert data.connections[4].max_link_capacity == 2


def _write(tmp_path: Path, content: str) -> Path:
    """Write a map file and return its path."""
    path = tmp_path / "map.txt"
    path.write_text(content, encoding="utf-8")
    return path


def test_defaults(tmp_path: Path) -> None:
    """Missing metadata take the default values of the subject."""
    parser = parse(tmp_path, HEADER + "hub: a 1 0\nconnection: start-a\n")
    zone = parser.zones["a"]
    assert zone.zone_type is ZoneType.NORMAL
    assert zone.max_drones == 1
    assert zone.color is None
    assert parser.connections[0].max_link_capacity == 1


def test_comments_and_free_spacing(tmp_path: Path) -> None:
    """Comments, blank lines, extra spaces and a glued '[' are accepted."""
    content = (
        "# header comment\n\n"
        "nb_drones:     3\n"
        "start_hub: start 0 0   # inline comment\n"
        "end_hub: goal 2 -2[color=red]\n"
        "hub: a -1 4 [ max_drones=4   zone=priority ]\n"
        "connection: start-a\n"
    )
    parser = parse(tmp_path, content)
    assert parser.nb_drones == 3
    assert parser.zones["goal"].color == "red"
    assert parser.zones["a"].max_drones == 4
    assert parser.zones["a"].zone_type is ZoneType.PRIORITY


def test_metadata_in_any_order(tmp_path: Path) -> None:
    """Tags inside brackets can appear in any order."""
    parser = parse(tmp_path, HEADER + (
        "hub: a 1 0 [max_drones=2 color=blue zone=priority]\n"))
    zone = parser.zones["a"]
    assert (zone.max_drones, zone.color) == (2, "blue")


def test_max_drones_ignored_on_start_and_end(tmp_path: Path) -> None:
    """max_drones on start/end is ignored and is not an error."""
    content = (
        "nb_drones: 3\n"
        "start_hub: start 0 0 [max_drones=1]\n"
        "end_hub: goal 1 0 [max_drones=abc]\n"
    )
    parser = parse(tmp_path, content)
    assert not parser.zones["start"].has_capacity_limit
    assert not parser.zones["goal"].has_capacity_limit


@pytest.mark.parametrize("body, line, message", [
    ("hub: a 1 0 [zone=lava]\n", 4, "invalid zone type"),
    ("hub: a-b 1 0\n", 4, "dash"),
    ("hub: a x 0\n", 4, "must be an integer"),
    ("hub: a 1 0 [max_drones=0]\n", 4, "positive integer"),
    ("hub: a 1 0 [max_drones=two]\n", 4, "must be an integer"),
    ("hub: a 1 0 [colour=red]\n", 4, "unknown metadata key"),
    ("hub: a 1 0 [color]\n", 4, "key=value"),
    ("hub: a 1 0 [color=red\n", 4, "unbalanced"),
    ("hub: a 1 0 [color=red] extra\n", 4, "nothing may follow"),
    ("hub: a 1 0 [color=red color=blue]\n", 4, "repeated"),
    ("hub: a 1\n", 4, "expects"),
    ("hub: start 1 0\n", 4, "defined twice"),
    ("start_hub: other 1 1\n", 4, "more than once"),
    ("end_hub: other 1 1\n", 4, "more than once"),
    ("nb_drones: 4\n", 4, "more than once"),
    ("connection: start-ghost\n", 4, "undefined zone"),
    ("connection: start-start\n", 4, "itself"),
    ("connection: start-goal [max_link_capacity=0]\n", 4, "positive"),
    ("connection: start-goal [max_link_capacity=x]\n", 4, "integer"),
    ("connection: start-goal [zone=normal]\n", 4, "unknown metadata key"),
    ("connection: start-goal-start\n", 4, "expects"),
    ("connection: start-goal\nconnection: goal-start\n", 5, "duplicate"),
    ("tower: a 1 0\n", 4, "unknown keyword"),
    ("just some text\n", 4, "expected"),
])
def test_invalid_lines(
    tmp_path: Path, body: str, line: int, message: str
) -> None:
    """Each invalid line stops the parsing with its line number."""
    with pytest.raises(ParserError) as error:
        parse(tmp_path, HEADER + body)
    assert error.value.line_number == line
    assert message in str(error.value)
    assert f"line {line}" in str(error.value)


@pytest.mark.parametrize("content, message", [
    ("", "missing 'nb_drones'"),
    ("# only a comment\n", "missing 'nb_drones'"),
    ("nb_drones: 2\nend_hub: goal 1 0\n", "missing 'start_hub'"),
    ("nb_drones: 2\nstart_hub: start 0 0\n", "missing 'end_hub'"),
    ("start_hub: s 0 0\nnb_drones: 2\n", "first line"),
    ("nb_drones: -3\n", "positive"),
    ("nb_drones: many\n", "integer"),
])
def test_invalid_files(tmp_path: Path, content: str, message: str) -> None:
    """Global structure errors."""
    with pytest.raises(ParserError) as error:
        parse(tmp_path, content)
    assert message in str(error.value)


def test_missing_file() -> None:
    """A missing file is a clean ParserError, not a crash."""
    with pytest.raises(ParserError, match="not found"):
        MapParser("does/not/exist.txt").parse_map()


def test_directory_instead_of_file(tmp_path: Path) -> None:
    """Passing a directory is reported cleanly."""
    with pytest.raises(ParserError, match="directory"):
        MapParser(str(tmp_path)).parse_map()


@pytest.mark.parametrize(
    "path", sorted((MAPS / "invalid").glob("*.txt")), ids=lambda p: p.stem)
def test_invalid_map_files(path: Path) -> None:
    """Every map of maps/invalid is rejected by the parser or the planner.

    ``disconnected`` and ``blocked_only_path`` are syntactically valid:
    they are checked in the simulation tests.
    """
    if path.stem in {"disconnected", "blocked_only_path"}:
        MapParser(str(path)).parse_map()
        return
    with pytest.raises(ParserError):
        MapParser(str(path)).parse_map()
