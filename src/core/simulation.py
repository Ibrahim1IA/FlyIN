"""Simulation engine: plans every drone and replays the turns."""

from dataclasses import dataclass

from src.core.graph import Graph
from src.core.models import Drone, MapData, Step
from src.core.pathfinder import PathFinder, ReservationTable


@dataclass(frozen=True)
class DronePosition:
    """Where a drone is at the end of a turn.

    Attributes:
        zone: Current zone, or destination zone while in transit.
        in_transit: True while the drone flies toward a restricted zone.
        connection: Label of the connection while in transit, else None.
    """

    zone: str
    in_transit: bool = False
    connection: str | None = None


class Simulation:
    """Turn-based simulation of the whole fleet.

    The constructor only stores the map; ``run`` computes the schedule.
    Afterwards ``turn_steps`` and ``positions`` let a renderer replay it.
    """

    def __init__(self, map_data: MapData) -> None:
        """Prepare a simulation for ``map_data``."""
        self.map_data: MapData = map_data
        self.graph: Graph = Graph(map_data)
        self.drones: list[Drone] = [
            Drone(drone_id) for drone_id in range(1, map_data.nb_drones + 1)
        ]
        self.total_turns: int = 0

    def run(self) -> int:
        """Plan every drone, one after the other.

        Returns:
            Number of turns needed to deliver every drone.

        Raises:
            NoPathError: If the end zone is unreachable.
        """
        reservations = ReservationTable(self.graph)
        finder = PathFinder(self.graph, reservations)
        for drone in self.drones:
            drone.steps = finder.plan()
        self.total_turns = max(
            (drone.arrival_turn for drone in self.drones), default=0)
        return self.total_turns

    def turn_steps(self, turn: int) -> list[tuple[Drone, Step]]:
        """Moves performed during ``turn`` (1-based), by drone id."""
        moves: list[tuple[Drone, Step]] = []
        for drone in self.drones:
            for step in drone.steps:
                if step.turn == turn:
                    moves.append((drone, step))
        return moves

    def output_lines(self) -> list[str]:
        """The simulation in the mandatory text format, one line a turn."""
        return [
            " ".join(f"{drone.label}-{step.label}"
                     for drone, step in self.turn_steps(turn))
            for turn in range(1, self.total_turns + 1)
        ]

    def positions(self, turn: int) -> dict[int, DronePosition]:
        """Position of every drone at the end of ``turn`` (0 = start)."""
        positions: dict[int, DronePosition] = {}
        for drone in self.drones:
            position = DronePosition(self.map_data.start_name)
            for step in drone.steps:
                if step.turn > turn:
                    break
                if step.in_transit:
                    position = DronePosition(step.zone, True, step.label)
                else:
                    position = DronePosition(step.zone)
            positions[drone.drone_id] = position
        return positions
