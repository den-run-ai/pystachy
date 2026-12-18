# A := in a for target that binds a name to itself (s := s) leaves the name its value, so its
# narrowed type holds after the loop, also where the loop never runs.
def read(s: str) -> str:
    return s


def run(s: str | None, values: list[int]) -> None:
    if s is None:
        return
    a = [0, 0]
    for a[0 if (s := s) else 1] in values:
        pass
    print(read(s), a)


run("ok", [1])
run("ok", [])
run(None, [2])
