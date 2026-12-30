# Documented deviation: a generator expression over d.keys(), d.values() or d.items(), or over
# enumerate(), zip() or reversed() of a set or a dict, takes the size the loop checks when the
# generator first runs, not where it is made: a change of size in between raises nothing. CPython
# raises "RuntimeError: dictionary changed size during iteration" ("Set changed size" for a set)
# at the first item. (Over a set or a dict itself: tests/programs/generators/genexp_first_size.py.)
def run(label: str, f) -> None:
    try:
        print(label, f())
    except RuntimeError as e:
        print(label, "RuntimeError:", e)


def keys_view() -> list[int]:
    d = {1: "a", 2: "b"}
    g = (k for k in d.keys())
    d.clear()
    return list(g)


def enum_set() -> list[int]:
    s = {1, 2}
    g = (i for i, x in enumerate(s))
    s.clear()
    return list(g)


run("keys_view", keys_view)
run("enum_set", enum_set)
