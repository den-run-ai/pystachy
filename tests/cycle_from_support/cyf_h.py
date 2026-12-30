def go() -> str:
    try:
        import cyf_m2
    except AttributeError:
        return "AttributeError"
    return "imported"
