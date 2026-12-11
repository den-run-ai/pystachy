# A mapping pattern takes every key's value before any subpattern runs, and makes **rest after them
# all: a value pattern's __eq__ that changes the subject leaves the values as they were taken, and
# **rest copies the subject as it is then, less each key (KeyError where one is gone, as in CPython)
class Loud:
    def __init__(self, name: str, log: list[str]) -> None:
        self.name = name
        self.log = log

    def __eq__(self, other: object) -> bool:
        self.log.append("eq " + self.name)
        return isinstance(other, Loud) and other.name == self.name


class Mutating:
    def __init__(self, target: dict[str, "Mutating"], log: list[str]) -> None:
        self.target = target
        self.log = log

    def __eq__(self, other: object) -> bool:
        self.log.append(f"eq with {len(self.target)} items")
        self.target.clear()
        return True


log: list[str] = []
a = Loud("a", log)
d: dict[str, Loud] = {"x": Loud("a", log), "y": Loud("b", log)}
match d:
    case {"x": v, "y": w, **rest} if v == a:
        print("matched", v.name, w.name, rest == {}, log)

events: list[str] = []
subject: dict[str, Mutating] = {}
subject["first"] = Mutating(subject, events)
subject["second"] = Mutating(subject, events)
subject["third"] = Mutating(subject, events)


class Probe:
    value: "Mutating"


probe = Probe()
probe.value = Mutating(subject, events)
try:
    match subject:
        case {"first": probe.value, "second": second, **others}:
            print("matched", len(others))
except KeyError as error:
    print("KeyError", error, len(subject), events)
events.clear()
subject["first"] = Mutating(subject, events)
subject["second"] = Mutating(subject, events)
match subject:
    case {"first": probe.value, "second": second}:
        print("matched without rest", second is not None, len(subject), events)
