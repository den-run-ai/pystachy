import queue

def double(n: int) -> int:
    return n * 2

def shout(s: str) -> str:
    return s.upper()

q = queue.Queue()
q.put(5)
q.put("hi")
print(double(q.get()), shout(q.get()))
