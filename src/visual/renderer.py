"""Terminal rendering of a simulation.

Two modes:

* default: the mandatory output, one line per turn
  (``D1-zone D2-zone ...``). When colors are enabled every token takes
  the color of its zone;
* visual (``--visual``): a readable report. Each turn is a block with
  one line per moving drone (``🛸 D1 ➤ zone 🔲``), the zone name in its
  map color and an icon for the zone type, followed by a final summary.
"""

import sys
import time
from pathlib import Path
from typing import TextIO

from src.core.constants import SUBJECT_OPTIMUMS
from src.core.models import Drone, MapData, Step, Zone, ZoneType
from src.core.simulation import Simulation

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

DRONE_ICON: str = "🛸"
ARROW: str = "➤"
END_ICON: str = "🏁"
START_ICON: str = "🏠"
TRANSIT_ICON: str = "✈️"
TYPE_ICONS: dict[ZoneType, str] = {
    ZoneType.NORMAL: "🔲",
    ZoneType.PRIORITY: "⭐",
    ZoneType.RESTRICTED: "⚠️",
    ZoneType.BLOCKED: "⛔",
}

TITLE_RULE: str = "═" * 38
REPORT_RULE: str = "═" * 41
MAX_RATIO: float = 1.25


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
        map_path: str = "",
        stream: TextIO = sys.stdout,
    ) -> None:
        """Configure the renderer.

        Args:
            simulation: A simulation on which ``run`` was already called.
            use_color: Enable ANSI colors.
            visual: Print the readable report instead of the raw lines.
            delay: Seconds to sleep between two turns (animation).
            map_path: Path of the map file, shown in the final report.
            stream: Output stream.
        """
        self.simulation: Simulation = simulation
        self.map_data: MapData = simulation.map_data
        self.painter: ColorPainter = ColorPainter(use_color)
        self.visual: bool = visual
        self.delay: float = max(0.0, delay)
        self.map_path: str = map_path
        self.stream: TextIO = stream

    def render(self) -> None:
        """Print the whole simulation."""
        if self.visual:
            self._print_title()
        for turn in range(1, self.simulation.total_turns + 1):
            moves = self.simulation.turn_steps(turn)
            if self.visual:
                self._print_turn_block(turn, moves)
            else:
                self._write(self._raw_line(moves))
            if self.delay:
                self.stream.flush()
                time.sleep(self.delay)
        if self.visual:
            self._print_report()

    # ------------------------------------------------------------------
    # Default mode: mandatory format
    # ------------------------------------------------------------------

    def _raw_line(self, moves: list[tuple[Drone, Step]]) -> str:
        """``D<id>-<zone>`` tokens of one turn, colored by zone."""
        tokens: list[str] = []
        for drone, step in moves:
            color = self.map_data.zones[step.zone].color
            token = self.painter.paint(f"{drone.label}-{step.label}", color)
            if step.in_transit:
                token = self.painter.style(token, DIM)
            tokens.append(token)
        return " ".join(tokens)

    # ------------------------------------------------------------------
    # Visual mode
    # ------------------------------------------------------------------

    def _print_title(self) -> None:
        """Banner printed before the first turn."""
        self._write(TITLE_RULE)
        self._write(self.painter.style(
            "FLY-IN DRONE SIMULATION".center(len(TITLE_RULE)).rstrip(), BOLD))
        self._write(TITLE_RULE)

    def _print_turn_block(
        self, turn: int, moves: list[tuple[Drone, Step]]
    ) -> None:
        """One block per turn: a title then one line per moving drone."""
        self._write("")
        self._write(self.painter.style(f"Turn {turn}", BOLD))
        for drone, step in moves:
            self._write(self._move_line(drone, step))

    def _move_line(self, drone: Drone, step: Step) -> str:
        """``🛸 D1 ➤ zone 🔲`` (or the connection while in flight)."""
        zone = self.map_data.zones[step.zone]
        if step.in_transit:
            target = self.painter.style(step.label, DIM)
            landing = self.painter.paint(zone.name, zone.color)
            return (f"{DRONE_ICON} {drone.label} {ARROW} {target} "
                    f"{TRANSIT_ICON}  (in flight to {landing})")
        name = self.painter.paint(zone.name, zone.color)
        return f"{DRONE_ICON} {drone.label} {ARROW} {name} {self._icon(zone)}"

    @staticmethod
    def _icon(zone: Zone) -> str:
        """Icon of a zone: end, start, or its type."""
        if zone.is_end:
            return END_ICON
        if zone.is_start:
            return START_ICON
        return TYPE_ICONS[zone.zone_type]

    def _print_report(self) -> None:
        """Final summary: map, turn budget, drones and turns."""
        path = Path(self.map_path)
        level = path.parent.name or "-"
        name = path.stem or "-"
        turns = self.simulation.total_turns
        optimum = SUBJECT_OPTIMUMS.get(f"{level}/{name}")

        self._write("")
        self._write(REPORT_RULE)
        self._write(self.painter.style(
            " 📌 FLY-IN DRONE SIMULATION REPORT 📌", BOLD))
        self._write("")
        self._write(f" Level: {level}")
        self._write(f" The path: {name}")
        if optimum is not None:
            limit = int(optimum * MAX_RATIO)
            verdict = "✅" if turns <= limit else "❌"
            self._write(f" Optimum: {optimum} turns")
            self._write(
                f" Max turns allowed to hit the target: {limit} {verdict}")
        else:
            self._write(" Max turns allowed to hit the target: "
                        "unknown (not a subject map)")
        self._write("")
        self._write(
            f" There were a total of {self.map_data.nb_drones} drones")
        self._write(f" The simulation did a total of {turns} turns")
        self._write(REPORT_RULE)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _write(self, text: str) -> None:
        """Write one line on the output stream."""
        self.stream.write(text + "\n")
