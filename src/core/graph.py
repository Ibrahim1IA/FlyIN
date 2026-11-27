"""Adjacency structure of the zone network (hand-written, no graph lib)."""

import heapq

from src.core.models import Connection, MapData, Zone


class Graph:
    """Undirected graph of zones built from a ``MapData``.

    Blocked zones are kept in the zone table (for display) but are never
    returned as a possible destination.
    """

    def __init__(self, map_data: MapData) -> None:
        """Build the adjacency lists.

        Args:
            map_data: The parsed map.
        """
        self.map_data: MapData = map_data
        self.zones: dict[str, Zone] = map_data.zones
        self.start: str = map_data.start_name
        self.end: str = map_data.end_name
        self._adjacency: dict[str, list[tuple[str, Connection]]] = {
            name: [] for name in self.zones
        }
        for connection in map_data.connections:
            self._adjacency[connection.zone_a].append(
                (connection.zone_b, connection))
            self._adjacency[connection.zone_b].append(
                (connection.zone_a, connection))
        self._distances: dict[str, int] | None = None

    def neighbors(self, zone_name: str) -> list[tuple[str, Connection]]:
        """Return the enterable neighbours of a zone.

        Args:
            zone_name: Name of the zone.

        Returns:
            ``(neighbour_name, connection)`` pairs, blocked zones excluded.
        """
        return [
            (name, connection)
            for name, connection in self._adjacency[zone_name]
            if self.zones[name].zone_type.is_accessible
        ]

    def move_cost(self, zone_name: str) -> int:
        """Number of turns needed to enter ``zone_name``."""
        return self.zones[zone_name].zone_type.move_cost

    def distances_to_end(self) -> dict[str, int]:
        """Minimal number of turns from every zone to the end zone.

        Dijkstra run backwards from the end zone, where entering a zone
        costs its movement cost. Zones that cannot reach the end are
        absent from the result. The result is cached: it is used as the
        A* heuristic by the path finder.

        Returns:
            Mapping zone name -> minimal number of turns to the end.
        """
        if self._distances is not None:
            return self._distances
        distances: dict[str, int] = {}
        if not self.zones[self.end].zone_type.is_accessible:
            self._distances = distances
            return distances
        queue: list[tuple[int, str]] = [(0, self.end)]
        while queue:
            distance, name = heapq.heappop(queue)
            if name in distances:
                continue
            distances[name] = distance
            # A drone at ``neighbour`` reaches ``name`` in move_cost(name).
            for neighbour, _ in self._adjacency[name]:
                if neighbour in distances:
                    continue
                # Nobody can stand in a blocked zone, except the drones
                # that start in it (a blocked start zone can be left).
                if (not self.zones[neighbour].zone_type.is_accessible
                        and neighbour != self.start):
                    continue
                heapq.heappush(
                    queue, (distance + self.move_cost(name), neighbour))
        self._distances = distances
        return distances

    def is_end_reachable(self) -> bool:
        """Whether at least one path links the start zone to the end."""
        return self.start in self.distances_to_end()
