"""Exception hierarchy of the Fly-in project.

Every error raised on purpose by the program derives from ``FlyInError``
so that the entry point can catch them all and print a clean message
instead of a traceback.
"""


class FlyInError(Exception):
    """Base class of every expected Fly-in error."""


class ParserError(FlyInError):
    """Raised when the map file is missing or syntactically invalid."""

    def __init__(self, message: str, line_number: int | None = None) -> None:
        """Build the error, optionally tagged with the faulty line.

        Args:
            message: Human readable cause of the error.
            line_number: 1-based number of the faulty line, if any.
        """
        self.line_number: int | None = line_number
        if line_number is not None:
            message = f"line {line_number}: {message}"
        super().__init__(message)


class NoPathError(FlyInError):
    """Raised when the end zone cannot be reached from the start zone."""


class ValidationError(FlyInError):
    """Raised when a simulation output breaks a movement rule."""
