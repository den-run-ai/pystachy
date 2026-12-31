t = "{name} is {0} and {age:>3}"
print(t.format("tall", name="ann", age=7))
try:
    print(t.format(name="x", age=1))
except IndexError as e:
    print("IndexError", e)
