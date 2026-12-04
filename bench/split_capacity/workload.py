"""Split workload with an independent expected value for every field."""
import sys
from time import perf_counter_ns


def make_case(case: str, n: int) -> tuple[str, str, int, int]:
    # Input, separator, maxsplit, and expected result length.
    if case == "empty-parts" or case == "small":
        return "," * n, ",", -1, n + 1
    if case == "one-byte-parts":
        return "x," * n, ",", -1, n + 1
    if case == "sparse":
        return ("x" * 1023 + ",") * n, ",", -1, n + 1
    if case == "prefix":
        return "," * 512 + "x" * n, ",", -1, 513
    if case == "suffix":
        return "x" * n + "," * 512, ",", -1, 513
    if case == "pockets":
        return "," * 128 + "x" * n + "," * 128 + "x" * n + "," * 128, ",", -1, 385
    if case == "no-match":
        return "x" * n, ",", -1, 1
    if case == "bounded":
        return "," * n, ",", 31, 32
    if case == "multibyte":
        return "é漢" * n, "漢", -1, n + 1
    if case == "whitespace":
        return " x\t" * n, "", -1, n
    raise ValueError("unknown case")


def split(text: str, sep: str, limit: int) -> list[str]:
    return text.split(sep, limit) if sep else text.split()


def check(parts: list[str], case: str, n: int, length: int) -> None:
    if len(parts) != length:
        raise ValueError("unexpected field count")
    common = ""
    if case == "one-byte-parts" or case == "whitespace":
        common = "x"
    elif case == "sparse":
        common = "x" * 1023
    elif case == "multibyte":
        common = "é"
    for index in range(length):
        want = common
        if case == "pockets" and (index == 128 or index == 256):
            want = "x" * n
        elif index == 0 and (case == "suffix" or case == "no-match"):
            want = "x" * n
        elif index == length - 1 and case == "prefix":
            want = "x" * n
        elif index == length - 1 and case == "bounded":
            want = "," * (n - 31)
        elif index == length - 1 and case != "whitespace":
            want = ""
        if parts[index] != want:
            raise ValueError("unexpected field at " + str(index))


def main() -> None:
    case = sys.argv[1]
    n = int(sys.argv[2])
    loops = int(sys.argv[3])
    mode = sys.argv[4]
    if loops < 1 or n < 1 or mode not in ["validate", "time", "rss"]:
        raise ValueError("invalid split benchmark arguments")
    text, sep, limit, length = make_case(case, n)
    elapsed = 0
    parts: list[str] = []
    for _ in range(loops):
        start = perf_counter_ns()
        parts = split(text, sep, limit)
        elapsed += perf_counter_ns() - start
        if len(parts) != length:
            raise ValueError("unexpected field count")
        if mode == "validate":
            check(parts, case, n, length)
    print(case, length, len(parts[0]), len(parts[-1]))
    if mode == "time":
        print("split", float(elapsed) / (1000000000.0 * loops), "s", file=sys.stderr)


if __name__ == "__main__":
    main()
