from __future__ import annotations
# =========================================================
# DEFAULT VALUES
# =========================================================

DEFAULT_ZONE: str = "normal"
DEFAULT_ZONE_COLOR: str = "white"
DEFAULT_MAX_LINK_CAPACITY: int = 1
DEFAULT_MAX_DRONE: int = 1


# =========================================================
# ZONE TYPES
# =========================================================

ZONE_NORMAL: str = "normal"
ZONE_RESTRICTED: str = "restricted"
ZONE_PRIORITY: str = "priority"
ZONE_BLOCKED: str = "blocked"

# =========================================================
# MOVEMENT COSTS
# =========================================================

MOVEMENT_COSTS: dict[str, int] = {
    ZONE_NORMAL: 1,
    ZONE_PRIORITY: 1,
    ZONE_RESTRICTED: 2,
    ZONE_BLOCKED: -1,
    DEFAULT_ZONE: 1
}