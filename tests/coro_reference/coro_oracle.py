"""CPython's reference for lib/_pystachy_coro.py (tests/programs/generators/coro_step*.py and
coro_peek.py): the step of a coroutine by send() and throw(), whose StopIteration's value result()
then gives once and peek() as often as asked; iscoroutine() and ensure()."""

import types

_kept: dict = {}


def step(coro) -> bool:
    try:
        coro.send(None)
    except StopIteration as e:
        _kept[coro] = e.value
        return True
    return False


def throw(coro, exc) -> bool:
    try:
        coro.throw(exc)
    except StopIteration as e:
        _kept[coro] = e.value
        return True
    return False


def result(coro):
    if coro not in _kept:
        raise RuntimeError("no result of the coroutine is kept: it has not finished, or its result was read already")
    return _kept.pop(coro)


def peek(coro):
    if coro not in _kept:
        raise RuntimeError("no result of the coroutine is kept: it has not finished, or its result was read already")
    return _kept[coro]


def iscoroutine(obj) -> bool:
    return isinstance(obj, types.CoroutineType)


def ensure(obj, loop):
    if iscoroutine(obj):
        try:
            return loop.create_task(obj)
        except RuntimeError:
            obj.close()
            raise
    return obj
