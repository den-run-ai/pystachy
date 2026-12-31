import queue
q: queue.Queue[int] = queue.Queue()
try:
    q.get()
except RuntimeError as e:
    print("RuntimeError")
except queue.Empty:
    print("Empty")
