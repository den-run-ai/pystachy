# A list of ints equals one of the same floats; a float appended to it joins its items' type
ints = [1, 2]
floats = [1.0, 2.0]
print(ints == floats)
ints.append(2.5)
print(ints, ints == floats)
