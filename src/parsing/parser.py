from src.core.models import Zone, Connection
from typing import Dict
from src.core.constants import (
    DEFAULT_ZONE,
    DEFAULT_ZONE_COLOR,
    DEFAULT_MAX_DRONE,
    DEFAULT_MAX_LINK_CAPACITY
)
class ParserError(Exception):
    pass


class MapParser:
    def __init__(self, file_path: str) -> None:
        self.file_path: str = file_path
        self.nb_drone: int = 0
        self.start_zone: Zone | None = None
        self.end_zone: Zone | None = None
        self.zones: dict[str | Zone] = {}
        self.connections: list[Connection] = []


    def parse_map(self) -> None:
        try:
            with open(self.file_path, "r") as file:
                for i, line in enumerate(file):
                    line = line.strip()
                    if not line or line.startswith('#'):
                        continue

                    if ":" not in line:
                        raise ParserError(f"Invalid format on line {i}.")

                    if line.startswith("nb_drones:"):
                        self.nb_drone = self.get_nbr_drone(line)
                    elif (
                        line.startswith("start_hub:")
                        or line.startswith("end_hub:")
                        or line.startswith("hub:")
                    ):
                        zone: Zone = self.get_zone(line)
                        if line.startswith("start_hub:"):
                            if self.start_zone is not None:
                                raise ParserError("Duplicate start_hub definition.")
                            self.start_zone = zone
                        elif line.startswith("end_hub:"):
                            if self.end_zone is not None:
                                raise ParserError("Duplicate end_hub definition.")
                            self.end_zone = zone
                        self.zones[zone.name] = zone

                    elif line.startswith("connection:"):
                        connection: Connection = self.get_connection(line)
                        self.connections.append(connection)
                    else:
                        raise ParserError(f"Parsing error: line {i}")
        except FileNotFoundError:
            raise ParserError(f"File '{self.file_path}' was not found.")


    def get_nbr_drone(self, line: str) -> int:
        if self.nb_drone > 0:
            raise ParserError("Definition of the number of drones duplication")
        _, nbr = line.split(":", 1)
        nbr = nbr.strip()
        try:
            nbr_drone = int(nbr)
            if nbr_drone <= 0:
                raise ParserError(f"Number of drone must be greater than 0: {nbr_drone}")
            return nbr_drone 
        except ValueError:
            raise ParserError(f"Number of drone must be an integer")
    
    def get_zone(self, line: str) -> Zone:
        hub_type, data = line.split(":", 1)
        data = data.strip()
        metadata: {str, str | int} = {}
        
        if '[' in data:
            coordinate, extra = data.split("[", 1)
            metadata = extra.replace(']', '')
            metadata = self.get_metadata(metadata)
        else:
            coordinate = data

        try:
            coordinate_args = coordinate.split()
            if len(coordinate_args) != 3:
                raise ParserError(f"something wrong with coordinate args for parsing at {hub_type}")
            name, x, y = coordinate_args

            # DUPLICATE NAME
            if name in self.zones:
                raise ParserError(f"{name} name is duplicated.")

            # DUPLICATE COORDS
            for zone in self.zones.values():
                if zone.x == x and zone.y == y:
                    raise ParserError("Duplicated coordinates "
                                         f"({x}, {y}).")
            zone_type = str(metadata.get("zone", DEFAULT_ZONE))
            color = str(metadata.get("color", DEFAULT_ZONE_COLOR))
            max_drones = int(metadata.get("max_drones", DEFAULT_MAX_DRONE))
            if max_drones < 1:
                raise ParserError(
                    f"Zone '{name}' must allow at least 1 drone.")
            zone = Zone(name, x, y, zone_type, color, max_drones)
            return zone

        except ValueError:
            raise ParserError(f"Invalid coordinates in {hub_type} '{name}'.")

    def get_connection(self, line: str) -> Connection:
        _, data = line.split(":", 1)
        data = data.strip()
        metadata: {str, str | int} = {}
        
        if '[' in data:
            connection_data, extra = data.split("[", 1)
            metadata = extra.replace(']', '')
            metadata = self.get_metadata(metadata)
        else:
            connection_data = data
        # SELF CONNECTION
        connection_args = connection_data.split('-')
        if len(connection_args) != 2:
            raise ParserError("Each connection must have "
                                 "exactly two zones.")
        zone_a, zone_b = connection_args
        zone_a = zone_a.strip()
        zone_b = zone_b.strip()
        if zone_a == zone_b:
            raise ParserError("Self-connections "
                                 f"not allowed: '{zone_a}'.")

        # UNKNOWN ZONES
        if zone_a not in self.zones:
            raise ParserError(f"Unknown zone '{zone_a}'.")
        if zone_b not in self.zones:
            raise ParserError(f"Unknown zone '{zone_b}'.")

        # DUPLICATE CONNECTIONS
        connection_check = sorted([zone_a, zone_b])

        for connection in self.connections:
            existing_connection = sorted([
                connection.zone_a,
                connection.zone_b
            ])
            if existing_connection == connection_check:
                raise ParserError(
                    f"Duplicate connection '{zone_a}-{zone_b}'.")
        max_link_capacity = int(metadata.get("max_link_capacity",
                                                  DEFAULT_MAX_LINK_CAPACITY))
        if max_link_capacity <= 0:
            raise ParserError("max_link_capacity must be a "
                                 "positive integer")
        connection = Connection(zone_a, zone_b, max_link_capacity)
        return connection



    def get_metadata(self, data: str) -> dict[str, str | int]:
        """
        Get Metadata from the map file
        """
        listed_metadata = data.split()
        metadata: Dict[str, str | int] = {}
        try:
            for element in listed_metadata:
                key, value = element.split('=')
                metadata[key] = value
            return metadata
        except Exception:
            raise ParserError("Metadata parsing error")
    def is_required_elements_present(self) -> None:
        """
        Check if all the mandatory keys are present and uncommented
        From the txt file (map)
        """
        if self.nb_drones <= 0:
            raise ParserError("Missing nb_drones in the map file.")
        if not self.start_zone:
            raise ParserError("Missing start_hub in the map file.")
        if not self.end_zone:
            raise ParserError("Missing end_hub in the map file.")