# Exceptions a protocol method raises reach the caller's matching handler; one class handles its own
from typing import Protocol


class Parser(Protocol):
    def parse(self, s: str) -> int: ...


class Strict:
    def parse(self, s: str) -> int:
        return int(s)


class Lenient:
    def parse(self, s: str) -> int:
        try:
            return int(s)
        except ValueError:
            return -1


class Picky:
    def parse(self, s: str) -> int:
        if s == "":
            raise KeyError("empty")
        return len(s)


def safe(p: Parser, s: str) -> str:
    try:
        return str(p.parse(s))
    except ValueError as e:
        return "VE:" + str(e)[:10]
    except KeyError as e:
        return "KE:" + str(e)
    finally:
        pass


ps: list[Parser] = [Strict(), Lenient(), Picky()]
print([safe(p, s) for p in ps for s in ["12", "x", ""]])
