# error: items_union_subclass.py:10: error: expected int, got str (compiling fill(str) for the call at
# an object of a class deriving from list: no union annotation names it, so the error stays as it was
class Stack(list):
    pass


def fill(v):
    s = Stack()
    s.append(1)
    s.append(v)
    return s


print(fill("two"))
