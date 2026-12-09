# A defaultdict of tuple[int, str | None] keys takes a dict of its own type (with the hashes
# that it stores) and a dict of tuple[int, str] keys (key by key): update(), |= and |
from collections import defaultdict


def tuple_optional_keys() -> None:
    same: dict[tuple[int, str | None], int] = {(1, None): 1}
    narrower: dict[tuple[int, str], int] = {(2, "b"): 2}
    dd: defaultdict[tuple[int, str | None], int] = defaultdict(int)
    dd.update(same)
    dd.update(narrower)
    dd |= same
    dd |= narrower
    print(sorted(dd.items(), key=str), dd[(3, None)], len(dd | same), len(dd | narrower), len(same | dd))


tuple_optional_keys()
