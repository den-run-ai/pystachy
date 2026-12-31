from dataclasses import dataclass, field
from enum import Enum
import heapq

class Prio(Enum):
    HIGH = 0
    MID = 1
    LOW = 2

@dataclass(order=True)
class Task:
    sort_key: tuple[int, int] = field(init=False, repr=False)
    prio: Prio = field(compare=False)
    seq: int = field(compare=False)
    name: str = field(compare=False)
    def __post_init__(self) -> None:
        self.sort_key = (self.prio.value, self.seq)

heap: list[Task] = []
for i, (p, n) in enumerate([(Prio.LOW, "sweep"), (Prio.HIGH, "fire"), (Prio.MID, "mail"), (Prio.HIGH, "flood")]):
    heapq.heappush(heap, Task(p, i, n))
while heap:
    t = heapq.heappop(heap)
    print(t.prio.name, t.name)
