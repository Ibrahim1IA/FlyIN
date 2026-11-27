"""Colored terminal rendering of a simulation.

Two modes:

* default: the mandatory output, one line per turn. When colors are
  enabled every ``D<id>-<zone>`` token takes the color of its zone;
* visual (``--visual``): each turn line is followed by a dashboard of the
  zones (type, occupancy bar, drones inside), the drones in flight on a
  connection and the delivery progress.
"""

import sys
import time
from typing import TextIO

from src.core.models import MapData, Zone, ZoneType
from src.core.simulation import DronePosition, Simulation

RESET: str = "\033[0m"
BOLD: str = "\033[1m"
DIM: str = "\033[2m"

# Color names found in maps -> ANSI 256-color codes. Any other name is
# accepted by the parser and simply displayed without color.
COLOR_CODES: dict[str, int] = {
    "black": 240, "white": 255, "gray": 245, "grey": 245,
    "red": 196, "darkred": 124, "crimson": 160, "maroon": 88,
    "green": 40, "lime": 118, "blue": 33, "cyan": 51,
    "yellow": 226, "gold": 220, "orange": 208, "brown": 130,
    "magenta": 201, "purple": 129, "violet": 177, "pink": 213,
}
RAINBOW: tuple[int, ...] = (196, 208, 226, 40, 33, 129)

TYPE_BADGES: dict[ZoneType, str] = {
    ZoneType.NORMAL: "   ",
    ZoneType.PRIORITY: "[P]",
    ZoneType.RESTRICTED: "[R]",
    ZoneType.BLOCKED: "[X]",
}


class ColorPainter:
    """Apply ANSI colors to text, or do nothing when colors are off."""

    def __init__(self, enabled: bool) -> None:
        """Create a painter.

        Args:
            enabled: When False, every method returns the text unchanged.
        """
        self.enabled: bool = enabled

    def paint(self, text: str, color: str | None) -> str:
        """Color ``text`` with a map color name (unknown names: no color)."""
        if not self.enabled or color is None:
            return text
        if color == "rainbow":
            return "".join(
                f"\033[38;5;{RAINBOW[index % len(RAINBOW)]}m{char}"
                for index, char in enumerate(text)) + RESET
        code = COLOR_CODES.get(color.lower())
        if code is None:
            return text
        return f"\033[38;5;{code}m{text}{RESET}"

    def style(self, text: str, ansi: str) -> str:
        """Apply a raw ANSI style such as ``BOLD`` or ``DIM``."""
        if not self.enabled:
            return text
        return f"{ansi}{text}{RESET}"


class TerminalRenderer:
    """Print a computed simulation to a text stream."""

    def __init__(
        self,
        simulation: Simulation,
        use_color: bool,
        visual: bool = False,
        delay: float = 0.0,
        stream: TextIO = sys.stdout,
    ) -> None:
        """Configure the renderer.

        Args:
            simulation: A simulation on which ``run`` was already called.
            use_color: Enable ANSI colors.
            visual: Print the per-turn dashboard.
            delay: Seconds to sleep between two turns (animation).
            stream: Output stream.
        """
        self.simulation: Simulation = simulation
        self.map_data: MapData = simulation.map_data
        self.painter: ColorPainter = ColorPainter(use_color)
        self.visual: bool = visual
        self.delay: float = max(0.0, delay)
        self.stream: TextIO = stream
        self._name_width: int = max(
            (len(name) for name in self.map_data.zones), default=0)

    def render(self) -> None:
        """Print the whole simulation."""
        if self.visual:
            self._print_header()
        for turn in range(1, self.simulation.total_turns + 1):
            line = self._colored_line(turn)
            if self.visual:
                title = self.painter.style(f"Turn {turn:>3} |", BOLD)
                self._write(f"\n{title} {line}")
                self._print_dashboard(turn)
            else:
                self._write(line)
            if self.delay:
                self.stream.flush()
                time.sleep(self.delay)
        if self.visual:
            self._print_footer()

    # ------------------------------------------------------------------
    # Turn line
    # ------------------------------------------------------------------

    def _colored_line(self, turn: int) -> str:
        """The mandatory output line of ``turn``, colored by zone."""
        tokens: list[str] = []
        for drone, step in self.simulation.turn_steps(turn):
            color = self.map_data.zones[step.zone].color
            token = f"{drone.label}-{step.label}"
            if step.in_transit:
                tokens.append(self.painter.style(
                    self.painter.paint(token, color), DIM))
            else:
                tokens.append(self.painter.paint(token, color))
        return " ".join(tokens)

    # ------------------------------------------------------------------
    # Visual mode
    # ------------------------------------------------------------------

    def _print_header(self) -> None:
        """Summary of the map before the first turn."""
        data = self.map_data
        self._write(self.painter.style("=== Fly-in simulation ===", BOLD))
        self._write(
            f"{data.nb_drones} drones | {len(data.zones)} zones | "
            f"{len(data.connections)} connections | "
            f"start: {self._zone_name(data.start)} | "
            f"end: {self._zone_name(data.end)}")
        self._write("Legend: [P] priority  [R] restricted (2 turns)  "
                    "[X] blocked  [oo.] occupancy (yellow = full)  "
                    "* start/end (no capacity limit)")

    def _print_dashboard(self, turn: int) -> None:
        """Occupancy of every zone at the end of ``turn``."""
        positions = self.simulation.positions(turn)
        by_zone: dict[str, list[int]] = {}
        flying: list[tuple[int, DronePosition]] = []
        for drone_id, position in positions.items():
            if position.in_transit:
                flying.append((drone_id, position))
            else:
                by_zone.setdefault(position.zone, []).append(drone_id)

        for zone in self.map_data.zones.values():
            drones = by_zone.get(zone.name, [])
            if zone.is_end:
                continue
            if not drones and zone.zone_type is ZoneType.BLOCKED:
                continue
            self._write("  " + self._zone_row(zone, drones))

        for drone_id, position in flying:
            self._write(
                f"  {self.painter.style('in flight', DIM)}: D{drone_id} on "
                f"{position.connection} -> lands in "
                f"{self._zone_name(self.map_data.zones[position.zone])}")

        delivered = len(by_zone.get(self.map_data.end_name, []))
        total = self.map_data.nb_drones
        width = 20
        filled = width * delivered // total if total else width
        bar = "#" * filled
        if filled:
            bar = self.painter.paint(bar, "green")
        bar += "." * (width - filled)
        self._write(f"  delivered [{bar}] {delivered}/{total}")

    def _zone_row(self, zone: Zone, drones: list[int]) -> str:
        """One dashboard row: badge, name, occupancy bar and drones."""
        badge = TYPE_BADGES[zone.zone_type]
        name = self._zone_name(zone, pad=True)
        if zone.has_capacity_limit:
            used = len(drones)
            bar = "[" + "o" * used + "." * max(0, zone.max_drones - used) + "]"
            if used >= zone.max_drones:
                bar = self.painter.paint(bar, "yellow")  # zone is full
        else:
            bar = f"* {len(drones)}"
        content = " ".join(f"D{drone_id}" for drone_id in drones)
        return f"{badge} {name} {bar} {content}".rstrip()

    def _print_footer(self) -> None:
        """Final statistics."""
        self._write(self.painter.style(
            f"\nAll {self.map_data.nb_drones} drones delivered in "
            f"{self.simulation.total_turns} turns.", BOLD))

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _zone_name(self, zone: Zone, pad: bool = False) -> str:
        """Zone name in its own color, optionally padded for alignment."""
        text = zone.name.ljust(self._name_width) if pad else zone.name
        return self.painter.paint(text, zone.color)

    def _write(self, text: str) -> None:
        """Write one line on the output stream."""
        self.stream.write(text + "\n")
