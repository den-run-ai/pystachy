def gen():
    yield 1
    raise ValueError("inside")

try:
    for x in gen():
        print("got", x)
except ValueError as e:
    print("caught", e)
