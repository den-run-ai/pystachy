class Target:
    pass


class Proxy:
    @property
    def __class__(self) -> type[Target]:
        print("class lookup")
        return Target


def check(p: Proxy) -> None:
    match p:
        case Target():
            print("matched")
        case _:
            print("missed")


check(Proxy())
