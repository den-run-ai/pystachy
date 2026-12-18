# An item of a module global that a function binds too types no field from the global's
# annotation: the field's first compiled store types it.
COUNTS: dict[str, int] = {"a": 1}


def reset() -> None:
    global COUNTS
    COUNTS = {}


class Box:
    def __init__(self) -> None:
        self.label = "box"
        self.count = COUNTS["a"]


print(Box().count)
