from emod import AppError, fail

try:
    fail(3)
except AppError as e:
    print(e.args, e.code, str(e))
