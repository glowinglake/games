"""Error types shared by all gdrt modules."""


class GDError(Exception):
    """A GDScript run-time error: Godot would print it and abort the running function.

    gdsim lets it propagate to the test (strict mode), so a test fails on it.
    """


class GDAssertError(GDError):
    """A failed `assert()`."""


class GDParseError(Exception):
    """Raised by `str_to_var`, JSON helpers etc. when they must raise instead of returning an error code."""
