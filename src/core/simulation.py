"""Simulation engine: plans every drone and replays the turns."""

from src.core.graph import Graph
from src.core.models import Drone, MapData, Step
from src.core.pathfinder import PathFinder, ReservationTable


class Simulation:
    """Turn-based simulation of the whole fleet.

    The constructor only stores the map; ``run`` computes the schedule.
    Afterwards ``turn_steps`` and ``output_lines`` replay it turn by turn.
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
