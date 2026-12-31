import queue
q: queue.Queue[int] = queue.Queue()
for i in range(3):
    q.put(i)
print(q.qsize(), q.get(), q.get_nowait(), q.empty())
try:
    q.get(timeout=0.01)
    q.get(timeout=0.01)
except queue.Empty:
    print("empty")
