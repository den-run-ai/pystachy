import os

import mypy.fixup
from mypy import build
from mypy.errors import CompileError
from mypy.modulefinder import BuildSource
from mypy.options import Options


def check(source: str) -> list[str]:
    options = Options()
    options.incremental = False
    options.cache_dir = os.devnull  # as mypy's command line sets it without incremental mode
    options.sqlite_cache = False
    options.hide_error_codes = True
    options.show_traceback = True
    try:
        result = build.build([BuildSource("main.py", "__main__", source)], options)
        return result.errors
    except CompileError as e:
        return e.messages


for line in check("x: int = 1\n"):
    print(line)
print("--")
for line in check('x: int = "a"\n'):
    print(line)
