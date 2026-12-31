log = []
def gen():
    try:
        yield 1
        yield 2
    finally:
        log.append("fin")

g = gen()
print(next(g))
g.close()
print(log)
