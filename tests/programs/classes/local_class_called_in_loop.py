# A call in a loop runs the class statement each time: CPython makes two classes, which nothing
# here tells apart (no object of either leaves its run), so one class serves both
def run() -> None:
    class C:
        pass

    print(C.__qualname__, type(C()).__name__)


for _ in range(2):
    run()
