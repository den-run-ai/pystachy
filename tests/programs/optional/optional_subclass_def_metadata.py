# The importlib.metadata idiom with a function defined first (#1504): version() raises
# PackageNotFoundError, a subclass of ModuleNotFoundError, for a package that is not installed, and
# the except clause catches it as in CPython although a def statement precedes the call.
try:
    from importlib.metadata import version

    def describe() -> str:
        return "pkg " + __version__

    __version__ = version("pystachy-surely-not-installed-test-package")
except ImportError:
    __version__ = "unknown"
print(__version__, describe())
