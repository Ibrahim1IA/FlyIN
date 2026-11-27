"""Independent checker of a simulation output.

It does not reuse the path finder: it replays the printed lines on the
map and checks every movement, occupancy and capacity rule of the
subject. It is used by ``fly_in.py --check`` and by the test suite.
"""

from dataclasses import dataclass

from src.core.constants import DRONE_PREFIX
from src.core.errors import ValidationError
from src.core.models import Connection, MapData, ZoneType


@dataclass
class _DroneState:
    """Replay state of one drone (``transit_to`` set while on a link)."""

    zone: str
    transit_to: str | None = None


class SimulationValidator:
    """Replay output lines and raise ``ValidationError`` on any rule break.

    Checked rules:
        * a drone moves at most once per turn, only along a connection;
        * blocked zones are never entered;
        * a restricted zone is entered through a one-turn transit on the
          connection, and the drone must arrive on the next turn;
        * zone capacity (``max_drones``) at the end of every turn, start
          and end zones excepted;
        * connection capacity (``max_link_capacity``) during every turn;
        * delivered drones do not move any more and, at the end, every
          drone is delivered.
    """

    def __init__(self, map_data: MapData) -> None:
        """Bind the validator to the map the output was produced for."""
        self.map_data: MapData = map_data
        self._links: dict[tuple[str, str], Connection] = {
            connection.key: connection
            for connection in map_data.connections
        }

    def validate(self, lines: list[str]) -> int:
        """Check the whole output.

        Args:
            lines: One string per turn, as printed by the simulation.

        Returns:
            The number of turns.

        Raises:
            ValidationError: On the first broken rule.
        """
        states = {
            drone_id: _DroneState(self.map_data.start_name)
            for drone_id in range(1, self.map_data.nb_drones + 1)
        }
        for turn, line in enumerate(lines, start=1):
            self._play_turn(turn, line, states)
        for drone_id, state in states.items():
            if state.zone != self.map_data.end_name:
                raise ValidationError(
                    f"{DRONE_PREFIX}{drone_id} is not delivered at the end "
                    f"(still in '{state.zone}')")
        return len(lines)

    def _play_turn(
        self, turn: int, line: str, states: dict[int, _DroneState]
    ) -> None:
        """Apply the moves of one line, then check the capacities."""
        link_usage: dict[tuple[str, str], int] = {}
        moved: set[int] = set()
        in_transit = {
            drone_id for drone_id, state in states.items()
            if state.transit_to is not None
        }

        for token in line.split():
            drone_id, target = self._parse_token(turn, token)
            if drone_id not in states:
                raise ValidationError(
                    f"turn {turn}: unknown drone in '{token}'")
            if drone_id in moved:
                raise ValidationError(
                    f"turn {turn}: {DRONE_PREFIX}{drone_id} moves twice")
            moved.add(drone_id)
            self._move(turn, token, states[drone_id], target, link_usage)

        # A drone flying toward a restricted zone cannot wait on the link.
        for drone_id in sorted(in_transit - moved):
            raise ValidationError(
                f"turn {turn}: {DRONE_PREFIX}{drone_id} waits on a "
                "connection instead of landing")
        self._check_links(turn, link_usage)
        self._check_zones(turn, states)

    def _parse_token(self, turn: int, token: str) -> tuple[int, str]:
        """Split ``D<id>-<target>`` into its id and target."""
        head, sep, target = token.partition("-")
        if (not sep or not target or not head.startswith(DRONE_PREFIX)
                or not head[len(DRONE_PREFIX):].isdigit()):
            raise ValidationError(f"turn {turn}: malformed move '{token}'")
        return int(head[len(DRONE_PREFIX):]), target

    def _move(
        self,
        turn: int,
        token: str,
        state: _DroneState,
        target: str,
        link_usage: dict[tuple[str, str], int],
    ) -> None:
        """Apply one ``D<id>-<target>`` token to the drone state."""
        zones = self.map_data.zones
        if state.zone == self.map_data.end_name:
            raise ValidationError(
                f"turn {turn}: '{token}' moves an already delivered drone")

        # Second half of a move toward a restricted zone.
        if state.transit_to is not None:
            if target != state.transit_to:
                raise ValidationError(
                    f"turn {turn}: '{token}' must land in "
                    f"'{state.transit_to}'")
            state.zone = state.transit_to
            state.transit_to = None
            return

        # First half of a move toward a restricted zone: "from-to".
        if "-" in target:
            source, _, destination = target.partition("-")
            connection = self._connection(turn, token, source, destination)
            if state.zone not in (source, destination):
                raise ValidationError(
                    f"turn {turn}: '{token}' does not start from "
                    f"'{state.zone}'")
            destination = connection.other(state.zone)
            if zones[destination].zone_type is not ZoneType.RESTRICTED:
                raise ValidationError(
                    f"turn {turn}: '{token}' is a transit toward a zone "
                    "that is not restricted")
            link_usage[connection.key] = link_usage.get(connection.key, 0) + 1
            state.transit_to = destination
            return

        # Regular one-turn move.
        if target not in zones:
            raise ValidationError(f"turn {turn}: unknown zone in '{token}'")
        connection = self._connection(turn, token, state.zone, target)
        zone_type = zones[target].zone_type
        if zone_type is ZoneType.BLOCKED:
            raise ValidationError(
                f"turn {turn}: '{token}' enters a blocked zone")
        if zone_type is ZoneType.RESTRICTED:
            raise ValidationError(
                f"turn {turn}: '{token}' enters a restricted zone without "
                "the one-turn transit on the connection")
        link_usage[connection.key] = link_usage.get(connection.key, 0) + 1
        state.zone = target

    def _connection(
        self, turn: int, token: str, zone_a: str, zone_b: str
    ) -> Connection:
        """Return the connection between two zones or raise."""
        key = (zone_a, zone_b) if zone_a <= zone_b else (zone_b, zone_a)
        connection = self._links.get(key)
        if connection is None:
            raise ValidationError(
                f"turn {turn}: '{token}' uses a missing connection "
                f"{zone_a}-{zone_b}")
        return connection

    def _check_links(
        self, turn: int, link_usage: dict[tuple[str, str], int]
    ) -> None:
        """Connection capacity during the turn."""
        for key, used in link_usage.items():
            capacity = self._links[key].max_link_capacity
            if used > capacity:
                raise ValidationError(
                    f"turn {turn}: {used} drones on connection "
                    f"{key[0]}-{key[1]} (capacity {capacity})")

    def _check_zones(
        self, turn: int, states: dict[int, _DroneState]
    ) -> None:
        """Zone capacity at the end of the turn."""
        occupancy: dict[str, int] = {}
        for state in states.values():
            if state.transit_to is None:
                occupancy[state.zone] = occupancy.get(state.zone, 0) + 1
        for name, count in occupancy.items():
            zone = self.map_data.zones[name]
            if zone.has_capacity_limit and count > zone.max_drones:
                raise ValidationError(
                    f"turn {turn}: {count} drones in zone '{name}' "
                    f"(capacity {zone.max_drones})")
