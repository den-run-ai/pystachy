"""Inspect scalar allocation eligibility and a reference-bearing lifetime boundary."""


class Scalar:
    def __init__(self, value: int):
        self.value = value


class Reference:
    def __init__(self, value: Scalar):
        self.value = value


def cost(value: int) -> int:
    scalar = Scalar(value)
    reference = Reference(scalar)
    values = [reference.value.value]
    return values[0] ** 2


print(cost(3))
