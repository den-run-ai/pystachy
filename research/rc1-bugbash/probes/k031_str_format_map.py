d = {"name": "ann", "n": 3}
print("{name} has {n} items".format_map(d))
print("{name!r:>8}".format(**d))
