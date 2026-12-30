# queue (CPython's module, adapted: lib/queue.py) in the one thread a program runs: Queue,
# LifoQueue, PriorityQueue and SimpleQueue with items of several types; qsize(), empty(), full(),
# put() and get() without blocking, with a timeout that passes and of a negative timeout,
# put_nowait() and get_nowait(), task_done() and join() once every task is done, shutdown() and
# its immediate form, and Empty, Full and ShutDown, with CPython's results and messages
import queue
import time


class Job:
    def __init__(self, name: str) -> None:
        self.name = name

    def __repr__(self) -> str:
        return "Job(%r)" % self.name


q = queue.Queue()
print(q.maxsize, q.qsize(), q.empty(), q.full(), q.unfinished_tasks, q.is_shutdown)
q.put(1)
q.put("two")
q.put(3.5)
q.put(None)
q.put((4, "four"))
q.put(Job("five"))
print(q.qsize(), q.empty(), q.full(), q.unfinished_tasks, q.queue)
print(q.get(), q.get(), q.get_nowait(), q.get(block=False), q.get(timeout=1), q.get(True, 0.5))
try:
    q.get_nowait()
except queue.Empty as e:
    print("Empty", repr(e), isinstance(e, Exception))
start = time.monotonic()
try:
    q.get(timeout=0.05)
except queue.Empty:
    print("Empty after", time.monotonic() - start >= 0.05)
for timeout in (-1.0, -0.5):
    try:
        q.get(timeout=timeout)
    except ValueError as e:
        print("ValueError", e)
    try:
        q.put(0, timeout=timeout)
        print("put", q.get())
    except ValueError as e:
        print("ValueError", e)
while q.unfinished_tasks:
    q.task_done()
q.join()
try:
    q.task_done()
except ValueError as e:
    print("ValueError", e)

# a bounded queue
b = queue.Queue(maxsize=2)
b.put("a")
b.put_nowait("b")
print(b.full(), b.qsize(), b.maxsize)
for put in ("nowait", "noblock", "timeout"):
    try:
        if put == "nowait":
            b.put_nowait("c")
        elif put == "noblock":
            b.put("c", block=False)
        else:
            b.put("c", timeout=0.02)
    except queue.Full as e:
        print("Full", put, repr(e))
try:
    b.put("c", timeout=-1)
except ValueError as e:
    print("ValueError", e)
print(b.get(), b.full())
b.put("c", timeout=0.01)
print([b.get() for _ in range(b.qsize())], b.empty())
print(queue.Queue(-3).full(), queue.Queue(0).maxsize)

# LifoQueue and PriorityQueue
lifo = queue.LifoQueue()
for x in (1, 2, 3):
    lifo.put(x)
print(lifo.queue, lifo.get(), lifo.get_nowait(), lifo.qsize(), lifo.queue)
prio = queue.PriorityQueue()
for pair in ((3, "c"), (1, "a"), (2, "b"), (1, "aa")):
    prio.put(pair)
print(prio.qsize(), [prio.get() for _ in range(4)], prio.empty())
words = queue.PriorityQueue(maxsize=3)
for w in ("pear", "apple", "fig"):
    words.put_nowait(w)
try:
    words.put_nowait("kiwi")
except queue.Full:
    print("Full", words.queue[0])
print(words.get(), words.get(), words.get())
nums = queue.PriorityQueue()
for n in (5, 1, 4, 1, 5, 9, 2, 6):
    nums.put(n)
print([nums.get() for _ in range(nums.qsize())])

# shutdown() and ShutDown
s = queue.Queue()
s.put("x")
s.put("y")
s.shutdown()
print(s.is_shutdown, s.qsize())
try:
    s.put("z")
except queue.ShutDown as e:
    print("ShutDown put", repr(e))
print(s.get(), s.get_nowait())
for get in ("block", "nowait", "timeout"):
    try:
        if get == "block":
            s.get()
        elif get == "nowait":
            s.get_nowait()
        else:
            s.get(timeout=1)
    except queue.ShutDown:
        print("ShutDown", get)
s.task_done()
s.task_done()
s.join()
i = queue.Queue()
for k in range(3):
    i.put(k)
i.get()
i.shutdown(immediate=True)
print(i.qsize(), i.unfinished_tasks)
try:
    i.get()
except queue.ShutDown:
    print("ShutDown get after immediate")
i.task_done()
i.join()

# SimpleQueue
sq = queue.SimpleQueue()
print(sq.empty(), sq.qsize())
sq.put("a")
sq.put(2)
sq.put(None)
sq.put_nowait(4.0)
sq.put(5, block=False, timeout=-1)
print(sq.qsize(), sq.empty(), sq.get(), sq.get_nowait(), sq.get(block=False), sq.get(timeout=1), sq.get(False, -5))
try:
    sq.get_nowait()
except queue.Empty:
    print("Empty")
try:
    sq.get(timeout=0.01)
except queue.Empty:
    print("Empty after timeout")
try:
    sq.get(timeout=-1)
except ValueError as e:
    print("ValueError", e)
print(queue.__all__, issubclass(queue.ShutDown, Exception), queue.SimpleQueue.__name__)

# the classes as values
for cls in (queue.Queue, queue.LifoQueue, queue.PriorityQueue):
    made = cls(3)
    made.put(2)
    made.put(1)
    print(cls.__name__, type(made).__name__, made.get(), made.qsize(), isinstance(made, queue.Queue))
make = queue.SimpleQueue
simple = make()
simple.put("a")
print(simple.get(), simple.empty())
