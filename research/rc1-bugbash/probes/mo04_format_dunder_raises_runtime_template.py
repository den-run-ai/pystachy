class Bad:
    def __format__(self, spec: str) -> str:
        if spec == "x":
            raise ValueError("bad spec " + spec)
        return "ok:" + spec

for t in ["{:y}", "{:x}"]:
    try:
        print(t.format(Bad()))
    except ValueError as e:
        print("ValueError", e)
