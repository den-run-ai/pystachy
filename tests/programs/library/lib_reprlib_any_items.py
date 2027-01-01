# reprlib.repr() of a list holding an Any value, an unannotated queue's item (#2301): its
# _repr_iterable() may be called again for the item's own type, which its annotation types.
import queue
import reprlib

q = queue.Queue()
q.put(3)
print(reprlib.repr([q.get()]))
q.put("abc" * 20)
q.put(4)
print(reprlib.repr([q.get(), q.get()]))
print(reprlib.repr(list(range(20))))
