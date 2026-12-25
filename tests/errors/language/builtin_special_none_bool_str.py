# error: 'str' has no method '__bool__'
# (of a str | None: None defines __bool__, a str does not, and CPython raises AttributeError for it)
def truth(x: str | None) -> bool:
    return x.__bool__()


print(truth(None))
