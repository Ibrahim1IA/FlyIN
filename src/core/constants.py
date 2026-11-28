"""Project-wide constants: default metadata values and file keywords."""

# =========================================================
# DEFAULT METADATA VALUES
# =========================================================

DEFAULT_ZONE_TYPE: str = "normal"
DEFAULT_MAX_DRONES: int = 1
DEFAULT_MAX_LINK_CAPACITY: int = 1

# =========================================================
# MAP FILE KEYWORDS
# =========================================================

KEY_NB_DRONES: str = "nb_drones"
KEY_START_HUB: str = "start_hub"
KEY_END_HUB: str = "end_hub"
KEY_HUB: str = "hub"
KEY_CONNECTION: str = "connection"

ZONE_KEYWORDS: frozenset[str] = frozenset(
    {KEY_START_HUB, KEY_END_HUB, KEY_HUB}
)

# Metadata keys accepted inside the [...] block of each line kind.
META_ZONE_TYPE: str = "zone"
META_COLOR: str = "color"
META_MAX_DRONES: str = "max_drones"
META_MAX_LINK_CAPACITY: str = "max_link_capacity"

ZONE_METADATA_KEYS: frozenset[str] = frozenset(
    {META_ZONE_TYPE, META_COLOR, META_MAX_DRONES}
)
CONNECTION_METADATA_KEYS: frozenset[str] = frozenset(
    {META_MAX_LINK_CAPACITY}
)

COMMENT_CHAR: str = "#"
DRONE_PREFIX: str = "D"

# =========================================================
# SUBJECT BENCHMARKS (chapter VII.6), key: "<level>/<file stem>"
# =========================================================

SUBJECT_OPTIMUMS: dict[str, int] = {
    "easy/01_linear_path": 4,
    "easy/02_simple_fork": 4,
    "easy/03_basic_capacity": 4,
    "medium/01_dead_end_trap": 8,
    "medium/02_circular_loop": 10,
    "medium/03_priority_puzzle": 6,
    "hard/01_maze_nightmare": 13,
    "hard/02_capacity_hell": 16,
    "hard/03_ultimate_challenge": 26,
}
