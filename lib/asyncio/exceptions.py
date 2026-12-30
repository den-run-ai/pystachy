"""asyncio exceptions."""

# Pystachy port of CPython 3.13.16's Lib/asyncio/exceptions.py (lib/provenance.md): the
# arguments of IncompleteReadError and LimitOverrunError are annotated, and there is no
# __reduce__() (no pickle), and builtins gives the module its TimeoutError. Each change is marked
# "Pystachy port".


__all__ = ('BrokenBarrierError',
           'CancelledError', 'InvalidStateError', 'TimeoutError',
           'IncompleteReadError', 'LimitOverrunError',
           'SendfileNotAvailableError')

from builtins import TimeoutError  # Pystachy port: (see TimeoutError below)


class CancelledError(BaseException):
    """The Future or Task was cancelled."""


# Pystachy port: no TimeoutError = TimeoutError, a local alias for the standard exception, which
# builtins gives the module (see the imports)


class InvalidStateError(Exception):
    """The operation is not allowed in this state."""


class SendfileNotAvailableError(RuntimeError):
    """Sendfile syscall is not available.

    Raised if OS does not support sendfile syscall for given socket or
    file type.
    """


class IncompleteReadError(EOFError):
    """
    Incomplete read error. Attributes:

    - partial: read bytes string before the end of stream was reached
    - expected: total number of expected bytes (or None if unknown)
    """
    def __init__(self, partial: bytes, expected: int | None) -> None:  # Pystachy port: annotated
        r_expected = 'undefined' if expected is None else repr(expected)
        super().__init__(f'{len(partial)} bytes read on a total of '
                         f'{r_expected} expected bytes')
        self.partial = partial
        self.expected = expected
    # Pystachy port: no __reduce__() (no pickle)


class LimitOverrunError(Exception):
    """Reached the buffer limit while looking for a separator.

    Attributes:
    - consumed: total number of to be consumed bytes.
    """
    def __init__(self, message: str, consumed: int) -> None:  # Pystachy port: annotated
        super().__init__(message)
        self.consumed = consumed
    # Pystachy port: no __reduce__() (no pickle)


class BrokenBarrierError(RuntimeError):
    """Barrier is broken by barrier.abort() call."""
