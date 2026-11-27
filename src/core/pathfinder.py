from src.core.models import Zone, Connection
from typing import List, Dict


class PathFinder:
    def __init__(self, zones: Dict[str, Zone],
                 connexions: List[Connection]
                 ) -> None:
        self.zones = zones
        self.connections = self.connections

    def build_connected_zone(self) -> dict(str, List[str]):
        