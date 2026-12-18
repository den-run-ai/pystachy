# error: class 'WeakSet' cannot be used as a value: it is a class template
import weakref


class Item:
    def get(self) -> int:
        return 1


item = Item()
s = weakref.WeakSet()
