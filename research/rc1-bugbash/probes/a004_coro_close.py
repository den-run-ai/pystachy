class Tick:
    def __await__(self):
        yield 1

log = []
async def work() -> int:
    try:
        await Tick()
        await Tick()
    finally:
        log.append("cleanup")
    return 1

c = work()
c.send(None)
c.close()
print(log)
