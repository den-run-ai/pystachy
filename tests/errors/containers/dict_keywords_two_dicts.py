# error: dict_keywords_two_dicts.py:7: error: ** of more than one dict into the arguments of dict() is not supported
# dict() takes one ** of a dict among its keywords; CPython merges each in turn, raising TypeError
# for a key that two give (the program was rejected before as well)
a = {"x": 1}
b = {"y": 2}
d = {"w": 0}
print(dict(d, **a, **b))
