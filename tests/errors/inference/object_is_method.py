# error: object_is_method.py:10: error: 'is' of a value annotated object and <bound method C.m> is not supported where no module opts in to dynamic Any: the identity of a number, a tuple or a bound method is not tracked there
# A bound method becomes a box of its own where object storage takes it; CPython prints True
class C:
    def m(self) -> int:
        return 1


m = C().m
o: object = m
print(o is m)
