class Box:
    pass


def classify(value: Box | None) -> str:
    match value:
        case Box():
            return "box"
        case _:
            return "other"


print(classify(Box()))
print(classify(None))
