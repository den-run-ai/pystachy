class Suppress:
    def __enter__(self) -> "Suppress":
        return self
    def __exit__(self, et, ev, tb) -> bool:
        print("exit with", et.__name__ if et else None)
        return et is ValueError

with Suppress():
    raise ValueError("x")
try:
    with Suppress():
        raise KeyError("y")
except KeyError:
    print("KeyError escaped")
