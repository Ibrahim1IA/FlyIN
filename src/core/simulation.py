from typing import List, Dict, Tuple
from src.parsing.parser import MapParser
from models import Zone, Connection, Drone
class Simulation:

    def __init__(self, parser: MapParser) -> None:
        self.parser = parser
        self.zones: Zone = parser.zones
        self.start_zone: Zone = parser.start_zone
        self.end_zone: Zone = parser.end_zone
        self.connections: List[Connection] = parser.connections
        self.drones: List[Drone] = []
        self.current_turn: int = 0
        self.occupied_zones = Dict[str, List[Drone]] = {}
        self.occupied_links = Dict[Tuple[str, str], List[Drone]] = {}
        self.nbr_drones = parser.nb_drone

        self.pathFinding

    def drone_initialization(self):
        for i in range(self.nbr_drones):
            id: str = "DRONE"+ str(i+1)
            drone: Drone = Drone(id, self.start_zone, self.end_zone)
            self.drones.append(drone)
        return self.drones
    
    def available_link(self, current_zone: str,
                       next_zone:str) -> bool:
        if current_zone < next_zone:
            link: Tuple[str, str] = (current_zone, next_zone)
        else:
            link: Tuple[str, str] = (next_zone, current_zone)

        for connection in self.connections:
            connection_link = Tuple(
                sorted([connection.zone_a, connection.zone_b])
            )
            if connection_link == link:
                drones_in_link = self.occupied_links.get(link, [])
                if len(drones_in_link) >= connection.max_link_capacity:
                    return False
        return True

    def can_move_to_zone(self, next_zone: str) -> bool:
        """
        Check if the zone is occupied at max capacity,
        If its possible for the drone to move
        """
        assert self.end_zone is not None
        zone_object = self.zones[next_zone]
        drones_in_zone = self.occupied_zones.get(next_zone, [])

        if next_zone != self.end_zone.name:
            if len(drones_in_zone) >= zone_object.max_drones:
                return False
        return True
    
    def waiting_checks(self, drone: Drone)-> bool:
        """Checks if the drone must wait a turn"""
        if drone.waiting_turns > 0:
            drone.waiting_turns -= 1
            return True
        return False

    def move_drone(self, drone: Drone, next_zone: str) -> None:

        # Free previous occupied zone
        if drone.current_zone in self.occupied_zones:
            self.occupied_zones[drone.current_zone].remove(drone)
            if not self.occupied_zones[drone.current_zone]:
                self.occupied_zones.pop(drone.current_zone)

        # Occupy the connection link
        if drone.current_zone < next_zone:
            link: Tuple[str, str] = (drone.current_zone, next_zone)
        else:
            link: Tuple[str, str] = (next_zone, drone.current_zone)

        if link not in self.occupied_links:
            self.occupied_links[link] = []
        self.occupied_links[link].append(drone)

        drone.current_zone = next_zone
        if next_zone == self.end_zone.name:
            drone.delivered = True

        else:
            if next_zone not in self.occupied_zones:
                self.occupied_zones[next_zone] = []
            self.occupied_zones[next_zone].append(drone)

        # Free previous connection link
        self.occupied_links[link].remove(drone)
        if not self.occupied_links[link]:
            self.occupied_links.pop(link)

    def simulate (self) -> Dict[int, List[str]]:
        sim_result = Dict[int, List[str]]
        while not all(drone.delivered for drone in self.drones):
            self.current_turn += 1
            current_turn_moves: List[str] = []
            for drone in self.drones:
                if drone.delivered:
                    continue
                if drone.current_zone == self.end_zone.name:
                    drone.delivered = True
                # A revoir
                drone.path = self.pathfinder.dijkstra_shortest_path(
                    drone.current_zone,
                    self.end_zone.name,
                    self.occupied_zones
                )
                next_zone: str = drone.path[1]

                if self.waiting_checks(drone):
                    continue

                # Check if the zone is occupied
                # And the connection link available
                if not self.can_move_to_zone(next_zone):
                    continue
                if not self.available_link(drone.current_zone, next_zone):
                    continue
                zone: Zone = self.zones[next_zone]
                if zone.zone_type == "restricted":
                    drone.waiting_turns = 1
                self.move_drone(drone, next_zone)
                current_turn_moves.append(f"{drone.drone_id}-{next_zone}")
            
            if current_turn_moves:
                sim_result[self.current_turn] = current_turn_moves
        return sim_result