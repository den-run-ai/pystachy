# A submodule read as its package's attribute before any import of it has run raises
# AttributeError, at module level, in a function and through a call of the submodule's function:
# CPython's import attaches it to the package only once its code has ended. After the import the
# same reads find it (subcyc.za). In a circular import, a function that reads the submodule
# before its import raises the circular import's error while the submodule's code runs (subcyc.zu)
import subcyc

try:
    print(subcyc.za.X)
except AttributeError as e:
    print("AttributeError:", e)


def value() -> None:
    try:
        print(subcyc.za.X)
    except AttributeError as e:
        print("AttributeError:", e)


def call() -> None:
    try:
        print(subcyc.za.get())
    except AttributeError as e:
        print("AttributeError:", e)


value()
call()
import subcyc.za

value()
call()
print(subcyc.za.X)
import subcyc.zu

print(subcyc.zu.peek())
