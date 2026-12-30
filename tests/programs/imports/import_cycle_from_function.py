# A from-import of a function that an import cycle runs before the function's def statement has
# run raises ImportError, as in CPython (#1398), which a handler of another kind catches too.
def attempt() -> str:
    try:
        import cyf_fa
    except Exception as e:
        return type(e).__name__
    return "imported"


print(attempt())
