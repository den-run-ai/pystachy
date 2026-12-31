class Tick:
    def __await__(self):
        yield 1

async def guarded() -> str:
    try:
        await Tick()
    except ValueError as e:
        return "caught " + str(e)
    return "none"

c = guarded()
print(c.send(None))
try:
    c.throw(ValueError("bad"))
except StopIteration as e:
    print(e.value)
