# threading's Python RLock (_PyRLock) returns 1 where its owner acquires it again and the bool
# of its lock's acquire() otherwise; the default RLock returns True in both cases (#1804: the
# union is annotated, so a program that imports threading compiles in one attempt)
import threading

py = threading._PyRLock()
print(py.acquire())
print(py.acquire())
print(py.acquire(False))
print(py.acquire(True, 0.5))
for _ in range(4):
    py.release()
print(py.acquire(False))
py.release()
with py:
    print("python lock held")

c = threading.RLock()
print(c.acquire())
print(c.acquire())
c.release()
c.release()
with c:
    print("default lock held")
