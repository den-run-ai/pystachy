# stand-ins for C functions read through an imported alias, a module alias and a plain module
# attribute do not bind to an instance as class defaults (#2117)
import heapq as hq
import keyword
from operator import add as plus
from typing import Callable


class Aliased:
    apply: Callable[[int, int], int] = plus
    push: Callable[[list[int], int], None] = hq.heappush
    reserved: Callable[[str], bool] = keyword.iskeyword


a = Aliased()
heap: list[int] = [5, 1]
hq.heapify(heap)
a.push(heap, 0)
print(a.apply(2, 3), heap[0], a.reserved("class"), a.reserved("klass"))
