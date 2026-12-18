def go() -> str:
    try:
        import cyb_s
    except AttributeError:
        return "AttributeError"
    return "imported " + type(cyb_s.Translator()).__name__
