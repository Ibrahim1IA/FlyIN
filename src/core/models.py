from src.core.constants import (
    DEFAULT_ZONE,
    DEFAULT_ZONE_COLOR,
    DEFAULT_MAX_DRONE,
    DEFAULT_MAX_LINK_CAPACITY

)


class Zone:
    """
    Representation of a zone whith name and type after parsing
    """
    def __init__(
        self, name : str, x : int, y : int,
        zone_type : str = DEFAULT_ZONE,
        color : str = DEFAULT_ZONE_COLOR,
        max_drone : int = DEFAULT_MAX_DRONE
        ) -> None:
        self.name = name
        self.x = x
        self.y = y
        self.zone_type = zone_type
        self.color= color
        self.max_drone = max_drone

class Connection:
    def __init__(self, zone_A : str, zone_B : str,
                 max_link_capacity = DEFAULT_MAX_LINK_CAPACITY) -> None:
        self.zone_a = zone_A
        self.zone_b = zone_B
        self.max_link_capacity = max_link_capacity


class Drone:
    def __init__(self, zone_id: int, start_zone:str, end_zone:str) -> None:
        self.zone_id = zone_id
        self.start_zone = start_zone
        self.end_zone = end_zone
        self.current_zone = start_zone
        self.path: list[str] = []
        self.waiting_turns: int = 0
        self.delivered : bool = 0
