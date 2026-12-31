class Err(Exception):
    def __init__(self, what):
        super().__init__(what)
        self.what = what

for w in [1, "s", 2.5]:
    try:
        raise Err(w)
    except Err as e:
        print(e.what, e.args, type(e.what).__name__)
