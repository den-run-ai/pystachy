# array.array is a MutableSequence, as Modules/arraymodule.c registers it (so a Sequence and a
# Reversible too), and no Hashable, Mapping or Set
import array
from collections.abc import (Hashable, Iterable, Mapping, MutableSequence, MutableSet, Reversible,
                             Sequence, Sized)

a = array.array('i', [1, 2])
d = array.array('d')
print(isinstance(a, MutableSequence), isinstance(d, Sequence), isinstance(a, Reversible))
print(isinstance(a, Sized), isinstance(d, Iterable), isinstance(a, Hashable))
print(isinstance(a, Mapping), isinstance(d, MutableSet))
