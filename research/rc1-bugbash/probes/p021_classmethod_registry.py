class Plugin:
    registry = {}
    name = "base"
    @classmethod
    def register(cls, sub):
        Plugin.registry[sub.name] = sub
        return sub

@Plugin.register
class Foo(Plugin):
    name = "foo"

@Plugin.register
class Bar(Plugin):
    name = "bar"

print(sorted(Plugin.registry), Plugin.registry["foo"].name)
