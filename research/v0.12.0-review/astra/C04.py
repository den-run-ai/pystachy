def check(d: dict[float, int]) -> None:
    match d:
        case {}:
            print("mapping")
        case _:
            print("other")


check({1.5: 7})
