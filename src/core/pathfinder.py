"""Time-aware path finding with a reservation table.

Idea (cooperative A*, also called prioritized planning):

* Drones are planned one after the other.
* Each planned flight is written in a ``ReservationTable``: for every
  turn, how many drones stand in each zone at the end of the turn and how
  many drones use each connection during the turn.
* The next drone searches the earliest arrival in the *time-expanded*
  graph, whose states are ``(zone, turn)``, using only the capacity left
  by the drones already planned. Waiting is a regular move, so strategic
  waiting and the use of alternative (longer) paths come for free.

Because a plan never violates the reservations of the previous ones, the
final schedule respects every capacity and cannot deadlock.
"""

import heapq
from dataclasses import dataclass

from src.core.errors import NoPathError
from src.core.graph import Graph
from src.core.models import Connection, Step, ZoneType


class ReservationTable:
    """Capacity already used, turn by turn, by the planned drones.

    Turn ``t`` is the move that brings the state from ``t - 1`` to ``t``.
    ``zone`` counters describe the state at the end of turn ``t`` and
    ``link`` counters the drones traversing a connection during turn
    ``t``.
    """

    def __init__(self, graph: Graph) -> None:
        """Create an empty table for ``graph``."""
        self.graph: Graph = graph
        self._zone_usage: dict[tuple[str, int], int] = {}
        self._link_usage: dict[tuple[tuple[str, str], int], int] = {}
        self.last_turn: int = 0

    def zone_has_room(self, zone_name: str, turn: int) -> bool:
        """Whether one more drone may stand in the zone at end of turn."""
        zone = self.graph.zones[zone_name]
        if not zone.has_capacity_limit:
            return True
        used = self._zone_usage.get((zone_name, turn), 0)
        return used < zone.max_drones

    def link_has_room(self, connection: Connection, turn: int) -> bool:
        """Whether one more drone may traverse the connection this turn."""
        used = self._link_usage.get((connection.key, turn), 0)
        return used < connection.max_link_capacity

    def reserve_zone(self, zone_name: str, turn: int) -> None:
        """Count one more drone in the zone at the end of ``turn``."""
        if self.graph.zones[zone_name].has_capacity_limit:
            key = (zone_name, turn)
            self._zone_usage[key] = self._zone_usage.get(key, 0) + 1
        self.last_turn = max(self.last_turn, turn)

    def reserve_link(self, connection: Connection, turn: int) -> None:
        """Count one more drone on the connection during ``turn``."""
        key = (connection.key, turn)
        self._link_usage[key] = self._link_usage.get(key, 0) + 1
        self.last_turn = max(self.last_turn, turn)


@dataclass(frozen=True)
class _Transition:
    """Edge of the time-expanded graph, used to rebuild a path.

    ``connection`` is None for a wait. A move toward a restricted zone
    lasts two turns: ``arrival - departure == 2``.
    """

    source: str
    departure: int
    target: str
    arrival: int
    connection: Connection | None


class PathFinder:
    """Earliest-arrival search of one drone in the time-expanded graph."""

    def __init__(self, graph: Graph, reservations: ReservationTable) -> None:
        """Bind the finder to a graph and to the shared reservations.

        Raises:
            NoPathError: If the end zone cannot be reached at all.
        """
        self.graph: Graph = graph
        self.reservations: ReservationTable = reservations
        self.heuristic: dict[str, int] = graph.distances_to_end()
        if graph.start not in self.heuristic:
            raise NoPathError(
                f"no path links the start zone '{graph.start}' to the end "
                f"zone '{graph.end}' (disconnected graph or blocked zones)")

    def plan(self) -> list[Step]:
        """Find, reserve and return the fastest flight for one drone.

        Returns:
            The steps of the drone, in turn order.
        """
        transitions = self._search()
        for transition in transitions:
            self._reserve(transition)
        return self._to_steps(transitions)

    # ------------------------------------------------------------------
    # A* search
    # ------------------------------------------------------------------

    def _search(self) -> list[_Transition]:
        """A* over ``(zone, turn)`` states.

        Priority of a state, compared lexicographically:

        1. estimated arrival turn ``turn + heuristic`` (admissible, so the
           first time the end is popped the arrival is the earliest one);
        2. number of turns spent waiting outside the start zone: waiting
           in the start zone is free, waiting elsewhere uses capacity that
           the next drones may need;
        3. number of non-priority zones entered, so that priority zones
           are preferred when they are as fast as the others.

        The search horizon is finite: once every reservation is over the
        drone can always fly the static shortest path, so a solution
        exists before ``last_turn + distance(start) + 1``.
        """
        start = self.graph.start
        end = self.graph.end
        horizon = self.reservations.last_turn + self.heuristic[start] + 1

        counter = 0
        queue: list[tuple[int, int, int, int, str, int]] = [
            (self.heuristic[start], 0, 0, counter, start, 0)]
        parents: dict[tuple[str, int], _Transition | None] = {
            (start, 0): None}
        best: dict[tuple[str, int], tuple[int, int]] = {(start, 0): (0, 0)}
        closed: set[tuple[str, int]] = set()

        while queue:
            _, waits, detours, _, zone, turn = heapq.heappop(queue)
            if (zone, turn) in closed:
                continue
            closed.add((zone, turn))
            if zone == end:
                return self._rebuild(parents, (zone, turn))

            for transition, extra_wait, extra_detour in self._successors(
                    zone, turn):
                state = (transition.target, transition.arrival)
                if state in closed:
                    continue
                estimate = (transition.arrival
                            + self.heuristic[transition.target])
                if estimate > horizon:
                    continue
                cost = (waits + extra_wait, detours + extra_detour)
                if state in best and best[state] <= cost:
                    continue
                best[state] = cost
                parents[state] = transition
                counter += 1
                heapq.heappush(queue, (
                    estimate, cost[0], cost[1],
                    counter, transition.target, transition.arrival))

        raise NoPathError("no schedule found for a drone")

    def _successors(
        self, zone: str, turn: int
    ) -> list[tuple[_Transition, int, int]]:
        """Legal moves from ``zone`` at the end of ``turn``.

        Returns:
            ``(transition, wait_penalty, detour_penalty)`` triples.
        """
        moves: list[tuple[_Transition, int, int]] = []
        next_turn = turn + 1
        table = self.reservations

        # 1. Stay in place.
        if table.zone_has_room(zone, next_turn):
            penalty = 0 if zone == self.graph.start else 1
            moves.append((
                _Transition(zone, turn, zone, next_turn, None), penalty, 0))

        # 2. Move to a neighbour (one turn, or two for a restricted zone).
        for neighbour, connection in self.graph.neighbors(zone):
            if neighbour not in self.heuristic:
                continue  # dead end: the end zone cannot be reached
            if not table.link_has_room(connection, next_turn):
                continue
            arrival = turn + self.graph.move_cost(neighbour)
            if not table.zone_has_room(neighbour, arrival):
                continue
            target_type = self.graph.zones[neighbour].zone_type
            detour = 0 if target_type is ZoneType.PRIORITY else 1
            moves.append((
                _Transition(zone, turn, neighbour, arrival, connection),
                0, detour))
        return moves

    @staticmethod
    def _rebuild(
        parents: dict[tuple[str, int], _Transition | None],
        state: tuple[str, int],
    ) -> list[_Transition]:
        """Walk the parent links back from ``state`` to the start."""
        transitions: list[_Transition] = []
        transition = parents[state]
        while transition is not None:
            transitions.append(transition)
            transition = parents[(transition.source, transition.departure)]
        transitions.reverse()
        return transitions

    # ------------------------------------------------------------------
    # Reservation and output
    # ------------------------------------------------------------------

    def _reserve(self, transition: _Transition) -> None:
        """Write one transition in the reservation table.

        A connection is used during the departure turn only: for a
        restricted zone, it is freed on the turn the drone arrives
        (subject VII.3).
        """
        if transition.connection is not None:
            self.reservations.reserve_link(
                transition.connection, transition.departure + 1)
        self.reservations.reserve_zone(transition.target, transition.arrival)

    @staticmethod
    def _to_steps(transitions: list[_Transition]) -> list[Step]:
        """Convert the moving transitions into printable steps."""
        steps: list[Step] = []
        for transition in transitions:
            if transition.connection is None:
                continue  # waiting is not printed
            if transition.arrival - transition.departure > 1:
                steps.append(Step(
                    turn=transition.departure + 1,
                    label=f"{transition.source}-{transition.target}",
                    zone=transition.target,
                    in_transit=True,
                ))
            steps.append(Step(
                turn=transition.arrival,
                label=transition.target,
                zone=transition.target,
            ))
        return steps
