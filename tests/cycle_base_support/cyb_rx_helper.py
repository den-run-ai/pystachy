def probe() -> str:
    try:
        import cyb_rx_b
    except AttributeError:
        return "AttributeError"
    return cyb_rx_b.Mid().visit()
