# error: class attribute 'go' of 'Child' holds a function (go = ...): reading it through an object is not supported (CPython binds the object to the function's first parameter, as for a method); read it through the class (Child.go), or define go with def
import typing


class Base:
    go: typing.ClassVar[typing.Callable[[], int]] = lambda: -7


class Child(Base):
    pass


saved = Child().go
print(saved())
