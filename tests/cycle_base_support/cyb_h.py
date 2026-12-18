def go() -> str:
    try:
        import cyb_f
    except AttributeError:
        return "AttributeError"
    return "imported " + cyb_f.Mid().visit()
