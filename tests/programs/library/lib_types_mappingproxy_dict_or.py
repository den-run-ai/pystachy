# A typed dict | a mapping proxy (#1982): dict's | declines what is no dict, and the proxy's
# reflected method makes the dict | of the two, a new dict (mappingproxy_or)
from types import MappingProxyType

z: dict[str, int] = {"a": 1, "b": 0}
m = MappingProxyType({"b": 2, "c": 3})
r = z | m
print(type(r).__name__, r)
print(z, m)
