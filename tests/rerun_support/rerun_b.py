import rerun_a

keep: list[rerun_a.Base] = []


def first() -> bool:
    keep.append(rerun_a.Base())
    return len(keep) == 1
