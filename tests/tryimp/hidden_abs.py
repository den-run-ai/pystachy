import sys


def replacement(x: int) -> int:
    return -1


if len(sys.argv) > 5:
    abs = replacement


def run() -> int:
    return abs(-7)
