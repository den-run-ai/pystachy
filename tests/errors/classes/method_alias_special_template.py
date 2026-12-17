# error: __str__ must return str, and C.show() returns int
# The return type of a template's instance is checked under the alias's name too: CPython's
# str() raises TypeError, as for a def __str__ that returns an int.
class C:
    def show(self):
        return 5

    __str__ = show


try:
    print(str(C()))
except TypeError as e:
    print("TypeError", e)
