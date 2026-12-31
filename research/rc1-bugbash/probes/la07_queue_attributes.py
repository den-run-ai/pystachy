import queue
q: queue.Queue[int] = queue.Queue(maxsize=5)
q.put(1)
q.put(2)
print(q.maxsize, q.qsize(), list(q.queue), q.unfinished_tasks)
q.get()
q.task_done()
print(q.unfinished_tasks)
