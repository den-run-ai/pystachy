# e.args where the exception passes through functions, closures, handlers of tuples of classes,
# sys.exception() and a class object's call, and of an object raised twice
import sys


class AppError(Exception):
    def __init__(self, msg: str, *, code: int = 1) -> None:
        super().__init__(msg, code)
        self.code = code


class Wrapped(Exception):
    def __init__(self, a: str, b: str, c: str) -> None:
        super().__init__(a, b, c)


def describe(e: Exception) -> str:
    return f"{type(e).__name__}{e.args}"


def outer() -> list[str]:
    seen: list[str] = []

    def record(e: BaseException) -> None:
        seen.append(" ".join(str(a) for a in e.args))

    for k in range(4):
        try:
            if k == 0:
                raise AppError("boom", code=7)
            if k == 1:
                raise Wrapped("a", "b", "c")
            cls = ValueError if k == 2 else KeyError
            raise cls("from class object")
        except (AppError, Wrapped) as e:
            record(e)
            print(describe(e))
        except (ValueError, KeyError) as e:
            record(e)
            print(*e.args, sep="|")
            h = sys.exception()
            if h is not None:
                print("handled", h.args, h.args == e.args)
    return seen


print(outer())
saved = AppError("kept", code=2)
for i in range(2):
    try:
        raise saved
    except AppError as e:
        print(i, e.args, e.args == ("kept", 2), e.code)
print(str(saved.args[0]) + "!", len(saved.args))
