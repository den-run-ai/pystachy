# isinstance() of an exception's object with a tuple that mixes exception classes and other types
# ((bytes, BaseException, type)): the other types decide by the object's type alone (object
# holds it, bytes or type does not), and the exception classes are tested as without them


def kind(x: object) -> str:
    if isinstance(x, (bytes, BaseException, type)):
        return "special " + type(x).__name__
    return "other"


def lookup(x: object) -> str:
    if isinstance(x, (KeyError, str)):
        return "key or str"
    if isinstance(x, (KeyError, int, object)):
        return "anything"
    return "never"


print(kind(b"a"), kind(ValueError("e")), kind(KeyError("k")), kind(int), kind(3))
print(lookup(KeyError("k")), lookup(ValueError("v")), lookup("s"), lookup(1.5))
try:
    raise OSError("disk")
except Exception as e:
    print(isinstance(e, (bytes, OSError)), isinstance(e, (str, ValueError)), isinstance(e, (int, object)))
