def attempt(fail: bool) -> str:
    class Oops(Exception):
        pass
    try:
        if fail:
            raise Oops("x")
        return "ok"
    except Oops as e:
        return "caught " + str(e)

print(attempt(True), attempt(False), attempt(True))
