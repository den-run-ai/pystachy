# A class attribute bound to None without an annotation, typed T | None by a store elsewhere:
# self.x = v in a method gives the object its own value, and C.x = v in a function or in module
# code changes the value that every object without its own reads.
class Cache:
    data = None

    def load(self) -> None:
        self.data = {"a": 1}


class Conf:
    level = None
    name = None


def configure(n: int) -> None:
    Conf.level = n


c = Cache()
print(c.data, Cache.data)
c.load()
print(c.data, Cache.data, Cache().data)
k = Conf()
print(Conf.level, k.level, k.name)
configure(5)
print(Conf.level, k.level)
k.level = 9
print(Conf.level, k.level, Conf().level)
Conf.name = "x"
print(k.name, Conf.name, k.name is None)
