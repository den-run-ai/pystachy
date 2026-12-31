import queue
q = queue.Queue()
for v in [3.14159, 42, "x"]:
    q.put(v)
a, b, c = q.get(), q.get(), q.get()
print(f"{a:.2f} {b:05d} {c!r} {b:x}", "{} {} {}".format(a, b, c))
