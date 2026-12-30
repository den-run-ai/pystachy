# graphlib (CPython's module, adapted: lib/graphlib.py): TopologicalSorter of graphs given to the
# constructor (sets, lists, tuples, generators and empty dicts of predecessors) or built with add(),
# with nodes of ints, strs and tuples; prepare(), get_ready(), done(), is_active() and bool(), static
# order, CycleError's message, base and cycle, and the ValueError and TypeError of misuse, with
# CPython's messages
import graphlib
from graphlib import CycleError, TopologicalSorter


def groups(ts):
    ts.prepare()
    out: list[tuple[int, ...]] = []
    while ts.is_active():
        nodes = ts.get_ready()
        for node in nodes:
            ts.done(node)
        out.append(tuple(sorted(nodes)))
    return out


print(groups(TopologicalSorter({2: {11}, 9: {11, 8}, 10: {11, 3}, 11: {7, 5}, 8: {7, 3}})))
print(groups(TopologicalSorter({x: {x + 1} for x in range(10)})))
print(groups(TopologicalSorter({2: {3}, 3: {4}, 4: {5}, 5: {1}, 11: {12}, 12: {13}, 13: {14}, 14: {15}})))
print(groups(TopologicalSorter({0: [1, 2], 1: [3], 2: [5, 6], 3: [4], 4: [9], 5: [3], 6: [7], 7: [8], 8: [4], 9: []})))
print(groups(TopologicalSorter({0: (1, 2), 1: (), 2: (3,), 3: (), 4: (5,), 5: (6,), 6: ()})))
print(groups(TopologicalSorter({1: [2], 3: [4], 0: [2, 4, 4, 4, 4, 4]})))
nodeps: dict[int, set[int]] = {1: set(), 3: set(), 5: set()}
print(groups(TopologicalSorter(nodeps)))
empty: dict[int, list[int]] = {}
print(groups(TopologicalSorter(empty)), list(TopologicalSorter(empty).static_order()))
print(list(TopologicalSorter({0: (2 * x + 1 for x in range(5))}).static_order()))
nodict: dict[int, dict[int, int]] = {1: {}, 2: {1: 0}}
print(list(TopologicalSorter(nodict).static_order()))

# static_order() of a sorter built with add(): the same node and predecessor more than once
ts = TopologicalSorter()
ts.add(1, 2)
ts.add(1, 2)
ts.add(1, 2)
print([*ts.static_order()])
ts = TopologicalSorter()
for n in (2, 3, 4, 5):
    ts.add(1, n)
print([*ts.static_order()], [*TopologicalSorter({1: {2, 3, 4, 5}}).static_order()])
ts = TopologicalSorter()
ts.add("blech", "bluch", "hola")
ts.add("abcd", "blech", "bluch", "a", "b")
ts.add("a", "a string", "something", "b")
ts.add("bluch", "hola", "abcde", "a", "b")
print(list(ts.static_order()))
ts = TopologicalSorter()
ts.add((1, "x"), (0, "y"))
ts.add((2, "z"))
print(list(ts.static_order()))

# done() and get_ready(), step by step
ts = TopologicalSorter()
ts.add(1, 2, 3, 4)
ts.add(2, 3)
ts.prepare()
print(ts.get_ready(), ts.get_ready(), bool(ts), ts.is_active())
ts.done(3)
print(ts.get_ready(), ts.get_ready())
ts.done(4, 2)
print(ts.get_ready(), ts.get_ready(), bool(ts))
ts.done(1)
print(ts.get_ready(), ts.is_active(), bool(ts))


def cycle(graph: dict[int, set[int]]) -> None:
    ts = TopologicalSorter()
    for node, dependson in graph.items():
        for d in dependson:
            ts.add(node, d)
    try:
        ts.prepare()
    except CycleError as e:
        # (e.args, which holds the message and the cycle, is not supported: str() and repr() show it)
        print(str(e), repr(e), isinstance(e, ValueError))
        # get_ready() still gives the nodes that the cycle does not hold back
        print(ts.get_ready())


cycle({1: {1}})
cycle({1: {2}, 2: {1}})
cycle({1: {2}, 2: {3}, 3: {1}})
cycle({1: {2}, 2: {3}, 3: {1}, 5: {4}, 4: {6}})
cycle({1: {2}, 2: {1}, 3: {4}, 4: {5}, 6: {7}, 7: {6}})
cycle({1: {2}, 2: {3}, 3: {2, 4}, 4: {5}})
print(issubclass(CycleError, ValueError), CycleError.__name__, graphlib.__all__)
try:
    list(TopologicalSorter({1: [2], 2: [1]}).static_order())
except CycleError as e:
    print("static_order:", e)

# misuse: calls before prepare(), prepare() twice, add() after it and done() of a wrong node
ts = TopologicalSorter()
for call in ("get_ready", "done", "is_active", "bool"):
    try:
        if call == "get_ready":
            ts.get_ready()
        elif call == "done":
            ts.done(3)
        elif call == "is_active":
            ts.is_active()
        else:
            bool(ts)
    except ValueError as e:
        print(call, e)
ts.add(1, 2, 3, 4)
ts.add(2, 3, 4)
ts.prepare()
try:
    ts.prepare()
except ValueError as e:
    print(e)
try:
    ts.add(5)
except ValueError as e:
    print(e)
print(ts.get_ready())
for bad in (2, 24, 3, 3):
    try:
        ts.done(bad)
        print("done", bad)
    except ValueError as e:
        print(e)
try:
    TopologicalSorter().add([1], 2)
except TypeError as e:
    print("TypeError", e)
