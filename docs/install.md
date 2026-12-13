# Installation

Choose a native release package, the Docker image, a GitHub source install with
pip or uv, or a manual source build. The compiler uses **LLVM 18 on Linux /
LLVM 20 on macOS** ([other releases](#other-llvm-releases)). Docker includes LLVM,
and GitHub source installs can fetch it on first use. The native release package and
Docker image run the compiler without Python.

## Native release packages

Download the matching archive and `SHA256SUMS` from
[GitHub Releases](https://github.com/den-run-ai/pystachy/releases). Check that
version's notes for known issues and platform-specific requirements.

| Package target | Requirements |
|---|---|
| `linux-x86_64` | Ubuntu 24.04 or compatible Linux with glibc 2.39+, LLVM 18 |
| `linux-aarch64` | 64-bit little-endian ARM Linux, Ubuntu 24.04 or compatible glibc 2.39+, LLVM 18 |
| `macos-arm64` | Apple Silicon, macOS 15+, Xcode Command Line Tools, LLVM 20 |

The Linux ARM64 archive uses the spelling `aarch64`; Docker calls the same
architecture `arm64`.

Install the toolchain once:

```sh
# Ubuntu
sudo apt update
sudo apt install clang-18 llvm-18 llvm-18-runtime

# macOS
brew install llvm@20
```

Check the downloaded archive's entry in `SHA256SUMS` (`sha256sum` on Linux,
`shasum -a 256` on macOS), then extract it. For example, with a Linux archive:

```sh
tar -xzf pystachy-VERSION-linux-x86_64.tar.gz
mkdir -p "$HOME/.local/bin"
mv pystachy-VERSION-linux-x86_64 "$HOME/.local/pystachy-VERSION"
ln -sfn "$HOME/.local/pystachy-VERSION/bin/pystachy" "$HOME/.local/bin/pystachy"
export PATH="$HOME/.local/bin:$PATH"
pystachy run demo.py
```

Replace `VERSION` with the release tag and use your platform's archive name.
Keep the complete extracted directory: it contains the
runtime and libraries alongside the compiler. The directory can be moved, and its
launcher resolves symlinks. `manifest.json` records the source commit and file hashes.
Check the installed release and commit with `pystachy --version` or `pystachy -V`;
this command works without LLVM or Python.

## Docker

The multiarchitecture image targets **Linux amd64 and arm64**. Docker selects the
host's architecture, including native Linux containers on Apple Silicon. Use the
image name and published version from the release notes:

```sh
IMAGE=DOCKERHUB_NAMESPACE/pystachy:VERSION
docker run --rm "$IMAGE" --version
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD:/work" "$IMAGE" run demo.py
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD:/work" "$IMAGE" build demo.py -o demo
```

The generated executable targets Linux, even on Docker Desktop. Run it in the image
when your host is macOS:

```sh
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD:/work" --entrypoint /work/demo "$IMAGE"
```

The image includes LLVM 18, the native compiler and its libraries; runtime caches go
to `/tmp` unless `PYSTACHY_CACHE` is overridden. Release tags identify a tested source
commit. `latest` advances only for stable releases; prereleases use explicit version tags.

## Install from GitHub with pip or uv

Installing from GitHub requires Git and Python 3.11+. The installed command runs
the compiler under Python. On Ubuntu 24.04 x86-64/ARM64 and macOS 15+
Apple Silicon, the first compile downloads and verifies a pinned LLVM toolchain
without administrator access. Ubuntu uses LLVM 18.1.3 from the Ubuntu
snapshot archive (about 70 MB), falling back to Ubuntu's architecture-specific
archive on a transient network failure. Both endpoints must match the same pinned
package SHA-256; three total attempts per package are shared across them. Checksum, certificate
and local file errors stop immediately. macOS uses LLVM 20.1.8 from the LLVM release
archive (about 1.45 GB). Ubuntu needs the host C toolchain (`build-essential`)
and shared libraries (`libedit2`, `libffi8`, `libxml2`). macOS needs the Xcode
Command Line Tools.

On other x86-64 or ARM64 Linux with glibc 2.28 or later, a host that has no complete LLVM
of its own downloads the [minimal LLVM 18.1.8 toolchain](llvm-toolchain.md#download) from this
repository's releases instead (about 27 MB, or 24 MB on ARM64). It needs the host's C toolchain and
`libstdc++`. A complete LLVM that [discovery](#check-or-prepare-dependencies) finds is
used as before, whatever its release. These hosts are outside full verification:
[measured](llvm-toolchain.md#measured) lists what ran on which distributions.

The download is shared across pip and uv in `$XDG_CACHE_HOME/pystachy/toolchains`
(default `~/.cache/pystachy/toolchains`). Use `PYSTACHY_LLVM_CACHE` to select a
different cache. Set `PYSTACHY_LLVM` to an existing LLVM `bin` directory to
use a host toolchain or work offline. Other platforms use the usual
[LLVM discovery](#check-or-prepare-dependencies). Ordinary AOT executables run
without Python or LLVM.

Choose a GitHub tag or a full commit SHA that includes the source package.
The GitHub URL is the package source for both commands.

```sh
PYSTACHY_REF=TAG_OR_COMMIT
PYSTACHY_SOURCE="pystachy @ git+https://github.com/den-run-ai/pystachy.git@${PYSTACHY_REF}"
```

With pip, use a virtual environment. On Ubuntu, install `python3-venv` if the
`venv` module is unavailable.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install "$PYSTACHY_SOURCE"
pystachy --version
```

With uv, install the command into an isolated tool environment.

```sh
uv tool install "$PYSTACHY_SOURCE"
pystachy --version
```

A pip or uv installation carries no Git metadata, so `pystachy --version` reports its
version with `commit unknown`; native archives and Docker images report the release commit.

If uv's command directory is missing from `PATH`, run `uv tool update-shell`
and open a new shell. To change the installed revision, rerun the first block
with the new tag or commit. Repeat the install command with `--force-reinstall`
for pip or `--reinstall` for uv. Remove the command with
`python -m pip uninstall pystachy` in the pip environment or `uv tool uninstall pystachy`.

## Build from source

Source builds need **Python 3.11+** to bootstrap and `make`, in addition to LLVM.
There are no pip dependencies for building or running the compiler. Ordinary AOT programs
run without Python; compiling new programs still requires LLVM.

The compiler runs under CPython 3.11 to 3.15, including the free-threaded 3.14t and 3.15t,
and emits the same IR for itself and its runtime under each: compiled programs keep CPython
3.13's semantics whichever interpreter runs the compiler. A daily workflow checks that IR, a
sample of programs and the [FFI](ffi.md) under each
([other CPython versions](testing.md#other-cpython-versions)).

## Ubuntu 24.04 (x86-64 or ARM64)

```sh
sudo apt update
sudo apt install git make python3 clang-18 llvm-18 llvm-18-runtime
git clone https://github.com/den-run-ai/pystachy
cd pystachy
make
make install
```

## macOS

On macOS 15 or later, install [Homebrew](https://brew.sh) and the Xcode Command Line Tools first
(`xcode-select --install` if they are missing). Then:

```sh
brew install llvm@20 python@3.13
git clone https://github.com/den-run-ai/pystachy
cd pystachy
make
make install
```

Homebrew's LLVM 20 is keg-only. Pystachy discovers its standard Intel and Apple Silicon
locations automatically, as well as Ubuntu's versioned toolchain. For a custom Homebrew
prefix, use `export PYSTACHY_LLVM="$(brew --prefix llvm@20)/bin"`.
`make` prefers `python3.13` when available, then `python3`; `make PY=/path/to/python`
selects a different bootstrap interpreter.

LLVM 20 supplies the Apple Silicon JIT's compact unwind registration; LLVM 18 remains
the Linux toolchain used by full verification.

The installation CI checks bootstrap, ordinary JIT/AOT, exceptions, files and garbage
collection on both Linux and macOS architectures. The full verification suite runs
independently on Linux x86-64 and ARM64, including experimental CPython
extension/embedding checks; see
[testing](testing.md) and [FFI](ffi.md).

To install or ship reusable libraries, use ordinary wheels with uv/pip and
`PYSTACHY_PATH`; see the [short package tutorial](../examples/package/README.md)
and [dependency/deployment guide](packages.md). The compiler installation stays the same.

## Run a program

`make` verifies that the self-compiled compiler and runtime reach a byte-identical IR
fixed point. `make install` puts the compiler in `~/.local/bin` and its runtime and
libraries in `~/.local/libexec/pystachy`. Add the command directory to your shell's `PATH`
once if needed (in `~/.bashrc` on Linux or `~/.zshrc` on macOS):

```sh
export PATH="$HOME/.local/bin:$PATH"
```

Save this as `demo.py`:

```python
def squares(n: int) -> int:
    return sum(i * i for i in range(n))


print(squares(1000))
```

```sh
python3 demo.py
pystachy run demo.py
pystachy build demo.py -o demo
./demo
```

Each prints `332833500`. You can also skip installation and use `./pystachy` from the
checkout. Before bootstrapping, use `python3 -m pystachy run demo.py` with Python 3.11+
on Ubuntu, or `python3.13 -m pystachy run demo.py` with Homebrew, to run the compiler
under CPython. [Compiler commands and settings](internals.md) covers other modes.

## Check or prepare dependencies

Run `pystachy doctor` to see the compiler version, runtime cache, LLVM search
directory, the five tools' versions and Clang's target triple. It exits with 1
if a tool cannot report a version or the tools have different major versions.
For pip and uv installations it also shows whether the managed LLVM is cached
or pending download, when applicable. An incomplete managed installation also
exits with 1. The check runs offline and leaves the caches untouched.

```sh
tools/setup.sh --check       # validate Python, make and all five supported LLVM tools; no installation
tools/setup.sh --minimal     # install missing build dependencies with apt/Homebrew
```

An explicit `PYSTACHY_LLVM` takes precedence over discovery; it must point to a complete
platform's LLVM `bin` directory. Set it to an empty string to explicitly select `PATH`.
If no standard installation exists, Pystachy uses the unversioned
`clang`, `opt`, `lli`, `llvm-link` and `llvm-as` on `PATH`, and `llc` where `lli` runs a
program with `PYSTACHY_JIT_CODEGEN=0`. On Linux, `pystachy run` builds its
[JIT runner](internals.md#the-jit-runner) at first use with that `clang`, linked to the shared
`libLLVM` that `lli` loads (LLVM 18 to 23; no LLVM headers are needed); without one it runs `lli`.

On other Linux distributions, install LLVM 18, Python 3.11+ and `make` using the system
package manager, then run `tools/setup.sh --check`. The script does not configure package
repositories or replace the system Python. Where no LLVM 18 package exists, select the
[minimal LLVM toolchain](llvm-toolchain.md) with `PYSTACHY_LLVM`: download its published
archive, or build it from LLVM's sources with `tools/llvm_toolchain.sh`.

### Other LLVM releases

On Linux, `PYSTACHY_LLVM` may also name the complete `bin` directory of one LLVM release
from 19 to 23, such as `/usr/lib/llvm-23/bin` from [apt.llvm.org](https://apt.llvm.org);
`tools/setup.sh --check` accepts it. The emitted IR is the same for every release
([internals](internals.md#typed-ir-and-llvm)), and each toolchain keeps its own runtime
cache entries. CI verifies only the defaults, LLVM 18 on Linux and LLVM 20 on macOS.
On Linux x86-64, LLVM 23 has also passed the bootstrap and the full differential tests,
and LLVM 20 and 22 the bootstrap and a sample of those tests. LLVM 19 and 21, and other
releases on macOS, are untested.

## Python and development tools with uv

If your system Python is too old, [uv](https://docs.astral.sh/uv/getting-started/installation/)
can supply Python without changing it:

```sh
uv python install 3.13
uv run --no-project --python 3.13 make
uv run --no-project --python 3.13 make install
```

For development, use a virtual environment instead of installing pip packages into the
system Python. CI's Python version is pinned in `.python-version`:

```sh
uv venv --python "$(cat .python-version)"
uv pip install --python .venv/bin/python -r tools/requirements-dev.txt
tools/setup.sh --verify      # Ubuntu: also install the sanitizer runtime and make blas-check's BLAS
PATH="$PWD/.venv/bin:$PATH" make lint   # ruff and shellcheck come from PATH
PATH="$PWD/.venv/bin:$PATH" make typecheck  # mypy; no LLVM or compiler bootstrap needed
make verify PY="$PWD/.venv/bin/python"
```

`make verify` uses Python 3.13 on Linux x86-64 and ARM64. The extra pip packages and sanitizer
runtime are for development and verification, rather than ordinary installation.
`tools/setup.sh --sanitizer` installs only the sanitizer runtime; each mode calls apt only
for packages that are missing.

## Platform and deployment boundaries

Linux x86-64, Linux ARM64 and macOS Apple Silicon are the primary release targets.
Linux targets have full native verification; macOS currently has narrower installation
and release-consumer coverage. Primary status does not imply identical testing depth
across operating systems. Intel macOS has no archive from v0.11.0 on, since Homebrew no
longer provides LLVM packages for it ([#2019](https://github.com/den-run-ai/pystachy/issues/2019));
use the Docker image or a source build with your own LLVM 20 there.

Linux ARM64 uses the little-endian LP64 ABI and untagged heap pointers below
2^48, matching Linux's default allocation range; explicitly requested 52-bit
heap mappings and tagged-pointer allocators are not supported. The collector's page
heap maps 2 MiB regions and queries the OS page size before returning pages to the
system (free pages and the room a trimmed string leaves). Its regression control
covers 4/16/64 KiB page boundaries; native CI verifies the runner's page size and
does not establish complete execution coverage on every kernel page-size variant.
Cross-compilation, 32-bit ARM,
big-endian ARM and musl/Alpine are not covered by these glibc packages. Native
Windows and WASI are separate future ports. Linux source builds inside WSL2 can
follow the Ubuntu instructions, but WSL2 is not an independently verified target.

The compiler package's baseline and a generated executable's baseline are separate.
An AOT executable targets the compiler host's OS/CPU and the installed linker/sysroot
and native libraries. Copying it to an older distribution is not guaranteed to work.
Ordinary AOT needs neither Python nor LLVM; JIT and compilation need LLVM, CPython
extensions need a matching interpreter ABI, and the explicit embedding bridge needs
libpython and its Python packages. Applications may also need external libraries and
resource files.

The Linux archives retain a **glibc 2.39+** support baseline: they are built on Ubuntu
24.04, and their compiler imports glibc 2.38 symbols. Source builds also work on glibc 2.28.
The daily [manylinux workflow](../.github/workflows/manylinux.yml) builds the compiler in the
`manylinux_2_28` image (AlmaLinux 8) with that distribution's LLVM 22, checks that the compiler,
an AOT program and an extension module need no glibc symbol newer than 2.28, and runs corpus
areas in JIT and AOT ([older glibc](testing.md#older-glibc)). There, the system's libm gives
other last digits than the corpus records for a few `pow`, `log2` and `statistics` results, in
CPython as in Pystachy. On x86-64, the portable LLVM 18.1.8 JIT also passes the nested
exception-handler check with both launchers at code generation levels 0 and 2. `manylinux_2_28` is not yet a compatibility tag for the
published archives. The [30 October 2026 portability audit](https://github.com/den-run-ai/pystachy/blob/a2cb8a3638d715577a7ab1cd1e4a0d6b01b6cdf2/docs/reports/linux-portability.md)
records the v0.1.0-alpha.3 artifact measurements and older-sysroot/toolchain requirements.
An older native baseline and compiler packages with a pinned toolchain are tracked
in [#998](https://github.com/den-run-ai/pystachy/issues/998).

## Custom and staged installations

```sh
make install prefix=/opt/pystachy
make install prefix=/usr/local DESTDIR=/tmp/pystachy-package
make uninstall              # removes the default ~/.local installation
```

Choose a writable prefix or use an appropriate package-building environment. `DESTDIR`
stages the files while the launcher retains the final prefix, for system packaging.
Use the same `prefix` and `DESTDIR` when uninstalling a custom or staged installation.

Installed compilers cache runtime builds in `${XDG_CACHE_HOME:-$HOME/.cache}/pystachy`;
their installation directory can be read-only. `PYSTACHY_CACHE` overrides the cache path
and `PYSTACHY_HOME` overrides the resource directory. Checkout builds keep their existing
`build/` cache. Uninstallation leaves user caches and unrelated commands intact.
