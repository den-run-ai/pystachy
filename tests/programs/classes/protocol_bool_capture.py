# A saved __bool__ keeps the concrete callable from the read. An implicit
# truth test still uses the class, and a fresh explicit call reads again.
from typing import Callable, Protocol


class P(Protocol):
    def __bool__(self) -> bool: ...


def yes() -> bool:
    return True


def no() -> bool:
    return False


class Field:
    def __init__(self) -> None:
        self.__bool__: Callable[[], bool] = yes


class Hook:
    def __getattr__(self, name: str) -> Callable[[], bool]:
        print("hook", name)
        return no


class Real:
    def __bool__(self) -> bool:
        print("method")
        return False


class Child(Real):
    pass


class Missing:
    pass


def replace(p: P, obj: Field) -> None:
    saved = p.__bool__
    alias = saved
    copy = alias
    obj.__bool__ = no
    print(saved(), copy(), p.__bool__(), bool(p))


def check(p: P) -> None:
    try:
        saved = p.__bool__
        print("saved")
        print(saved(), saved(), bool(p))
    except AttributeError as e:
        print(e)


obj = Field()
check(obj)
replace(obj, obj)
check(Hook())
check(Child())
check(Missing())
check([1])


# The lookup-only slot cannot replace the one that returns a callable.
def mixed(p: P) -> None:
    unused = p.__bool__
    saved = p.__bool__

    def invoke() -> bool:
        return saved()

    print(invoke())


mixed(Hook())
