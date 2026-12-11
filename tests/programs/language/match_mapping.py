# Mapping patterns of dict subjects: keys of the dict's key type tested in turn, every value taken
# and **rest made (a new dict of the other items) before any subpattern runs; a key of another
# type matches nothing, and no list matches a mapping pattern
from dataclasses import dataclass


def lookup(value: dict[str, int]) -> int:
    match value:
        case None:
            return 0
        case {"a": number}:
            return number
    return -1


print(lookup({"a": 1}), lookup({"b": 2}))


def kind(d: dict[str, int]) -> str:
    match d:
        case {"a": 1, "b": b}:
            return f"a1 b={b}"
        case {"a": a, **rest}:
            return f"a={a} rest={rest}"
        case {"z": 0 | 1 as z}:
            return f"z={z}"
        case {}:
            return f"other {len(d)}"
    return "none"


for d in [{"a": 1, "b": 2}, {"a": 1}, {"a": 3, "c": 4, "d": 5}, {"z": 1}, {"z": 2}, {}, {"b": 1}]:
    print(kind(d))


def nested(d: dict[str, list[int]]) -> str:
    match d:
        case {"xs": [first, *others]}:
            return f"first={first} others={others}"
        case {"xs": []}:
            return "empty"
    return "missing"


print(nested({"xs": [1, 2, 3]}), nested({"xs": []}), nested({"ys": [1]}))


def int_keys(d: dict[int, str]) -> str:
    match d:
        case {0: "zero", -1: m}:
            return "both " + m
        case {0: z}:
            return "zero " + z
    return "no"


print(int_keys({0: "zero", -1: "minus"}), int_keys({0: "x"}), int_keys({1: "y"}))


def other_key_types(d: dict[str, int]) -> str:
    match d:
        case {1: x}:
            return "int key"
        case {None: x}:
            return "none key"
        case {b"a": x}:
            return "bytes key"
        case {"a": x}:
            return f"str key {x}"
    return "no"


print(other_key_types({"a": 5}))


def not_a_mapping(v: list[int]) -> str:
    match v:
        case {"a": x}:
            return "map"
        case [*_]:
            return "seq"
    return "no"


print(not_a_mapping([1]))


def rest_only(d: dict[str, float]) -> dict[str, float]:
    match d:
        case {**everything}:
            everything["new"] = 1.0
            return everything
    return {}


src = {"p": 1.5}
out = rest_only(src)
print(out, src, out is src)


@dataclass
class P:
    x: int
    y: int


def where(d: dict[str, P]) -> str:
    match d:
        case {"origin": P(0, 0), "to": P(x=x, y=y)}:
            return f"from origin to {x},{y}"
        case {"to": P(x, 0)}:
            return f"on x axis {x}"
    return "elsewhere"


print(where({"origin": P(0, 0), "to": P(3, 4)}), where({"to": P(5, 0)}), where({"to": P(1, 1)}))


def optional_values(d: dict[str, int | None]) -> str:
    match d:
        case {"v": None}:
            return "none"
        case {"v": v}:
            return f"value {v}"
    return "missing"


print(optional_values({"v": None}), optional_values({"v": 7}), optional_values({}))


def nested_maps(d: dict[str, dict[str, int]]) -> str:
    match d:
        case {"inner": {"k": k, **more}, **outer}:
            return f"k={k} more={more} outer={outer}"
    return "no"


print(nested_maps({"inner": {"k": 1, "m": 2}, "o": {}}), nested_maps({"inner": {}}))


def guarded(d: dict[str, int]) -> str:
    match d:
        case {"n": n} if n > 10:
            return "big"
        case {"n": n}:
            return f"small {n}"
    return "none"


print(guarded({"n": 11}), guarded({"n": 3}), guarded({}))
