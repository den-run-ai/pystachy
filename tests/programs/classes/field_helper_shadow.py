# A field stored from an unannotated helper's result, where a local shadows a helper name,
# takes the type of the value its first compiled store gives it.
def retain(value):
    return value


def replacement(value: int) -> str:
    return str(value)


class Holder:
    def __init__(self, value, retain):
        self.value = retain(value)


print(Holder(1, replacement).value)
