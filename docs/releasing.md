# Releases

The [Release workflow](../.github/workflows/release.yml) builds native compiler archives
for Linux x86-64/AArch64 and macOS arm64, and native Docker images for Linux
amd64/arm64. Linux ARM64 builds use `ubuntu-24.04-arm`, without emulation. PRs run
release unit tests and one Linux archive smoke in the compact distribution job. Full
archive and container matrices run only for release tags/dispatch. Artifacts are retained for 14 days. Published Docker version tags select
the native image through a manifest containing both architectures.

## Prepare publishing

Configure repository Actions secrets through GitHub's settings:

| Secret | Value |
|---|---|
| `DOCKERHUB_USERNAME` | Docker Hub account that can push the image |
| `DOCKERHUB_TOKEN` | Docker access token with repository write permission |

The default image is `DOCKERHUB_USERNAME/pystachy`. Set the repository variable
`DOCKERHUB_IMAGE` to publish under another namespace or organization. Create that
public repository on Docker Hub first. Tokens belong in Actions secrets, never in
source, build arguments, release notes or workflow inputs. `.dockerignore` allows
only build inputs and excludes environment files, keys and caches.

### Publish the hosted compiler to PyPI

PyPI account links do not grant package upload access. Configure a GitHub
[Trusted Publisher](https://docs.pypi.org/trusted-publishers/) for `pystachy`:

| Field | Value |
|---|---|
| PyPI project | `pystachy` |
| Repository owner | `den-run-ai` |
| Repository | `pystachy` |
| Workflow filename | `release.yml` |
| GitHub environment | `pypi` |

For the first upload, add it as a pending publisher in the PyPI account's
Publishing settings. Configure the matching `pypi` GitHub environment and its
deployment restrictions before publishing. No long-lived PyPI token is needed.

Run **Release** manually with an already published tag such as `v0.2.0` and set
`pypi` to `verify` to build and check the distributions, or `publish` to upload
them after those same checks. Leave `pypi` set to `off` for the native release
process below. The publishing workflow revision supplies the upload tooling;
package sources always come from the requested release tag.

Choose a workflow ref already permitted by the `pypi` environment. An approved
release branch can publish a newer tag when its `release.yml`, `pypi_release.py`
and `release_gate.py` match the reviewed publishing revision. The workflow ref
supplies publishing logic; the `version` input selects package sources. Keep
deployment restrictions unchanged.

The PyPI path requires the tag, `VERSION`, published release commit and successful
main CI to agree. It builds a source distribution and its wheel, validates their
metadata, and exercises clean pip/uv installs in JIT and AOT. Only the separate
upload job receives OIDC permission; it uploads those tested artifacts with
attestations. Native archives and Docker publication do not run in this mode.
The workflow retains the source SHA and distribution checksums with its artifact.
Changed package contents require a new version; existing PyPI files are not replaced.

### Publish code mode to npm

The `pystachy` npm package is [code mode](../wasm/package/README.md): the source compiler and
runtime as WebAssembly. CI on a `main` push builds and tests it as the `pystachy-npm` artifact.
Store a granular token with write access to `pystachy` as the `NPM_TOKEN` Actions secret,
preferably on the GitHub environment named `npm`. Keep that environment's deployment
restrictions. Only the job that submits the tarball reads the token.

Run **Release** manually from `main` with a published tag, `pypi` set to `off` and `npm` set
to `publish`, `stage` or `verify`. As on the PyPI path, the tag, `VERSION`, release commit and
successful main CI must agree. Every option first verifies: the workflow downloads the package
that CI built at that commit, checks its checksums and version against the tag, packs it,
installs the tarball offline into an empty project and runs the package README's example and
each export by name. `verify` stops there; the other two check the tested tarball's hash and
submit it with provenance.

- Use `npm=publish` to verify and publish in one run, as every release from v0.14.0-alpha.2
  to v0.14.0 did. The token needs **Bypass two-factor authentication**; one without it fails
  here with `E403` and can still
  [stage with write access](https://docs.npmjs.com/cli/v11/commands/npm-stage/#token-behavior).
  The job checks the registry's tarball hash after publication, and waits up to ten
  minutes for npm to serve the new version.
- Use `npm=stage` for [staged publishing](https://docs.npmjs.com/staged-publishing/).
  A maintainer reviews the version, dist-tag and tarball in **Staged Packages** on npmjs.com,
  then approves with two-factor authentication. Until approval the version is unavailable.
  After approval compare `npm view pystachy@VERSION dist.integrity` with the hash in the
  staging job's summary. A pending version cannot be submitted twice.

A prerelease uses its stage's dist-tag (`alpha`, `beta`, `rc`) without advancing `latest`.
Check `npm dist-tag ls pystachy` before installation. Use `pystachy@alpha` or an explicit
version to select a prerelease. A published version cannot be replaced, and a version that
is staged and not yet approved blocks its direct publication.

## Release stages

A minor version reaches its stable release through at most three alphas and two release
candidates:

| Stage | Takes | At most |
|---|---|---|
| Alpha (`-alpha.N`) | New features and the fixes they need; features stabilize over the alphas. | Three |
| Release candidate (`-rc.N`) | Fixes, documentation and release tooling only; the feature set is frozen at the last alpha. | Two |

Publish the stable version once no major bug from the alpha merges remains open, whether an
issue reports it or an open pull request shows or fixes it. A major bug is a regression from
the previous stable release, a silent wrong result, a crash or a memory-safety failure.
Documented deviations, gaps that predate the alphas, and performance or CI work do not block
it. A fix found after the second candidate ships in the stable release, which passes the
same gates. New features wait for the next minor version's alphas.

For release-candidate and stable compatibility evidence, compare the previous release and
candidate using the [pinned CPython method census](../tests/upstream/core-sweep.md#repeat-the-144-file-census).
Record the common denominator, outcome counts and the names of methods that gained or lost a match.
Review the census's newly differing methods too, including previously rejected or timed-out cases.
Then [gate the candidate](../tests/upstream/core-sweep.md#gate-a-release-on-the-baseline) on
the committed baseline. A candidate that stops matching a baseline method, or runs a method with
a result that differs from CPython's without a `DIFFERS` line, fails until the change is fixed or
the release pull request explains it. The stable release raises the baseline to its own census.

## Publish a version

1. Set [VERSION](../VERSION) to the intended semantic version and add its notes as
   `docs/releases/VERSION.md`, written as the [writing guide](writing.md#release-notes)
   describes, such as [v0.4.0-alpha.6](releases/v0.4.0-alpha.6.md). Then merge the
   version bump, intended fixes and packaging changes into `main`. Before merging a
   release branch, run **CI** manually on it: a run that is not for a pull request
   executes the full profile, while PR CI runs the dynamic-`Any` and promoting-int sweeps
   over sampled programs only. That gap let
   [#1502](https://github.com/den-run-ai/pystachy/issues/1502) first fail on `main`.
2. Wait for **CI**, **Installation**, **Lint** and **Packages** to succeed on the exact
   `main` commit. CI on a `main` push includes the complete Linux x86-64 and Linux ARM64
   verification matrices; a success on only one architecture does not satisfy this gate.
   The sampled PR profile is not release evidence.
3. Run **Release** manually from `main`, with a new tag matching `VERSION`.
   Alternatively, push that tag pointing to a verified commit on `main`.
4. Download an archive and `SHA256SUMS` from the release, check the archive's hash, and
   confirm that its `bin/pystachy --version` and `docker run --rm IMAGE:VERSION --version`
   report the new version and the release commit.

The workflow verifies that the source commit belongs to `main` and waits up to ten
minutes for all four verification workflows on that commit. A failure or cancellation
blocks publication. A published version cannot be replaced, and an existing tag must
resolve to the selected commit. Create a new version for changed code.

The release body is the version's file under `docs/releases/`, followed by a generated
section with the archive requirements, Docker image, prerelease status and source commit.
GitHub shows every newline of a release body as a line break, so
[`tools/release_notes.py`](../tools/release_notes.py) joins the wrapped lines of
paragraphs and list items before publishing. Every Release run, the PR distribution check
and Lint run its `check` on the current version's notes: no top-level title (the release
is titled "Pystachy VERSION"), absolute links pinned to a tag or commit, at most 80 words
per paragraph or list item and 700 words outside tables and code. A retried publication
keeps an existing draft's notes.

To correct published notes, merge the edited `docs/releases/VERSION.md` into `main`, then
run from a `main` checkout:

```sh
gh release view VERSION --json body,isDraft,isPrerelease,tagName > published.json
python3 tools/release_notes.py refresh --version VERSION --current published.json \
  --output release-notes.md
gh release edit VERSION --notes-file release-notes.md
```

`refresh` replaces the published text above `## Release assets` and keeps that section,
adding the prerelease sentence if it is missing. With `--source reflow`, it only joins the
wrapped lines of the published text, for versions whose notes are not maintained here.
The tag and assets stay unchanged. GitHub requires a token authorized to modify workflows
to edit a release whose tag commit has different workflow files from the default branch,
so Actions' `GITHUB_TOKEN` cannot make this edit; use a maintainer's `gh` login with the
`workflow` scope (`gh auth refresh -s workflow`).

Keep the current version's notes in the source tree: they are a required packaging input.
Older published notes are available on [GitHub Releases](https://github.com/den-run-ai/pystachy/releases)
and at their release tags. When retiring a report cited by release notes, pin the evidence
link to the commit that contains it; a future release tag cannot resolve a deleted file.

The same version identifies the Git tag, GitHub release, binary archive names, manifest,
Docker version tag and OCI labels. `pystachy --version` (or `-V`) reports the release
version and exact source commit from adjacent metadata, without starting LLVM or Python.
Ordinary source builds report the declared version; a commit may be `unknown` before
installation. Increment the patch version for fixes, the minor version for new features,
and the major version for incompatible changes. Use a prerelease suffix for alpha,
beta and release-candidate builds. A plain pre-1.0 version publishes as a normal release.

Every platform rebuilds the compiler to its bootstrap fixed point. Archives include a
relative launcher, runtime sources, libraries, licenses, source metadata and checksums.
Each archive and installation job builds the whole bootstrap at the default tier and
checks both compiler and runtime fixed points within its time limit. v0.11.0 dropped
the macOS Intel archive and its reduced-tier, split-stage jobs
([#2019](https://github.com/den-run-ai/pystachy/issues/2019)).
Smoke tests extract and move the archive, then compare JIT/AOT output with CPython using
a compiler PATH without Python and a cache outside the installation. GC stress is tested
as well, the programs include a JSON round trip and code-point string indexing, and a warm
JIT run must reuse the cached runtime, which on Linux includes its shared library. The
Linux payload audit records ELF architecture, shared-library dependencies and required
symbol versions, rejecting binaries above the declared glibc 2.39 baseline. Its reports
accompany the Linux archive artifacts; they do not establish manylinux compatibility or
a baseline for executables users later generate.

Each native Docker job downloads its architecture's tested archive, verifies its hashes,
manifest, version, commit and target, and supplies its installed payload as the named
`build` context in the Docker build. This replaces the source-bootstrap stage; the image
contains the same compiler and resources that passed the archive checks. Ordinary local
`docker build` still bootstraps from source. The final image verifies JIT/AOT without
Python; CI checks its architecture, an unprivileged user and bind-mounted inputs/outputs
on the matching native runner.

Only after every build and smoke passes does the publishing job receive write permission.
It checks artifact hashes, loads both tested images, pushes architecture-specific tags
(`VERSION-amd64` and `VERSION-arm64`), and combines their immutable digests into the
`VERSION` manifest. The three archives, their checksum files, Linux ABI reports and
`SHA256SUMS` are uploaded to a GitHub release. A version
containing `-` is a prerelease and never advances Docker's `latest` tag. Newer stable
versions advance both `latest` pointers after the GitHub release is published; publishing
an older stable version cannot move them backwards. Publication jobs are serialized.
Releases named `llvm-toolchain-*` hold the [minimal LLVM toolchain](llvm-toolchain.md#publish):
they are not Pystachy versions and are never latest.

If publication fails before the draft GitHub release becomes public, a retry may complete
the draft only for its original source commit. An existing Docker version tag is accepted
only if both native image configurations match the tested images and the manifest contains
exactly the supported architectures. Existing per-architecture tags from a partial attempt
must match too; otherwise choose a new version. If the
GitHub release is already public, use a new version for changed assets.

If a transient failure interrupts the final stable `latest` promotion, recover it without
rebuilding or uploading assets. Install Docker Buildx, authenticate `gh` and `docker`, set `GH_TOKEN` in your
environment, then run:

```sh
python3 tools/release_promote.py --repository den-run-ai/pystachy \
  --version v0.1.0 --image DOCKERHUB_NAMESPACE/pystachy
```

The same helper runs in the workflow. It requires a published stable release, resolves its
tag commit, and verifies the revision and version labels on every image before copying the
entire registry index by digest to `latest`. A local pull/tag/push would retain only the host
architecture. The helper verifies the copied digest before advancing GitHub's `latest`.
It can repair Docker when GitHub already points to this version,
and it refuses to displace a newer version. Run recovery after other release publication
jobs finish, so manual promotion does not race an active release.

## Local packaging checks

```sh
make
python3 -m unittest discover -s tools -p 'test_release*.py'
python3 tools/release_notes.py check "docs/releases/$(cat VERSION).md"
python3 tools/release.py --version v0.1.0-alpha.3 --output-dir dist
python3 tools/release_smoke.py dist/pystachy-v0.1.0-alpha.3-linux-x86_64.tar.gz
docker build -t pystachy:test .
docker run --rm --user 10001:10001 --entrypoint pystachy-smoke pystachy:test
```

Use `linux-aarch64` on Linux ARM64 or `macos-arm64` on Apple silicon. Builds use the pinned Python version and
the platform's LLVM version. Archive metadata is normalized for reproducibility;
`SOURCE_DATE_EPOCH` or `--epoch` can override the source commit timestamp.

### Inspect Linux payloads

[`tools/linux_abi.py`](../tools/linux_abi.py) inspects every ELF executable and shared
library in an extracted release directory without running the payload. It records
hashes, architectures, interpreters, direct dependencies, required symbol versions
and library search paths. Install GNU `readelf` from binutils before running it:

```sh
python3 tools/linux_abi.py EXTRACTED_RELEASE \
  --architecture x86_64 --max-glibc 2.39 --json build/linux-abi.json
python3 -m unittest discover -s tools -p 'test_linux_abi.py'
```

Select `aarch64` for the Linux ARM64 artifact. The supplied root and entries beneath
it must not be symlinks; aliases in the root's parent path are resolved normally.
Malformed or unreadable ELF evidence fails inspection. Exit status is 0 when the
requested architecture and symbol constraints pass, 1 for recorded violations,
and 2 for invalid input or failed inspection.

The report does not resolve external dependency trees or `dlopen` dependencies,
check CPU instructions or kernel support, or certify manylinux compatibility.
Generated AOT programs and external LLVM tools need their own audits and execution
tests. Before lowering the release baseline, validate the complete payload and the
advertised JIT/AOT, GC and FFI behavior on the oldest supported environment; see the
[30 October 2026 assessment](https://github.com/den-run-ai/pystachy/blob/a2cb8a3638d715577a7ab1cd1e4a0d6b01b6cdf2/docs/reports/linux-portability.md)
and the remaining portability work in
[#998](https://github.com/den-run-ai/pystachy/issues/998).
