class Base:
    pass


import rerun_b  # noqa: E402

if rerun_b.first():
    raise ValueError("retry")
