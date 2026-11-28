"""Data model of the Fly-in network: zones, connections, drones, map."""

from dataclasses import dataclass, field
from enum import Enum

from src.core.constants import (
    DEFAULT_MAX_DRONES,
    DEFAULT_MAX_LINK_CAPACITY,
    DRONE_PREFIX,
)


class ZoneType(Enum):
    """Type of a zone, which decides its access rule and movement cost."""

    NORMAL = "normal"
    BLOCKED = "blocked"
    RESTRICTED = "restricted"
    PRIORITY = "priority"

    @property
    def move_cost(self) -> int:
        """Number of turns needed to enter a zone of this type."""
        return 2 if self is ZoneType.RESTRICTED else 1

    @property
    def is_accessible(self) -> bool:
        """Whether a drone may enter a zone of this type."""
        return self is not ZoneType.BLOCKED


@dataclass
class Zone:
    """A node of the network.

    Attributes:
        name: Unique zone name (no dash, no space).
        x: Integer x coordinate (only used for display).
        y: Integer y coordinate (only used for display).
        zone_type: Type of the zone (normal, blocked, restricted, priority).
        color: Optional display color, any single word.
        max_drones: Maximum number of drones in the zone at the end of a
            turn. Ignored for the start and end zones.
        is_start: True for the unique start zone.
        is_end: True for the unique end zone.
    """

    name: str
    x: int
    y: int
    zone_type: ZoneType = ZoneType.NORMAL
    color: str | None = None
    max_drones: int = DEFAULT_MAX_DRONES
    is_start: bool = False
    is_end: bool = False

    @property
    def has_capacity_limit(self) -> bool:
        """Start and end zones accept any number of drones."""
        return not (self.is_start or self.is_end)


@dataclass
class Connection:
    """A bidirectional edge between two zones.

    Attributes:
        zone_a: Name of the first zone, as written in the map file.
        zone_b: Name of the second zone, as written in the map file.
        max_link_capacity: Maximum number of drones traversing the
            connection during the same turn.
    """

    zone_a: str
    zone_b: str
    max_link_capacity: int = DEFAULT_MAX_LINK_CAPACITY

    @property
    def key(self) -> tuple[str, str]:
        """Order-independent identifier: ``a-b`` and ``b-a`` are equal."""
        if self.zone_a <= self.zone_b:
            return (self.zone_a, self.zone_b)
        return (self.zone_b, self.zone_a)

    @property
    def name(self) -> str:
        """Name of the connection as written in the map file."""
        return f"{self.zone_a}-{self.zone_b}"

    def other(self, zone_name: str) -> str:
        """Return the zone at the opposite end of ``zone_name``.

        Args:
            zone_name: One of the two ends of the connection.

        Returns:
            The name of the other end.

        Raises:
            ValueError: If ``zone_name`` is not an end of the connection.
        """
        if zone_name == self.zone_a:
            return self.zone_b
        if zone_name == self.zone_b:
            return self.zone_a
        raise ValueError(f"'{zone_name}' is not an end of {self.name}")


@dataclass(frozen=True)
class Step:
    """One movement of a drone, printed on the output line of its turn.

    Attributes:
        turn: Turn (1-based) at the end of which the move is completed.
        label: Text printed after ``D<id>-``: a zone name, or a connection
            name ``from-to`` while flying toward a restricted zone.
        zone: Zone the drone is heading to.
        in_transit: True while the drone is on a connection, between two
            zones (first turn of a move toward a restricted zone).
    """

    turn: int
    label: str
    zone: str
    in_transit: bool = False


@dataclass
class Drone:
    """A drone and its scheduled flight plan.

    Attributes:
        drone_id: Unique 1-based identifier.
        steps: Ordered list of the moves of the drone.
    """

    drone_id: int
    steps: list[Step] = field(default_factory=list)

    @property
    def label(self) -> str:
        """Identifier printed in the output, e.g. ``D3``."""
        return f"{DRONE_PREFIX}{self.drone_id}"

    @property
    def arrival_turn(self) -> int:
        """Turn at which the drone reaches the end zone (0 if no move)."""
        return self.steps[-1].turn if self.steps else 0


@dataclass
class MapData:
    """Everything read from a map file.

    Attributes:
        nb_drones: Number of drones to deliver.
        zones: Zones indexed by name, in file order.
        connections: Connections in file order.
        start_name: Name of the start zone.
        end_name: Name of the end zone.
    """

    nb_drones: int
    zones: dict[str, Zone]
    connections: list[Connection]
    start_name: str
    end_name: str

    @property
    def start(self) -> Zone:
        """The start zone."""
        return self.zones[self.start_name]

    @property
    def end(self) -> Zone:
        """The end zone."""
        return self.zones[self.end_name]
