# error: local_class_multirun_lambda_self.py:6: error: the result of f.<locals>.C.me.<locals>.<lambda>() is not supported: f.<locals>.C is a class inside f(), which may run more
# the lambda returned by each call holds an object of that call's class: False
def f():
    class C:
        def me(self):
            return lambda: self
    return C().me()
print(type(f()()) is type(f()()))
