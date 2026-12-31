# error: local_class_multirun_except_saved.py:5: error: a class inside a function is not supported: f() may run more than once, making a new class each time, and except ... as e
# except Exception as e keeps each call's E object: two classes, False
SAVED = []
def f() -> int:
    class E(Exception):
        pass
    try:
        raise E("x")
    except Exception as e:
        SAVED.append(e)
    return len(SAVED)
f()
f()
print(type(SAVED[0]) is type(SAVED[1]))
