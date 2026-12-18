# A field given [] in __init__ takes its type from the first fill the program compiles: append,
# insert or extend, in a method or in code outside the class, as an empty list variable's does
# (#118). A class deriving from the class shares it


class Queue:
    def __init__(self) -> None:
        self.items = []
        self.log = []
        self.front = []

    def push(self, x: float) -> None:
        self.items.append(x)
        self.front.insert(0, int(x))


class Named(Queue):
    def label(self) -> str:
        return f"{len(self.items)} items"


q = Named()
q.push(2.5)
q.push(1.0)
q.log.extend(["a", "b"])
print(q.items, q.front, q.log, q.label())
print(sum(q.items), sorted(q.front), "".join(q.log))
for x in q.items:
    print(type(x).__name__, x)
