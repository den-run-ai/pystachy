def items():
    yield 1
    yield "two"
    yield 3.0

def main() -> None:
    last: int | str | float = 0
    for it in items():
        last = it
        print(type(last).__name__, last)

main()
