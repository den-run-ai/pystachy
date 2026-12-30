"""Support for tasks, coroutines and the scheduler."""

# Pystachy port of CPython 3.13.16's Lib/asyncio/tasks.py (lib/provenance.md), with the
# messages of its C accelerator (Modules/_asynciomodule.c), which CPython imports over it. Task
# is a class template of its coroutine's type, so that its result() and await give what the
# coroutine returns; its base, _PystachyTaskBase, is the type of a task whose coroutine's type is
# not known (current_task(), all_tasks(), a timeout's task). A task runs its coroutine with
# lib/_pystachy_coro.py's step() and throw(), and takes the future that suspended it from
# futures.py, where CPython's coroutine yields it. gather() takes awaitables of one type, whose
# results make its list, and not return_exceptions=True; wait(), as_completed(), shield(),
# run_coroutine_threadsafe() and the eager task factories raise NotImplementedError. Left out:
# contexts (contextvars), names other than str, debug mode's source tracebacks, the report of a
# task destroyed while pending (__del__), get_stack() and print_stack(), which read frames, and
# the coroutine in the repr. Each change is marked "Pystachy port".

__all__ = (
    'Task', 'create_task',
    'FIRST_COMPLETED', 'FIRST_EXCEPTION', 'ALL_COMPLETED',
    'wait', 'wait_for', 'as_completed', 'sleep',
    'gather', 'shield', 'ensure_future', 'run_coroutine_threadsafe',
    'current_task', 'all_tasks',
    'create_eager_task_factory', 'eager_task_factory',
    '_register_task', '_unregister_task', '_enter_task', '_leave_task',
)

import math
from collections.abc import Callable  # Pystachy port: callbacks' type
from types import GenericAlias
from typing import Self  # Pystachy port: (_AsCompletedIterator's iterators)

import _pystachy_coro  # Pystachy port: the step of a coroutine

from . import base_events  # Pystachy port: the loop's type
from . import coroutines
from . import events
from . import exceptions
from . import futures
from . import queues
from . import timeouts


# Helper to generate new task names
# This uses itertools.count() instead of a "+= 1" operation because the latter
# is not thread safe. See bpo-11866 for a longer explanation.
# Pystachy port: a count of its own (one thread)
_pystachy_task_count = 0


def _task_name_counter() -> int:
    global _pystachy_task_count
    _pystachy_task_count += 1
    return _pystachy_task_count


def current_task(loop: "base_events.BaseEventLoop | None" = None) -> "_PystachyTaskBase | None":  # Pystachy port: annotated
    """Return a currently executed task."""
    if loop is None:
        loop = events.get_running_loop()
    return _current_tasks.get(loop)


def all_tasks(loop: "base_events.BaseEventLoop | None" = None) -> "set[_PystachyTaskBase]":  # Pystachy port: annotated
    """Return a set of all tasks for the loop."""
    if loop is None:
        loop = events.get_running_loop()
    # Pystachy port: no eager tasks, and one thread: _scheduled_tasks is a set, from which a task
    # is removed when it is done (Task.__step), where CPython's WeakSet drops it when it is freed
    return {t for t in _scheduled_tasks
            if futures._get_loop(t) is loop and not t.done()}


class _PystachyTaskBase(futures.Future):
    # Pystachy port: a class of its own, the base of Task, whose specializations, one for each
    # type of coroutine, are its subclasses: the type of a task whose coroutine's type code does
    # not know, with the methods that it calls (which Task defines)

    def cancelling(self) -> int:
        raise NotImplementedError

    def uncancel(self) -> int:
        raise NotImplementedError

    def get_name(self) -> str:
        raise NotImplementedError


class Task(_PystachyTaskBase):  # Inherit Python Task implementation
                                # from a Python Future implementation.

    """A coroutine wrapped in a Future."""

    # An important invariant maintained while a Task not done:
    # _fut_waiter is either None or a Future.  The Future
    # can be either done() or not done().
    # The task can be in any of 3 states:
    #
    # - 1: _fut_waiter is not None and not _fut_waiter.done():
    #      __step() is *not* scheduled and the Task is waiting for _fut_waiter.
    # - 2: (_fut_waiter is None or _fut_waiter.done()) and __step() is scheduled:
    #       the Task is waiting for __step() to be executed.
    # - 3:  _fut_waiter is None and __step() is *not* scheduled:
    #       the Task is currently executing (in __step()).
    #
    # * In state 1, one of the callbacks of __fut_waiter must be __wakeup().
    # * The transition from 1 to 2 happens when _fut_waiter becomes done(),
    #   as it schedules __wakeup() to be called (which calls __step() so
    #   we way that __step() is scheduled).
    # * It transitions from 2 to 3 when __step() is executed, and it clears
    #   _fut_waiter to None.

    # Pystachy port: no _log_destroy_pending (no __del__)

    # Pystachy port: annotated; no context (contextvars) and no eager_start
    def __init__(self, coro, *, loop: "base_events.BaseEventLoop | None" = None, name: str | None = None) -> None:
        super().__init__(loop=loop)
        # Pystachy port: no test of coro, which its static type decides: anything but a
        # coroutine is an error at compile time, where __step() runs it (lib/_pystachy_coro.py)

        if name is None:
            self._name = f'Task-{_task_name_counter()}'
        else:
            self._name = str(name)

        self._num_cancels_requested = 0
        self._must_cancel = False
        self._fut_waiter: futures.Future | None = None  # Pystachy port: annotated
        self._coro = coro
        # Pystachy port: no _result: the coroutine keeps what it returned (see result())
        # Pystachy port: no context (contextvars) and no eager start
        self._loop.call_soon(self.__step)
        _register_task(self)
    # Pystachy port: no __del__(), whose report of a task destroyed while pending depends on
    # when CPython frees the task

    __class_getitem__ = classmethod(GenericAlias)

    def __repr__(self) -> str:
        # Pystachy port: base_tasks._task_repr(), without the coroutine, which it formats from
        # its frame
        info = [self._state.lower()]
        if self.cancelling() and not self.done():
            # replace status
            info[0] = 'cancelling'
        info.append('name=%r' % self.get_name())
        if self._state == futures._FINISHED:
            if self._exception is not None:
                info.append(f'exception={self._exception!r}')
            else:
                info.append(f'result={self.result()!r}')
        if self._fut_waiter is not None:
            info.append(f'wait_for={self._fut_waiter!r}')
        return '<{} {}>'.format(self.__class__.__name__, ' '.join(info))

    def result(self):
        # Pystachy port: Future.result() of what the coroutine returned, which it keeps
        # (lib/_pystachy_coro.py), as the task holds it
        self._pystachy_check_result()
        return _pystachy_coro.peek(self._coro)

    def __await__(self):
        # Pystachy port: Future.__await__() of the task's result
        if not self.done():
            self._asyncio_future_blocking = True
            futures._pystachy_blocking.append(self)
            yield  # This tells Task to wait for completion.
        if not self.done():
            raise RuntimeError("await wasn't used with future")
        return self.result()  # May raise too.

    def get_coro(self):
        return self._coro
    # Pystachy port: no get_context() (contextvars)

    def get_name(self) -> str:  # Pystachy port: annotated
        return self._name

    def set_name(self, value: str) -> None:  # Pystachy port: annotated
        self._name = str(value)

    def set_result(self, result) -> None:
        raise RuntimeError('Task does not support set_result operation')

    def set_exception(self, exception: BaseException) -> None:  # Pystachy port: annotated
        raise RuntimeError('Task does not support set_exception operation')

    # Pystachy port: no get_stack() and print_stack(), which read frames

    def cancel(self, msg: str | None = None) -> bool:  # Pystachy port: annotated
        """Request that this task cancel itself.

        This arranges for a CancelledError to be thrown into the
        wrapped coroutine on the next cycle through the event loop.
        The coroutine then has a chance to clean up or even deny
        the request using try/except/finally.

        Unlike Future.cancel, this does not guarantee that the
        task will be cancelled: the exception might be caught and
        acted upon, delaying cancellation of the task or preventing
        cancellation completely.  The task may also return a value or
        raise a different exception.

        Immediately after this method is called, Task.cancelled() will
        not return True (unless the task was already cancelled).  A
        task will be marked as cancelled when the wrapped coroutine
        terminates with a CancelledError exception (even if cancel()
        was not called).

        This also increases the task's count of cancellation requests.
        """
        self._log_traceback = False
        if self.done():
            return False
        self._num_cancels_requested += 1
        # These two lines are controversial.  See discussion starting at
        # https://github.com/python/cpython/pull/31394#issuecomment-1053545331
        # Also remember that this is duplicated in _asynciomodule.c.
        # if self._num_cancels_requested > 1:
        #     return False
        if self._fut_waiter is not None:
            if self._fut_waiter.cancel(msg=msg):
                # Leave self._fut_waiter; it may be a Task that
                # catches and ignores the cancellation so we may have
                # to cancel it again later.
                return True
        # It must be the case that self.__step is already scheduled.
        self._must_cancel = True
        self._cancel_message = msg
        return True

    def cancelling(self) -> int:  # Pystachy port: annotated
        """Return the count of the task's cancellation requests.

        This count is incremented when .cancel() is called
        and may be decremented using .uncancel().
        """
        return self._num_cancels_requested

    def uncancel(self) -> int:  # Pystachy port: annotated
        """Decrement the task's count of cancellation requests.

        This should be called by the party that called `cancel()` on the task
        beforehand.

        Returns the remaining number of cancellation requests.
        """
        if self._num_cancels_requested > 0:
            self._num_cancels_requested -= 1
            if self._num_cancels_requested == 0:
                self._must_cancel = False
        return self._num_cancels_requested

    # Pystachy port: no __eager_start() (eager tasks)

    def __step(self, exc: BaseException | None = None) -> None:  # Pystachy port: annotated
        if self.done():
            raise exceptions.InvalidStateError(
                f'_step(): already done: {self!r}, {exc!r}')
        if self._must_cancel:
            if not isinstance(exc, exceptions.CancelledError):
                exc = futures._pystachy_exception(self._make_cancelled_error())  # Pystachy port: (futures.py)
            self._must_cancel = False
        self._fut_waiter = None

        _enter_task(self._loop, self)
        try:
            self.__step_run_and_handle_result(exc)
        finally:
            _leave_task(self._loop, self)
            # Pystachy port: a task that is done leaves _scheduled_tasks (see all_tasks())
            if self.done():
                _unregister_task(self)

    def __step_run_and_handle_result(self, exc: BaseException | None) -> None:  # Pystachy port: annotated
        coro = self._coro
        try:
            # Pystachy port: a step that tells whether the coroutine finished, keeping what it
            # returned (lib/_pystachy_coro.py), in place of send() or throw() and StopIteration,
            # whose value has no static type; the future that suspended the coroutine is
            # futures.py's, where CPython's coroutine yields it
            if exc is None:
                # We use the `send` method directly, because coroutines
                # don't have `__iter__` and `__next__` methods.
                finished = _pystachy_coro.step(coro)
            else:
                finished = _pystachy_coro.throw(coro, exc)
            result = futures._pystachy_take_blocking()
        except exceptions.CancelledError as exc:
            # Save the original exception so we can chain it later.
            self._cancelled_exc = exc
            super().cancel()  # I.e., Future.cancel(self).
        except (KeyboardInterrupt, SystemExit) as exc:
            super().set_exception(exc)
            raise
        except BaseException as exc:
            super().set_exception(exc)
        else:
            if finished:  # Pystachy port: (CPython's except StopIteration)
                if self._must_cancel:
                    # Task is cancelled right before coro stops.
                    self._must_cancel = False
                    super().cancel(msg=self._cancel_message)
                else:
                    super().set_result(None)  # Pystachy port: (the coroutine keeps its result: see result())
            elif result is not None:  # Pystachy port: (getattr(result, '_asyncio_future_blocking', None))
                blocking = result._asyncio_future_blocking
                # Yielded Future must come from Future.__iter__().
                if futures._get_loop(result) is not self._loop:
                    new_exc = RuntimeError(
                        f'Task {self!r} got Future '
                        f'{result!r} attached to a different loop')
                    self._loop.call_soon(
                        self.__step, new_exc)  # Pystachy port: no context
                elif blocking:
                    if result is self:
                        new_exc = RuntimeError(
                            f'Task cannot await on itself: {self!r}')
                        self._loop.call_soon(
                            self.__step, new_exc)  # Pystachy port: no context
                    else:
                        result._asyncio_future_blocking = False
                        result.add_done_callback(
                            self.__wakeup)  # Pystachy port: no context
                        self._fut_waiter = result
                        if self._must_cancel:
                            if self._fut_waiter.cancel(
                                    msg=self._cancel_message):
                                self._must_cancel = False
                else:
                    new_exc = RuntimeError(
                        f'yield was used instead of yield from '
                        f'in task {self!r} with {result!r}')
                    self._loop.call_soon(
                        self.__step, new_exc)  # Pystachy port: no context

            else:  # Pystachy port: (result is None: a coroutine yields None)
                # Bare yield relinquishes control for one event loop iteration.
                self._loop.call_soon(self.__step)  # Pystachy port: no context
            # Pystachy port: no generator or other value that a coroutine yields

    def __wakeup(self, future: futures.Future) -> None:  # Pystachy port: annotated
        try:
            # Pystachy port: the checks of future.result(), which gives each class's result
            future._pystachy_check_result()
        except BaseException as exc:
            # This may also be a cancellation.
            self.__step(exc)
        else:
            # Don't pass the value of `future.result()` explicitly,
            # as `Future.__iter__` and `Future.__await__` don't need it.
            # If we call `_step(value, None)` instead of `_step()`,
            # Python eval loop would use `.send(value)` method call,
            # instead of `__next__()`, which is slower for futures
            # that return non-generator iterators from their `__iter__`.
            self.__step()


_PyTask = Task


# Pystachy port: no _asyncio (the C accelerator)


def create_task(coro, *, name: str | None = None):  # Pystachy port: annotated, no context
    """Schedule the execution of a coroutine object in a spawn task.

    Return a Task object.
    """
    loop = events.get_running_loop()
    task = loop.create_task(coro, name=name)  # Pystachy port: no context

    return task


# wait() and as_completed() similar to those in PEP 3148.

# Pystachy port: concurrent.futures' values
FIRST_COMPLETED = 'FIRST_COMPLETED'
FIRST_EXCEPTION = 'FIRST_EXCEPTION'
ALL_COMPLETED = 'ALL_COMPLETED'


async def wait(fs, *, timeout=None, return_when=ALL_COMPLETED):
    """Wait for the Futures or Tasks given by fs to complete.

    The fs iterable must not be empty.

    Returns two sets of Future: (done, pending).

    Usage:

        done, pending = await asyncio.wait(fs)

    Note: This does not raise TimeoutError! Futures that aren't done
    when the timeout occurs are returned in the second set.
    """
    if futures.isfuture(fs) or coroutines.iscoroutine(fs):
        raise TypeError(f"expect a list of futures, not {type(fs).__name__}")
    if not fs:
        raise ValueError('Set of Tasks/Futures is empty.')
    if return_when not in (FIRST_COMPLETED, FIRST_EXCEPTION, ALL_COMPLETED):
        raise ValueError(f'Invalid return_when value: {return_when}')

    fset = set(fs)  # Pystachy port: a name of its own for the set (fs keeps its type)

    # Pystachy port: no coroutines, which have no hash() here, so that set() of them is an error
    # at compile time

    loop = events.get_running_loop()
    return await _wait(fset, timeout, return_when, loop)


def _release_waiter(waiter: futures.Future) -> None:  # Pystachy port: annotated, no other arguments
    if not waiter.done():
        waiter.set_result(None)


async def wait_for(fut, timeout):
    """Wait for the single Future or coroutine to complete, with timeout.

    Returns result of the Future or coroutine.  When a timeout occurs,
    it cancels fut and raises TimeoutError.  To prevent fut from being
    cancelled, wrap it in shield().

    If the wait is cancelled, fut is also cancelled.

    If fut suppresses the cancellation and returns a value instead,
    that value is returned.

    This function is a coroutine.
    """
    # The special case for timeout <= 0 is for the following case:
    #
    # async def test_waitfor():
    #     func_started = False
    #
    #     async def func():
    #         nonlocal func_started
    #         func_started = True
    #
    #     try:
    #         await asyncio.wait_for(func(), 0)
    #     except asyncio.TimeoutError:
    #         assert not func_started
    #     else:
    #         assert False
    #
    # asyncio.run(test_waitfor())


    if timeout is not None and timeout <= 0:
        task = ensure_future(fut)  # Pystachy port: a name of its own, for the task's type

        if task.done():
            return task.result()

        await _cancel_and_wait(task)
        try:
            return task.result()
        except exceptions.CancelledError as exc:
            raise TimeoutError from exc

    async with timeouts.timeout(timeout):
        return await fut

# Pystachy port: no _wait() (wait())


async def _wait(fs, timeout, return_when, loop: "base_events.BaseEventLoop"):  # Pystachy port: annotated
    """Internal helper for wait().

    The fs argument must be a collection of Futures.
    """
    assert fs, 'Set of Futures is empty.'
    waiter = loop.create_future()
    timeout_handle: "events.TimerHandle | None" = None  # Pystachy port: annotated
    if timeout is not None:
        timeout_handle = loop.call_later(timeout, _release_waiter, waiter)
    counter = len(fs)

    def _on_completion(f: futures.Future) -> None:  # Pystachy port: annotated
        nonlocal counter
        counter -= 1
        if (counter <= 0 or
            return_when == FIRST_COMPLETED or
            return_when == FIRST_EXCEPTION and (not f.cancelled() and
                                                f.exception() is not None)):
            if timeout_handle is not None:
                timeout_handle.cancel()
            if not waiter.done():
                waiter.set_result(None)

    for f in fs:
        f.add_done_callback(_on_completion)

    try:
        await waiter
    finally:
        if timeout_handle is not None:
            timeout_handle.cancel()
        for f in fs:
            f.remove_done_callback(_on_completion)

    # Pystachy port: the two sets made by comprehensions, which give them the futures' type, as
    # the loop that adds each to one of them
    done = {f for f in fs if f.done()}
    pending = {f for f in fs if not f.done()}
    return done, pending


async def _cancel_and_wait(fut):
    """Cancel the *fut* future or task and wait until it completes."""

    loop = events.get_running_loop()
    waiter = loop.create_future()

    # Pystachy port: a function of its own, for functools.partial(_release_waiter, waiter)
    def cb(f: futures.Future) -> None:
        _release_waiter(waiter)
    fut.add_done_callback(cb)

    try:
        fut.cancel()
        # We cannot wait on *fut* directly to make
        # sure _cancel_and_wait itself is reliably cancellable.
        await waiter
    finally:
        fut.remove_done_callback(cb)


class _AsCompletedIterator:
    """Iterator of awaitables representing tasks of asyncio.as_completed.

    As an asynchronous iterator, iteration yields futures as they finish. As a
    plain iterator, new coroutines are yielded that will return or raise the
    result of the next underlying future to complete.
    """
    # Pystachy port: a class template of the awaitables' type. Its queue holds the index of each
    # done future in _futs, and -1 for the timeout's sentinel, where CPython's holds the future
    # and None (a Queue names its items' type); _todo marks which futures are still to be done
    # (CPython's set), _todo_count how many

    def __init__(self, aws, timeout) -> None:
        self._done = queues.Queue[int]()  # Pystachy port: (see above)
        self._timeout_handle: "events.TimerHandle | None" = None  # Pystachy port: annotated
        loop = events.get_event_loop()
        # Pystachy port: each awaitable once, found by identity (a coroutine has no hash()), in
        # their order, where CPython makes a set of them
        futs = []
        for i, aw in enumerate(aws):
            first = 0
            while aws[first] is not aw:
                first += 1
            if first == i:
                futs.append(ensure_future(aw, loop=loop))
        self._futs = futs
        self._todo = [True for f in futs]
        self._todo_count = len(futs)
        # Pystachy port: each future's own done callback, which knows its index (see _completion())
        self._callbacks = [self._completion(i) for i in range(len(futs))]
        for i in range(len(futs)):
            futs[i].add_done_callback(self._callbacks[i])
        if futs and timeout is not None:
            self._timeout_handle = (
                loop.call_later(timeout, self._handle_timeout)
            )
        self._todo_left = len(futs)

    def __aiter__(self) -> Self:  # Pystachy port: annotated
        return self

    def __iter__(self) -> Self:  # Pystachy port: annotated
        return self

    async def __anext__(self):
        if not self._todo_left:
            raise StopAsyncIteration
        assert self._todo_left > 0
        self._todo_left -= 1
        return await self._wait_for_one()

    def __next__(self):
        if not self._todo_left:
            raise StopIteration
        assert self._todo_left > 0
        self._todo_left -= 1
        return self._wait_for_one_result()  # Pystachy port: (see _wait_for_one())

    def _handle_timeout(self) -> None:
        for i in range(len(self._futs)):  # Pystachy port: (see __init__)
            if self._todo[i]:
                self._futs[i].remove_done_callback(self._callbacks[i])  # Pystachy port: (see __init__)
                self._done.put_nowait(-1)  # Sentinel for _wait_for_one().
                self._todo[i] = False
        self._todo_count = 0

    def _completion(self, i: int) -> "Callable[[futures.Future], None]":
        # Pystachy port: the done callback of _futs[i], which _handle_completion() takes as the
        # index of the future done: its argument is the future that holds the result, which is
        # a shield's or a gathering's outer future where CPython's is the awaitable itself
        def done(f: futures.Future) -> None:
            self._handle_completion(i)
        return done

    def _handle_completion(self, i: int) -> None:  # Pystachy port: (see _completion())
        if not self._todo_count:
            return  # _handle_timeout() was here first.
        self._todo[i] = False
        self._todo_count -= 1
        self._done.put_nowait(i)
        if not self._todo_count and self._timeout_handle is not None:
            self._timeout_handle.cancel()

    async def _wait_for_one(self):
        # Wait for the next future to be done and return it unless resolve is
        # set, in which case return either the result of the future or raise
        # an exception.
        # Pystachy port: resolve is _wait_for_one_result(), as what each returns has a type of
        # its own
        i = await self._done.get()
        if i < 0:
            # Dummy value from _handle_timeout().
            raise exceptions.TimeoutError
        return self._futs[i]

    async def _wait_for_one_result(self):
        # Pystachy port: _wait_for_one(resolve=True)
        f = await self._wait_for_one()
        return f.result()


def as_completed(fs, *, timeout=None):
    """Create an iterator of awaitables or their results in completion order."""
    # Pystachy port: a future or coroutine is no iterable of awaitables, as inspect.isawaitable()
    # finds it
    if futures.isfuture(fs) or coroutines.iscoroutine(fs):
        raise TypeError(
            f"expects an iterable of awaitables, not {type(fs).__name__}"
        )

    return _AsCompletedIterator(fs, timeout)


class _PystachySleep0:
    """Skip one event loop run cycle.

    This is a private helper for 'asyncio.sleep()', used
    when the 'delay' is set to 0.  It uses a bare 'yield'
    expression (which Task.__step knows how to handle)
    instead of creating a Future object.
    """
    # Pystachy port: an awaitable object, for the generator that @types.coroutine makes
    # awaitable

    def __await__(self):
        yield


async def sleep(delay, result=None):
    """Coroutine that completes after a given time (in seconds)."""
    if delay <= 0:
        await _PystachySleep0()
        return result

    if math.isnan(delay):
        raise ValueError("Invalid delay: NaN (not a number)")

    loop = events.get_running_loop()
    future = loop.create_future()
    # Pystachy port: the future's result is None, and sleep() returns result after it
    h = loop.call_later(delay,
                        futures._set_result_unless_cancelled,
                        future, None)
    try:
        await future
        return result
    finally:
        h.cancel()


def ensure_future(coro_or_future, *, loop: "base_events.BaseEventLoop | None" = None):  # Pystachy port: annotated
    """Wrap a coroutine or an awaitable in a future.

    If the argument is a Future, it is returned directly.
    """
    # Pystachy port: the static type of coro_or_future decides what compiles: a future's
    # isinstance() test (isfuture()), which a coroutine fails at compile time, and
    # lib/_pystachy_coro.py's ensure(), which wraps a coroutine in a task, closing the
    # coroutine where create_task() raises RuntimeError, and returns a future as it is; an
    # awaitable of another class is not supported (inspect.isawaitable())
    if isinstance(coro_or_future, _PystachyGathering):
        return coro_or_future  # Pystachy port: what gather() returns (see _PystachyGathering)
    if isinstance(coro_or_future, _PystachyShield):
        return coro_or_future  # Pystachy port: what shield() returns, CPython's outer future (see _PystachyShield)
    if isinstance(coro_or_future, futures.Future):
        if loop is not None and loop is not futures._get_loop(coro_or_future):
            raise ValueError('The future belongs to a different loop than '
                            'the one specified as the loop argument')
        return coro_or_future
    if not coroutines.iscoroutine(coro_or_future):
        raise TypeError('An asyncio.Future, a coroutine or an awaitable '
                        'is required')

    if loop is None:
        loop = events.get_event_loop()
    return _pystachy_coro.ensure(coro_or_future, loop)


class _GatheringFuture(futures.Future):
    """Helper for gather().

    This overrides cancel() to cancel all the children and act more
    like Task.cancel(), which doesn't immediately mark itself as
    cancelled.
    """

    # Pystachy port: annotated; the children are futures of any type, and the result is
    # _PystachyGathering's (below), a class template of the children's type, as a class template
    # derived from another class is not one of the types of tasks
    def __init__(self, children: list[futures.Future], *, loop: "base_events.BaseEventLoop | None") -> None:
        assert loop is not None
        super().__init__(loop=loop)
        self._children = children
        self._cancel_requested = False

    def cancel(self, msg: str | None = None) -> bool:  # Pystachy port: annotated
        if self.done():
            return False
        ret = False
        for child in self._children:
            if child.cancel(msg=msg):
                ret = True
        if ret:
            # If any child tasks were actually cancelled, we should
            # propagate the cancellation request regardless of
            # *return_exceptions* argument.  See issue 32684.
            self._cancel_requested = True
        return ret


class _PystachyGathering:
    # Pystachy port: what gather() returns, its _GatheringFuture with the list of the children's
    # results, which this class template of the children's type holds; its methods are the
    # future's, and its result() and await give the list

    def __init__(self, outer: _GatheringFuture, children) -> None:
        self._outer = outer
        self._children = children
        self._results = None

    def __repr__(self) -> str:
        return repr(self._outer)

    def result(self):
        self._outer._pystachy_check_result()
        r = self._results
        assert r is not None
        return r

    def __await__(self):
        outer = self._outer
        if not outer.done():
            outer._asyncio_future_blocking = True
            futures._pystachy_blocking.append(outer)
            yield  # This tells Task to wait for completion.
        if not outer.done():
            raise RuntimeError("await wasn't used with future")
        return self.result()  # May raise too.

    def get_loop(self) -> "base_events.BaseEventLoop":
        return self._outer.get_loop()

    def cancel(self, msg: str | None = None) -> bool:
        return self._outer.cancel(msg)

    def cancelled(self) -> bool:
        return self._outer.cancelled()

    def done(self) -> bool:
        return self._outer.done()

    def exception(self) -> BaseException | None:
        return self._outer.exception()

    def add_done_callback(self, fn: "Callable[[futures.Future], None]") -> None:
        self._outer.add_done_callback(fn)

    def remove_done_callback(self, fn: "Callable[[futures.Future], None]") -> int:
        return self._outer.remove_done_callback(fn)


def gather(*coros_or_futures, return_exceptions=False):
    """Return a future aggregating results from the given coroutines/futures.

    Coroutines will be wrapped in a future and scheduled in the event
    loop. They will not necessarily be scheduled in the same order as
    passed in.

    All futures must share the same event loop.  If all the tasks are
    done successfully, the returned future's result is the list of
    results (in the order of the original sequence, not necessarily
    the order of results arrival).  If *return_exceptions* is True,
    exceptions in the tasks are treated the same as successful
    results, and gathered in the result list; otherwise, the first
    raised exception will be immediately propagated to the returned
    future.

    Cancellation: if the outer Future is cancelled, all children (that
    have not completed yet) are also cancelled.  If any child is
    cancelled, this is treated as if it raised CancelledError --
    the outer Future is *not* cancelled in this case.  (This is to
    prevent the cancellation of one child to cause other children to
    be cancelled.)

    If *return_exceptions* is False, cancelling gather() after it
    has been marked done won't cancel any submitted awaitables.
    For instance, gather can be marked done after propagating an
    exception to the caller, therefore, calling ``gather.cancel()``
    after catching an exception (raised by one of the awaitables) from
    gather won't cancel any other awaitables.
    """
    # Pystachy port: no return_exceptions=True, whose list holds results and exceptions
    if return_exceptions:
        raise NotImplementedError("asyncio.gather(return_exceptions=True) is not supported yet: catch the exceptions in the coroutines, and return them in their results")
    if not coros_or_futures:
        # Pystachy port: not supported (the list's items have no type)
        raise NotImplementedError("asyncio.gather() of no awaitables is not supported yet")
    return _pystachy_gather(coros_or_futures, return_exceptions)  # Pystachy port: (below)


def _pystachy_gather_list(coros_or_futures, return_exceptions=False):
    # Pystachy port: gather(*aws) of a list aws, which the compiler calls with the list
    # (specs.STAR_LISTS), where CPython's * puts its items in a tuple: _pystachy_gather() reads
    # them only while this call runs, which runs no code of the program, so later changes to the
    # list change nothing; an empty list gives CPython's [] (its items' type is the list's), in a
    # gathering of no children
    if return_exceptions:
        raise NotImplementedError("asyncio.gather(return_exceptions=True) is not supported yet: catch the exceptions in the coroutines, and return them in their results")
    if not coros_or_futures:
        loop = events.get_event_loop()
        children = [ensure_future(arg, loop=loop) for arg in coros_or_futures]
        outer = _GatheringFuture([child for child in children], loop=loop)
        gathering = _PystachyGathering(outer, children)
        gathering._results = [child.result() for child in children]
        outer.set_result(None)
        return gathering
    return _pystachy_gather(coros_or_futures, return_exceptions)


def _pystachy_gather(coros_or_futures, return_exceptions):
    # Pystachy port: the rest of gather(), for its tuple of awaitables or a list's copy

    # Pystachy port: the children and outer are made before _done_callback(), which reads them
    # where it is defined, and which is added to the children after, where CPython adds it to
    # each as it makes it: what calls _done_callback() runs later, in the loop's callbacks
    # Pystachy port: for each arg, the index of its future in futs, where CPython's dict maps each
    # arg to its future: an arg is matched by identity, as a coroutine has no id() or hash()
    arg_to_fut: list[int] = []
    children = []
    nfuts = 0
    nfinished = 0
    done_futs = []
    loop: "base_events.BaseEventLoop | None" = None  # Pystachy port: annotated
    futs = []  # Pystachy port: each child once, in order (see above)
    # Pystachy port: (see arg_to_fut) the awaitables have one type, as a loop over them takes
    for i, arg in enumerate(coros_or_futures):
        first = 0
        while coros_or_futures[first] is not arg:
            first += 1
        if first == i:
            fut = ensure_future(arg, loop=loop)
            if loop is None:
                loop = futures._get_loop(fut)
            # Pystachy port: no _log_destroy_pending (no __del__)

            nfuts += 1
            arg_to_fut.append(len(futs))  # Pystachy port: (see arg_to_fut)
            futs.append(fut)  # Pystachy port: (see above)

        else:
            # There's a duplicate Future object in coros_or_futures.
            arg_to_fut.append(arg_to_fut[first])  # Pystachy port: (see arg_to_fut)
            fut = futs[arg_to_fut[first]]

        children.append(fut)

    # Pystachy port: the children as futures of any type, and what gather() returns (see
    # _PystachyGathering)
    outer = _GatheringFuture([child for child in children], loop=loop)
    gathering = _PystachyGathering(outer, children)

    def _done_callback(fut: futures.Future) -> None:  # Pystachy port: annotated
        nonlocal nfinished
        nfinished += 1

        if outer.done():  # Pystachy port: (outer is made before this function)
            if not fut.cancelled():
                # Mark exception retrieved.
                fut.exception()
            return

        if not return_exceptions:
            if fut.cancelled():
                # Check if 'fut' is cancelled first, as
                # 'fut.exception()' will *raise* a CancelledError
                # instead of returning it.
                exc = futures._pystachy_exception(fut._make_cancelled_error())  # Pystachy port: (futures.py)
                outer.set_exception(exc)
                return
            else:
                exc = fut.exception()
                if exc is not None:
                    outer.set_exception(exc)
                    return

        if nfinished == nfuts:
            # All futures are done; create a list of results
            # and set it to the 'outer' future.
            # Pystachy port: each child has a result, which return_exceptions=False, the only
            # one supported, leaves (the first exception or cancellation set outer's
            # exception); a comprehension, whose list takes the results' type, also None
            try:
                results = [child.result() for child in children]
            except OverflowError as exc:
                # Pystachy port: a result past 64 bits, which a task of lib/ cannot hold where a
                # module opts in to promoting ints (lib/compatibility.md#asyncio): the error
                # that awaiting the task raises, where CPython's results are all there
                outer.set_exception(exc)
                return

            if outer._cancel_requested:
                # If gather is being cancelled we must propagate the
                # cancellation regardless of *return_exceptions* argument.
                # See issue 32684.
                exc = futures._pystachy_exception(children[-1]._make_cancelled_error())  # Pystachy port: (the loop's last fut; futures.py)
                outer.set_exception(exc)
            else:
                gathering._results = results  # Pystachy port: (see _PystachyGathering)
                outer.set_result(None)

    # Pystachy port: (see above)
    for fut in futs:
        if fut.done():
            done_futs.append(fut)
        else:
            fut.add_done_callback(_done_callback)

    # Run done callbacks after GatheringFuture created so any post-processing
    # can be performed at this point
    # optimization: in the special case that *all* futures finished eagerly,
    # this will effectively complete the gather eagerly, with the last
    # callback setting the result (or exception) on outer before returning it
    for fut in done_futs:
        _done_callback(fut)
    return gathering  # Pystachy port: (see _PystachyGathering)


def _pystachy_gather_children(kids: list[futures.Future], held, results):
    # Pystachy port: the rest of gather() for awaitables that _pystachy_gather()'s loop over one
    # type cannot take: of different types (a task beside a coroutine, a shield beside one), or of
    # one that is no future (shields, gatherings). The compiler made each a future at its own
    # type, in gather()'s order, a coroutine given twice once (calls.gen_mixed_gather), and calls
    # _pystachy_gather_mixed1() to _pystachy_gather_mixed8() (below) with them and their futures,
    # which CPython's gather() holds: a task or another future itself, a shield's or a
    # gathering's outer future (the object CPython's shield() and gather() return). kids holds
    # those futures, held the children, which the gathering keeps (a class template of their
    # types, apart from a gathering of one type's), and results() reads their results at their
    # own types, where _pystachy_gather() reads its children's. A future given twice is waited
    # for once, as gather()'s arg_to_fut finds it
    children: list[futures.Future] = []
    nfuts = 0
    nfinished = 0
    done_futs: list[futures.Future] = []
    loop: "base_events.BaseEventLoop | None" = None
    futs: list[futures.Future] = []
    for i, fut in enumerate(kids):
        first = 0
        while kids[first] is not fut:
            first += 1
        if first == i:
            if loop is None:
                loop = futures._get_loop(fut)
            nfuts += 1
            futs.append(fut)
        children.append(fut)

    outer = _GatheringFuture([child for child in children], loop=loop)
    gathering = _PystachyGathering(outer, held)

    def _done_callback(fut: futures.Future) -> None:
        nonlocal nfinished
        nfinished += 1

        if outer.done():
            if not fut.cancelled():
                # Mark exception retrieved.
                fut.exception()
            return

        if fut.cancelled():
            # Check if 'fut' is cancelled first, as
            # 'fut.exception()' will *raise* a CancelledError
            # instead of returning it.
            exc = futures._pystachy_exception(fut._make_cancelled_error())
            outer.set_exception(exc)
            return
        else:
            exc = fut.exception()
            if exc is not None:
                outer.set_exception(exc)
                return

        if nfinished == nfuts:
            # All futures are done; create a list of results
            # and set it to the 'outer' future.
            try:
                res = results()
            except OverflowError as exc:
                # (a result past 64 bits: see _pystachy_gather())
                outer.set_exception(exc)
                return

            if outer._cancel_requested:
                # If gather is being cancelled we must propagate the
                # cancellation regardless of *return_exceptions* argument.
                # See issue 32684.
                exc = futures._pystachy_exception(children[-1]._make_cancelled_error())
                outer.set_exception(exc)
            else:
                gathering._results = res
                outer.set_result(None)

    for fut in futs:
        if fut.done():
            done_futs.append(fut)
        else:
            fut.add_done_callback(_done_callback)

    # Run done callbacks after GatheringFuture created so any post-processing
    # can be performed at this point
    for fut in done_futs:
        _done_callback(fut)
    return gathering


# Pystachy port: gather() of N children k1, ..., kN and their futures f1, ..., fN, which
# _pystachy_gather_children() takes (above); the results' list is a comprehension's, as
# _pystachy_gather()'s is, which also takes results that are all None
def _pystachy_gather_mixed1(k1, f1):
    return _pystachy_gather_children([f1], (k1,), lambda: [r for r in (k1.result(),)])


def _pystachy_gather_mixed2(k1, k2, f1, f2):
    return _pystachy_gather_children([f1, f2], (k1, k2), lambda: [r for r in (k1.result(), k2.result())])


def _pystachy_gather_mixed3(k1, k2, k3, f1, f2, f3):
    return _pystachy_gather_children([f1, f2, f3], (k1, k2, k3), lambda: [r for r in (k1.result(), k2.result(), k3.result())])


def _pystachy_gather_mixed4(k1, k2, k3, k4, f1, f2, f3, f4):
    return _pystachy_gather_children([f1, f2, f3, f4], (k1, k2, k3, k4), lambda: [r for r in (k1.result(), k2.result(), k3.result(), k4.result())])


def _pystachy_gather_mixed5(k1, k2, k3, k4, k5, f1, f2, f3, f4, f5):
    return _pystachy_gather_children([f1, f2, f3, f4, f5], (k1, k2, k3, k4, k5), lambda: [r for r in (k1.result(), k2.result(), k3.result(), k4.result(), k5.result())])


def _pystachy_gather_mixed6(k1, k2, k3, k4, k5, k6, f1, f2, f3, f4, f5, f6):
    return _pystachy_gather_children([f1, f2, f3, f4, f5, f6], (k1, k2, k3, k4, k5, k6), lambda: [r for r in (k1.result(), k2.result(), k3.result(), k4.result(), k5.result(), k6.result())])


def _pystachy_gather_mixed7(k1, k2, k3, k4, k5, k6, k7, f1, f2, f3, f4, f5, f6, f7):
    return _pystachy_gather_children([f1, f2, f3, f4, f5, f6, f7], (k1, k2, k3, k4, k5, k6, k7), lambda: [r for r in (k1.result(), k2.result(), k3.result(), k4.result(), k5.result(), k6.result(), k7.result())])


def _pystachy_gather_mixed8(k1, k2, k3, k4, k5, k6, k7, k8, f1, f2, f3, f4, f5, f6, f7, f8):
    return _pystachy_gather_children([f1, f2, f3, f4, f5, f6, f7, f8], (k1, k2, k3, k4, k5, k6, k7, k8), lambda: [r for r in (k1.result(), k2.result(), k3.result(), k4.result(), k5.result(), k6.result(), k7.result(), k8.result())])


class _PystachyShield:
    # Pystachy port: what shield() returns, CPython's outer future, which a future of the loop
    # holds with none of the inner's result (a future a program makes holds None); a class
    # template of the inner's type, whose result() and await give the inner's result once the
    # outer has finished without being cancelled. Its methods are the outer future's

    def __init__(self, outer: futures.Future, inner) -> None:
        self._outer = outer
        self._inner = inner

    def __repr__(self) -> str:
        return repr(self._outer)

    def result(self):
        self._outer._pystachy_check_result()
        return self._inner.result()

    def __await__(self):
        outer = self._outer
        if not outer.done():
            outer._asyncio_future_blocking = True
            futures._pystachy_blocking.append(outer)
            yield  # This tells Task to wait for completion.
        if not outer.done():
            raise RuntimeError("await wasn't used with future")
        return self.result()  # May raise too.

    def get_loop(self) -> "base_events.BaseEventLoop":
        return self._outer.get_loop()

    def cancel(self, msg: str | None = None) -> bool:
        return self._outer.cancel(msg)

    def cancelled(self) -> bool:
        return self._outer.cancelled()

    def done(self) -> bool:
        return self._outer.done()

    def exception(self) -> BaseException | None:
        return self._outer.exception()

    def add_done_callback(self, fn: "Callable[[futures.Future], None]") -> None:
        self._outer.add_done_callback(fn)

    def remove_done_callback(self, fn: "Callable[[futures.Future], None]") -> int:
        return self._outer.remove_done_callback(fn)


def shield(arg):
    """Wait for a future, shielding it from cancellation."""
    inner = ensure_future(arg)
    # Pystachy port: no shortcut that gives inner itself where it is done, as shield() gives one
    # type: the outer then finishes as inner did, at once (below)
    loop = inner.get_loop()  # Pystachy port: also of a shield's or a gathering's (futures._get_loop)
    outer = loop.create_future()

    # Pystachy port: the callback reads inner itself, which CPython's is given: a shield's or a
    # gathering's callback is given its outer future, and inner may be one
    def _inner_done_callback(done: futures.Future) -> None:  # Pystachy port: annotated
        if outer.cancelled():
            if not inner.cancelled():
                # Mark inner's result as retrieved.
                inner.exception()
            return

        if inner.cancelled():
            outer.cancel()
        else:
            exc = inner.exception()
            if exc is not None:
                outer.set_exception(exc)
            else:
                outer.set_result(None)  # Pystachy port: inner keeps its result (_PystachyShield)

    def _outer_done_callback(outer: futures.Future) -> None:  # Pystachy port: annotated
        if not inner.done():
            inner.remove_done_callback(_inner_done_callback)

    if inner.done():
        _inner_done_callback(outer)  # Pystachy port: (see above: its argument is not read)
    else:
        inner.add_done_callback(_inner_done_callback)
        outer.add_done_callback(_outer_done_callback)
    return _PystachyShield(outer, inner)  # Pystachy port: (see _PystachyShield)


def run_coroutine_threadsafe(coro, loop):
    """Submit a coroutine object to a given event loop."""
    # Pystachy port: not supported
    raise NotImplementedError("asyncio.run_coroutine_threadsafe() is not supported: a Pystachy program runs one thread")


def create_eager_task_factory(custom_task_constructor):
    """Create a function suitable for use as a task factory on an event-loop."""
    # Pystachy port: not supported
    raise NotImplementedError("eager tasks are not supported: use asyncio.create_task()")


def eager_task_factory(loop, coro, *, name=None, context=None):
    # Pystachy port: a function that raises, for create_eager_task_factory(Task)
    raise NotImplementedError("eager tasks are not supported: use asyncio.create_task()")


# Collectively these two sets hold references to the complete set of active
# tasks. Eagerly executed tasks use a faster regular set as an optimization
# but may graduate to a WeakSet if the task blocks on IO.
# Pystachy port: a set of the tasks that are not done (see all_tasks()), and no eager tasks
_scheduled_tasks: set[_PystachyTaskBase] = set()

# Dictionary containing tasks that are currently active in
# all running event loops.  {EventLoop: Task}
_current_tasks: "dict[base_events.BaseEventLoop, _PystachyTaskBase]" = {}  # Pystachy port: annotated


def _register_task(task: _PystachyTaskBase) -> None:  # Pystachy port: annotated
    """Register an asyncio Task scheduled to run on an event loop."""
    _scheduled_tasks.add(task)
# Pystachy port: no _register_eager_task() (eager tasks)


def _enter_task(loop: "base_events.BaseEventLoop", task: _PystachyTaskBase) -> None:  # Pystachy port: annotated
    current_task = _current_tasks.get(loop)
    if current_task is not None:
        raise RuntimeError(f"Cannot enter into task {task!r} while another "
                           f"task {current_task!r} is being executed.")
    _current_tasks[loop] = task


def _leave_task(loop: "base_events.BaseEventLoop", task: _PystachyTaskBase) -> None:  # Pystachy port: annotated
    current_task = _current_tasks.get(loop)
    if current_task is not task:
        raise RuntimeError(f"Leaving task {task!r} does not match "
                           f"the current task {current_task!r}.")
    del _current_tasks[loop]


def _swap_current_task(loop: "base_events.BaseEventLoop", task: _PystachyTaskBase | None) -> _PystachyTaskBase | None:  # Pystachy port: annotated
    prev_task = _current_tasks.get(loop)
    if task is None:
        del _current_tasks[loop]
    else:
        _current_tasks[loop] = task
    return prev_task


def _unregister_task(task: _PystachyTaskBase) -> None:  # Pystachy port: annotated
    """Unregister a completed, scheduled Task."""
    _scheduled_tasks.discard(task)
# Pystachy port: no _unregister_eager_task() (eager tasks)


_py_current_task = current_task
_py_register_task = _register_task
_py_unregister_task = _unregister_task
_py_enter_task = _enter_task
_py_leave_task = _leave_task
_py_swap_current_task = _swap_current_task


# Pystachy port: no _asyncio (the C accelerator)
