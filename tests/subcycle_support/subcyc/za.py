# za is read through the package before any import of it has run
# (tests/programs/imports/import_submodule_read_early.py)
X: list[int] = [3]


def get() -> int:
    return X[0] + 1
