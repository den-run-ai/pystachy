# An attribute or an item field of a format string computed at run time ({0.real}, {0[1]},
# {cfg.host}) raises NotImplementedError where the formatter reaches it, naming the field, after
# the fields before it are formatted; CPython reads the attribute or item (here "3", "6" and
# "a h"). A malformed field name still raises CPython's ValueError.


class Cfg:
    def __init__(self, host):
        self.host = host


def show(fmt, *args, **kwargs):
    try:
        print(fmt.format(*args, **kwargs))
    except NotImplementedError as e:
        print("NotImplementedError:", e)
    except ValueError as e:
        print("ValueError:", e)


show("".join(["{0.", "real}"]), 3)
show("".join(["{0[", "1]}"]), (5, 6))
show("".join(["{} {cfg.", "host}"]), "a", cfg=Cfg("h"))
show("".join(["{0[0]", "x}"]), (1,))
