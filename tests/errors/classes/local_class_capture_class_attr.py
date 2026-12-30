# error: local_class_capture_class_attr.py:4: error: a class inside a function is not supported: it reads prefix, a name of the function
# a class attribute reads prefix as each run's class statement runs
def f(prefix: str) -> str:
    class Tag:
        tag = prefix

        def show(self) -> str:
            return self.tag

    return Tag().show()


print(f("a"), f("b"))
