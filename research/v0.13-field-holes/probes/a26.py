class Existing:
    def __init__(self) -> None:
        self.items: list[int] = []


def get(e: Existing) -> Existing:
    print("get")
    return e


e = Existing()
get(e).items.append(1)
print(e.items)
