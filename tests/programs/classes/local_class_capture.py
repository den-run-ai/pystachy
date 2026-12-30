# A method that reads the function's variable, which the function binds once (here a parameter),
# reads it as its object took it where the function made the object, as CPython's cell holds it
def run(k: int) -> None:
    class C:
        def get(self) -> int:
            return k

    print(C().get())


run(3)
