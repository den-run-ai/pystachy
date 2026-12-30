# The hidden fields that hold the function's names a local class's methods read keep those objects
# alive: the generator a method returns outlives the function's run (its type names no class of
# the function's), and the collector finds the captured list and string only through its object
def numbers(base: list[int], n: int):
    tag = "t" * n

    class Gen:
        def run(self):
            for i in range(n):
                junk = [str(j) for j in range(50)]
                yield len(tag) + base[i % len(base)] + len(junk) - 50

    return Gen().run()


total = 0
for k in range(3):
    it = numbers([k, k + 1], 4)
    garbage = [[i] * 10 for i in range(200)]
    total += sum(it)
print(total)
