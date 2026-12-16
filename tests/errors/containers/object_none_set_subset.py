# error: object_none_set_subset.py:5: error: a set[None] as a set of Any is not supported: a set of None or of optional elements is no set of object or Any values as it is (annotate it with the other set's type)
# {None} <= s with s a set[object]: the set of None would be read as a table of boxes, whose
# hashes its null element lacks (it crashed before #2045's review)
s: set[object] = {1, None}
print({None} <= s)
