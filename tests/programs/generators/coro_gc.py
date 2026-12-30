# Suspended coroutines keep what their frames hold: the collector scans a coroutine's frame, the
# frames of the coroutines it awaits and the objects they hold across each suspension, while the
# program allocates between steps (run under PYSTACHY_GC_STRESS_PROGRAM=1 too).
from collections.abc import Coroutine, Generator


class Pause:
    def __await__(self) -> Generator[None, None, None]:
        yield


class Node:
    def __init__(self, label: str, kids: list["Node"]) -> None:
        self.label = label
        self.kids = kids


async def leaf(i: int) -> list[str]:
    words = [str(i) * 3, "leaf" + str(i)]
    await Pause()
    words.append("after" + str(i))
    return words


async def branch(i: int) -> Node:
    first = await leaf(i)
    tree = Node("branch" + str(i), [Node(w, []) for w in first])
    await Pause()
    second = await leaf(i + 100)
    tree.kids.append(Node("+".join(second), []))
    return tree


def churn(n: int) -> int:
    junk: list[list[int]] = []
    for k in range(n):
        junk.append([k] * 20)
    return len(junk)


coros: list[Coroutine[None, None, Node]] = [branch(i) for i in range(6)]
results: list[Node] = []
live = list(coros)
rounds = 0
while len(live) > 0:
    still: list[Coroutine[None, None, Node]] = []
    for c in live:
        churn(200)
        try:
            c.send(None)
        except StopIteration as e:
            results.append(e.value)
            continue
        still.append(c)
    live = still
    rounds += 1
print("rounds", rounds)
for t in results:
    print(t.label, [k.label for k in t.kids])
