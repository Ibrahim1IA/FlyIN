"""Parser of the Fly-in map file format.

Format reminder::

    nb_drones: 5
    start_hub: hub 0 0 [color=green]
    hub: roof1 3 4 [zone=restricted color=red max_drones=2]
    end_hub: goal 10 10
    connection: hub-roof1 [max_link_capacity=2]

Every error stops the parsing with a ``ParserError`` that gives the line
number and the cause.
"""

from src.core.constants import (
    COMMENT_CHAR,
    CONNECTION_METADATA_KEYS,
    DEFAULT_MAX_DRONES,
    DEFAULT_MAX_LINK_CAPACITY,
    DEFAULT_ZONE_TYPE,
    KEY_CONNECTION,
    KEY_END_HUB,
    KEY_NB_DRONES,
    KEY_START_HUB,
    META_COLOR,
    META_MAX_DRONES,
    META_MAX_LINK_CAPACITY,
    META_ZONE_TYPE,
    ZONE_KEYWORDS,
    ZONE_METADATA_KEYS,
)
from src.core.errors import ParserError
from src.core.models import Connection, MapData, Zone, ZoneType


class MapParser:
    """Read a map file and build a validated ``MapData``.

    Usage::

        map_data = MapParser("maps/easy/01_linear_path.txt").parse_map()
    """

    def __init__(self, file_path: str) -> None:
        """Prepare a parser for ``file_path`` (nothing is read yet).

        Args:
            file_path: Path of the map file.
        """
        self.file_path: str = file_path
        self.nb_drones: int | None = None
        self.start_name: str | None = None
        self.end_name: str | None = None
        self.zones: dict[str, Zone] = {}
        self.connections: list[Connection] = []
        self._connection_keys: set[tuple[str, str]] = set()

    # ------------------------------------------------------------------
    # Entry point
    # ------------------------------------------------------------------

    def parse_map(self) -> MapData:
        """Parse the whole file.

        Returns:
            The validated map.

        Raises:
            ParserError: If the file cannot be read or is invalid.
        """
        for line_number, line in self._read_lines():
            self._parse_line(line, line_number)
        return self._build_map_data()

    def _read_lines(self) -> list[tuple[int, str]]:
        """Return the meaningful lines with their 1-based line number.

        Comments (from ``#`` to the end of the line) and blank lines are
        dropped.
        """
        try:
            with open(self.file_path, "r", encoding="utf-8") as file:
                raw_lines = file.readlines()
        except FileNotFoundError:
            raise ParserError(f"file '{self.file_path}' was not found")
        except IsADirectoryError:
            raise ParserError(f"'{self.file_path}' is a directory")
        except PermissionError:
            raise ParserError(f"permission denied on '{self.file_path}'")
        except UnicodeDecodeError:
            raise ParserError(f"'{self.file_path}' is not a UTF-8 text file")
        except OSError as error:
            raise ParserError(f"cannot read '{self.file_path}': {error}")

        lines: list[tuple[int, str]] = []
        for index, raw_line in enumerate(raw_lines, start=1):
            line = raw_line.split(COMMENT_CHAR, 1)[0].strip()
            if line:
                lines.append((index, line))
        return lines

    # ------------------------------------------------------------------
    # Line dispatch
    # ------------------------------------------------------------------

    def _parse_line(self, line: str, line_number: int) -> None:
        """Dispatch one meaningful line to the matching handler."""
        if ":" not in line:
            raise ParserError(
                f"expected '<keyword>: <value>', got '{line}'", line_number)
        keyword, value = line.split(":", 1)
        keyword = keyword.strip()
        value = value.strip()

        if self.nb_drones is None and keyword != KEY_NB_DRONES:
            raise ParserError(
                f"the first line must define '{KEY_NB_DRONES}: <number>'",
                line_number)

        if keyword == KEY_NB_DRONES:
            self._parse_nb_drones(value, line_number)
        elif keyword in ZONE_KEYWORDS:
            self._add_zone(keyword, value, line_number)
        elif keyword == KEY_CONNECTION:
            self._add_connection(value, line_number)
        else:
            raise ParserError(f"unknown keyword '{keyword}'", line_number)

    # ------------------------------------------------------------------
    # nb_drones
    # ------------------------------------------------------------------

    def _parse_nb_drones(self, value: str, line_number: int) -> None:
        """Handle ``nb_drones: <positive_integer>``."""
        if self.nb_drones is not None:
            raise ParserError(
                f"'{KEY_NB_DRONES}' is defined more than once", line_number)
        self.nb_drones = self._parse_positive_int(
            value, KEY_NB_DRONES, line_number)

    # ------------------------------------------------------------------
    # Zones
    # ------------------------------------------------------------------

    def _add_zone(self, keyword: str, value: str, line_number: int) -> None:
        """Handle ``start_hub:``, ``end_hub:`` and ``hub:`` lines."""
        body, metadata = self._split_metadata(
            value, ZONE_METADATA_KEYS, line_number)
        fields = body.split()
        if len(fields) != 3:
            raise ParserError(
                f"'{keyword}' expects '<name> <x> <y> [metadata]', "
                f"got '{value}'", line_number)
        name, raw_x, raw_y = fields

        self._check_zone_name(name, line_number)
        if name in self.zones:
            raise ParserError(f"zone '{name}' is defined twice", line_number)
        x = self._parse_int(raw_x, "x coordinate", line_number)
        y = self._parse_int(raw_y, "y coordinate", line_number)

        raw_type = metadata.get(META_ZONE_TYPE, DEFAULT_ZONE_TYPE)
        try:
            zone_type = ZoneType(raw_type)
        except ValueError:
            allowed = ", ".join(zone.value for zone in ZoneType)
            raise ParserError(
                f"invalid zone type '{raw_type}' (allowed: {allowed})",
                line_number)

        is_start = keyword == KEY_START_HUB
        is_end = keyword == KEY_END_HUB
        max_drones = DEFAULT_MAX_DRONES
        # max_drones is ignored on the start and end zones (subject VII.4).
        if META_MAX_DRONES in metadata and not (is_start or is_end):
            max_drones = self._parse_positive_int(
                metadata[META_MAX_DRONES], META_MAX_DRONES, line_number)

        if is_start:
            if self.start_name is not None:
                raise ParserError(
                    f"'{KEY_START_HUB}' is defined more than once",
                    line_number)
            self.start_name = name
        if is_end:
            if self.end_name is not None:
                raise ParserError(
                    f"'{KEY_END_HUB}' is defined more than once",
                    line_number)
            self.end_name = name

        self.zones[name] = Zone(
            name=name,
            x=x,
            y=y,
            zone_type=zone_type,
            color=metadata.get(META_COLOR),
            max_drones=max_drones,
            is_start=is_start,
            is_end=is_end,
        )

    @staticmethod
    def _check_zone_name(name: str, line_number: int) -> None:
        """Zone names may contain anything but dashes and spaces."""
        if "-" in name:
            raise ParserError(
                f"zone name '{name}' must not contain a dash", line_number)
        if "[" in name or "]" in name:
            raise ParserError(
                f"zone name '{name}' must not contain brackets", line_number)

    # ------------------------------------------------------------------
    # Connections
    # ------------------------------------------------------------------

    def _add_connection(self, value: str, line_number: int) -> None:
        """Handle ``connection: <zone1>-<zone2> [max_link_capacity=N]``."""
        body, metadata = self._split_metadata(
            value, CONNECTION_METADATA_KEYS, line_number)
        fields = body.split()
        if len(fields) != 1 or fields[0].count("-") != 1:
            raise ParserError(
                f"'{KEY_CONNECTION}' expects '<zone1>-<zone2> [metadata]', "
                f"got '{value}'", line_number)
        zone_a, zone_b = fields[0].split("-")
        if not zone_a or not zone_b:
            raise ParserError(
                f"missing zone name in connection '{fields[0]}'", line_number)
        for zone_name in (zone_a, zone_b):
            if zone_name not in self.zones:
                raise ParserError(
                    f"connection uses undefined zone '{zone_name}'",
                    line_number)
        if zone_a == zone_b:
            raise ParserError(
                f"zone '{zone_a}' cannot be connected to itself", line_number)

        capacity = DEFAULT_MAX_LINK_CAPACITY
        if META_MAX_LINK_CAPACITY in metadata:
            capacity = self._parse_positive_int(
                metadata[META_MAX_LINK_CAPACITY], META_MAX_LINK_CAPACITY,
                line_number)

        connection = Connection(zone_a, zone_b, capacity)
        if connection.key in self._connection_keys:
            raise ParserError(
                f"duplicate connection '{connection.name}'", line_number)
        self._connection_keys.add(connection.key)
        self.connections.append(connection)

    # ------------------------------------------------------------------
    # Metadata and value helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _split_metadata(
        value: str, allowed_keys: frozenset[str], line_number: int
    ) -> tuple[str, dict[str, str]]:
        """Split ``value`` into its main part and its ``[...]`` metadata.

        Args:
            value: Text after the ``keyword:`` prefix.
            allowed_keys: Metadata keys accepted for this kind of line.
            line_number: Line number used in error messages.

        Returns:
            The text before the brackets and the metadata dictionary.

        Raises:
            ParserError: If the brackets or the ``key=value`` pairs are
                malformed, a key is unknown or repeated.
        """
        if "[" not in value and "]" not in value:
            return value, {}
        if value.count("[") != value.count("]"):
            raise ParserError(
                "unbalanced brackets in the metadata block", line_number)
        if value.count("[") != 1:
            raise ParserError(
                "metadata must be a single '[...]' block", line_number)
        if not value.endswith("]"):
            raise ParserError(
                "nothing may follow the metadata block", line_number)
        body, block = value[:-1].split("[", 1)

        metadata: dict[str, str] = {}
        for item in block.split():
            key, sep, item_value = item.partition("=")
            if not sep or not key or not item_value or "=" in item_value:
                raise ParserError(
                    f"invalid metadata '{item}', expected 'key=value'",
                    line_number)
            if key not in allowed_keys:
                allowed = ", ".join(sorted(allowed_keys))
                raise ParserError(
                    f"unknown metadata key '{key}' (allowed: {allowed})",
                    line_number)
            if key in metadata:
                raise ParserError(
                    f"metadata key '{key}' is repeated", line_number)
            metadata[key] = item_value
        return body.strip(), metadata

    @staticmethod
    def _parse_int(raw: str, what: str, line_number: int) -> int:
        """Convert ``raw`` to an int or raise a ``ParserError``."""
        try:
            return int(raw)
        except ValueError:
            raise ParserError(
                f"{what} must be an integer, got '{raw}'", line_number)

    @classmethod
    def _parse_positive_int(cls, raw: str, what: str, line_number: int) -> int:
        """Convert ``raw`` to a strictly positive int."""
        number = cls._parse_int(raw, what, line_number)
        if number <= 0:
            raise ParserError(
                f"{what} must be a positive integer, got {number}",
                line_number)
        return number

    # ------------------------------------------------------------------
    # Final checks
    # ------------------------------------------------------------------

    def _build_map_data(self) -> MapData:
        """Check that the mandatory elements exist and build the map."""
        if self.nb_drones is None:
            raise ParserError(f"missing '{KEY_NB_DRONES}' definition")
        if self.start_name is None:
            raise ParserError(f"missing '{KEY_START_HUB}' zone")
        if self.end_name is None:
            raise ParserError(f"missing '{KEY_END_HUB}' zone")
        return MapData(
            nb_drones=self.nb_drones,
            zones=self.zones,
            connections=self.connections,
            start_name=self.start_name,
            end_name=self.end_name,
        )


__all__ = ["MapParser", "ParserError"]
