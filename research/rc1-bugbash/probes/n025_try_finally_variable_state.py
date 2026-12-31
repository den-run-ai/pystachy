def f() -> list[str]:
    log = []
    state = "init"
    try:
        state = "body"
        raise RuntimeError
    except RuntimeError:
        log.append(state)
        state = "handled"
    finally:
        log.append(state)
    return log

print(f())
