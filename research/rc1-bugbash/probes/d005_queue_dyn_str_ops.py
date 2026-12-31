import queue
q = queue.Queue()
q.put("abc")
s = q.get()
print(s.upper(), len(s), s[1], s * 2, s + "!", "b" in s, f"{s:>5}")
