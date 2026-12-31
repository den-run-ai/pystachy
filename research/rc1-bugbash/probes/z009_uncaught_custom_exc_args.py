class AppError(Exception):
    def __init__(self, code, msg):
        super().__init__(code, msg)

print("x")
raise AppError(5, "five")
