from collections import defaultdict, deque

d: defaultdict[str, list[int]] = defaultdict(list)
for i, w in enumerate("abcab"):
    d[w].append(i)
print(dict(d))
q: deque[int] = deque(maxlen=3)
for i in range(5):
    q.append(i)
q.appendleft(-1)
print(list(q), q.pop(), q.popleft())
