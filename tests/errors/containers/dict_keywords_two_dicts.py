# error: dict_keywords_two_dicts.py:6: error: ** of more than one dict into the arguments of dict() is not supported
# dict() merges one ** of a dict whose keys only run time knows; CPython merges each in turn
a = {"x": 1}
b = {"y": 2}
d = {"w": 0}
print(dict(d, **a, **b))
