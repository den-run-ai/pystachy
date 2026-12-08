# xe imports ye, a module that opts in to dynamic Any, which reads xe's class through the package
# while xe's code runs
class C:
    def __init__(self) -> None:
        self.n = 1


import subcyc.ye
