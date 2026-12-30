# #2283's hole outside a class template: a function's read of a field after its test for None,
# before another function's store that types the field is compiled, is provisional too.
class C:
    def __init__(self):
        self.x = None

def peek(c):
    if c.x is None:
        return -1
    return len(c.x)

def fill(c):
    c.x = [i for i in range(4)]

c = C()
print(peek(c))
fill(c)
print(peek(c))
