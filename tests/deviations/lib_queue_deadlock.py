# Documented deviation: a Pystachy program runs one thread (docs/concurrency.md), so a queue's
# get() of an empty queue, put() to a full one and join() of one with unfinished tasks, without a
# timeout, and SimpleQueue's get() of an empty queue raise threading's RuntimeError, as a lock's
# wait does, where CPython waits for another thread. Under CPython a thread ends each wait: this
# prints "item", "put", "s" and "joined"
import _thread
import queue
import time

empty = queue.Queue()
full = queue.Queue(maxsize=1)
full.put("x")
simple = queue.SimpleQueue()
pending = queue.Queue()
pending.put("task")


def later() -> None:
    time.sleep(0.2)
    empty.put("item")
    time.sleep(0.2)
    full.get()
    time.sleep(0.2)
    simple.put("s")
    time.sleep(0.2)
    pending.get()
    pending.task_done()


try:
    _thread.start_new_thread(later, ())
except NotImplementedError:
    print("no thread")
for k in range(4):
    try:
        if k == 0:
            print(empty.get())
        elif k == 1:
            full.put("y")
            print("put")
        elif k == 2:
            print(simple.get())
        else:
            pending.join()
            print("joined")
    except RuntimeError as e:
        print("RuntimeError:", e)
print(empty.qsize(), full.qsize(), simple.qsize(), pending.unfinished_tasks)
