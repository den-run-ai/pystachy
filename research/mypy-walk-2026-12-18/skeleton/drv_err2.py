import mypy.fixup
from mypy.errors import Errors
from mypy.options import Options

errors = Errors(Options())
errors.set_file("a.py", "a", Options())
errors.report(3, 4, "bad thing")
print(errors.num_messages())
for line in errors.new_messages():
    print(line)
