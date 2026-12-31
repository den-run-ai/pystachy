log: list[str] = []

class CM:
    def __enter__(self) -> "CM":
        return self
    def __exit__(self, et, ev, tb) -> bool:
        log.append(f"{et.__name__ if et else None}:{ev}")
        return False

for i in range(2):
    try:
        with CM():
            if i:
                raise ValueError(f"v{i}")
    except ValueError:
        pass
print(log)
