class Tick:
    def __init__(self, n: int) -> None:
        self.n = n
    def __await__(self):
        for i in range(self.n):
            yield i
        return self.n * 10

async def run() -> int:
    a = await Tick(2)
    b = await Tick(3)
    return a + b

c = run()
vals = []
try:
    while True:
        vals.append(c.send(None))
except StopIteration as e:
    print(vals, e.value)
