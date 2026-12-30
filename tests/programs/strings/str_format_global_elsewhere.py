# a module global bound once to a literal, whose name a function's local also binds: the
# program binds the name twice, so the format is the run time's, which CPython reads too
FMT = "<{}>"


def other() -> str:
    FMT = "local"
    return FMT


print(other(), FMT.format(1))
