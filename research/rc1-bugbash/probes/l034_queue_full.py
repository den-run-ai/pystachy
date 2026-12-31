import queue
q: queue.Queue[int] = queue.Queue(maxsize=1)
q.put(1)
try:
    q.put_nowait(2)
except queue.Full:
    print("full", q.full())
q.task_done() if False else None
print(q.get(), q.full())
