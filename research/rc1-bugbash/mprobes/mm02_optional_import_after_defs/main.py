def helper() -> int:
    return 3

X = helper()

try:
    import sqlite3
    HAVE = True
except ImportError:
    HAVE = False

print(X, isinstance(HAVE, bool))
