# Deliberately no dynamic-any directive: this module mutates listlib's numeric lists and dict, which
# opts in and reads them as Any values, and passes it a list of its own. Plain list operations keep the
# companions they find consistent (docs/dynamic-any.md#identity-scope).
import listlib

listlib.hold()
print(listlib.show())
listlib.xs[0] = int("1001")
listlib.xs.append(int("4000"))
listlib.xs.insert(0, int("500"))
print(listlib.show())
listlib.xs.pop(1)
listlib.xs.sort(reverse=True)
listlib.xs[1:3] = [int("8000"), int("8001")]
listlib.fs[0] = float("3.5")
listlib.opts[0] = None
listlib.opts[1] = int("20")
listlib.table["a"] = int("7001")
print(listlib.show())
listlib.xs.reverse()
del listlib.xs[0]
listlib.xs += [int("6000")]
print(listlib.show())
ys = [int("100"), int("200")]
print(listlib.made(ys))
ys[0] = int("300")
print(listlib.made(ys), ys)
