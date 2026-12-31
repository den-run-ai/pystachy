class E(Exception):
    pass

try:
    try:
        raise E("a", 1)
    except E as e:
        e.args = ("changed",)
        raise
except E as e2:
    print(e2.args, str(e2))
