# Documented deviation: configparser's RawConfigParser, ConfigParser and SectionProxy derive from
# no class in Pystachy, where CPython's derive from collections.abc.MutableMapping: an object of a
# collections.abc mapping class cannot become an Any value, and the module's methods return
# parsers and proxies as Any values. They define MutableMapping's methods themselves (indexing,
# len(), iteration, keys(), items(), values(), get(), pop(), popitem(), setdefault(), update(),
# clear() and ==), but isinstance() of one and Mapping or MutableMapping is False, where CPython
# prints True four times
import configparser
from collections.abc import Mapping, MutableMapping

cp = configparser.ConfigParser()
cp.read_string("[s]\na = 1\n")
print(isinstance(cp, MutableMapping), isinstance(cp, Mapping))
print(isinstance(cp['s'], MutableMapping), isinstance(cp['s'], Mapping))
print(len(cp), list(cp), {k: v for k, v in cp['s'].items()})
