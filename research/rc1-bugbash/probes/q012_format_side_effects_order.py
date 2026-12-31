log: list[str] = []

class R:
    def __init__(self, n: int) -> None:
        self.n = n
    def __str__(self) -> str:
        log.append(f"str{self.n}")
        return f"S{self.n}"
    def __repr__(self) -> str:
        log.append(f"repr{self.n}")
        return f"R{self.n}"

tmpl = "{1!r} {0} {1}"
print(tmpl.format(R(0), R(1)), log)
