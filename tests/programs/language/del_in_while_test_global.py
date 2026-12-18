# A while test at module level reads a global that the loop's body deleted on the pass
# before: NameError (#2248)
x = 1
n = 0
try:
    while (print("was", x), n < 3)[1]:
        del x
        n += 1
except NameError as e:
    print(type(e).__name__, n, e)
names = ["a", "b"]
while len(names) > n:
    del names
    n += 1
