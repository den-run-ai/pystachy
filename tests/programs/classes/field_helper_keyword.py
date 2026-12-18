# A field stored from an unannotated helper called with a keyword argument takes the type of
# the value its first compiled store gives it.
def retain(value):
    return value


class Holder:
    def __init__(self, value):
        self.value = retain(value=value)


print(Holder(1).value)
