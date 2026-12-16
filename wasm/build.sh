#!/bin/sh
# WebAssembly through LLVM (wasm/README.md): the runtime, runtime.c and runtime.py, compiled once
# for wasm32-wasi, and programs compiled from the LLVM IR the compiler emits, then linked with it.
# usage: wasm/build.sh runtime                 build build/wasm/runtime.o and stubs.o if their
#                                              sources changed (or WASM_RUNTIME's directory)
#        wasm/build.sh program FILE.py OUT.wasm  compile FILE.py and link OUT.wasm (a WASI
#                                              command: node wasm/run.mjs OUT.wasm ARGS...)
# Without LLVM (wasm/README.md's typed IR emitter):
#        wasm/build.sh runtime-wasm            build/wasm/runtime.wasm, the runtime as a module that
#                                              programs import, if runtime.o or reactor.c changed
#        wasm/build.sh emitter                 build native tools for source and module-text input
#        wasm/build.sh compiler-wasm           build/wasm/wasm_from_source.wasm: the source compiler,
#                                              through LLVM, as a WASI command (codemode.mjs)
#        wasm/build.sh package DIR             DIR: the code mode package (wasm/package.mjs), for
#                                              Node, Deno or a page to serve ("web DIR" too)
#        wasm/build.sh direct FILE.py OUT.wasm emit from finalized typed IR, exit 3 on refusal
#        wasm/build.sh link                    stream retained LLVM IR to a WASI command on stdout
#                                              at -O0 for one-shot calls (WASM_OPT overrides)
#        wasm/build.sh tir FILE.py OUT.wasm    same, with LLVM fallback on an emitter refusal
#                                              WASM_TIR_LOG records emitted or refused per file
#        wasm/build.sh gc-mark-probe OUT.wasm  build the explicit-root wasm32 collector test
#        wasm/build.sh gc-globals-probe       build a reactor for forced-collection root probes
# Environment: PYSTACHY, the compiler (default ./pystachy; "python3 pystachy.py" works too);
# PYSTACHY_LLVM, LLVM's bin directory (clang, llvm-link, opt, and wasm-ld there or on PATH);
# WASI_SYSROOT, a wasi-libc sysroot (default: Ubuntu's wasi-libc package, whose headers and
# libraries lie in /usr/include/wasm32-wasi and /usr/lib/wasm32-wasi); WASM_RUNTIME, the
# runtime's directory (default build/wasm); WASM_OPT, the -O level of programs (default 2); PY,
# the Python that runs wasm/wasm32_ir.py and wasm/spill_roots.py (default python3).
# WASM_EH=standard targets try_table; linking LLVM programs with catches then requires Binaryen
# wasm-opt with --emit-exnref.
set -eu
cd "$(dirname "$0")/.."
PYSTACHY=${PYSTACHY:-./pystachy}
LLVM=${PYSTACHY_LLVM:+$PYSTACHY_LLVM/}
RT=${WASM_RUNTIME:-build/wasm}
OPT=${WASM_OPT:-2}
PY=${PY:-python3}
EH=${WASM_EH-legacy}
case "$EH" in
  legacy|standard) ;;
  *) echo "WASM_EH must be legacy or standard" >&2; exit 2 ;;
esac
TARGET=wasm32-wasi
# ThinLTO for one runtime_object or program call (wasm_lto=thin before it), as compiler-wasm uses
wasm_lto=
# runtime.c's POSIX that WASI lacks: wasm/include's headers and pystachy_wasi.h declare it,
# wasm/wasi_stubs.c defines it; the C library emulates signal(), clock() and getpid(). (Its
# <sys/mman.h> declares munmap, which wasi_stubs.c defines: the page heap maps nothing)
EMUL="-D_WASI_EMULATED_SIGNAL -D_WASI_EMULATED_PROCESS_CLOCKS -D_WASI_EMULATED_GETPID -D_WASI_EMULATED_MMAN"
LIBS="-lwasi-emulated-signal -lwasi-emulated-process-clocks -lwasi-emulated-getpid"

sysroot() { # the sysroot clang is given: WASI_SYSROOT, or one of links to Ubuntu's wasi-libc
  if [ -n "${WASI_SYSROOT:-}" ]; then echo "$WASI_SYSROOT"; return; fi
  [ -f /usr/include/wasm32-wasi/stdio.h ] && [ -f /usr/lib/wasm32-wasi/libc.a ] || {
    echo "wasm/build.sh: no WASI sysroot: install wasi-libc and libclang-rt-18-dev-wasm32 (apt), or set WASI_SYSROOT" >&2
    exit 1
  }
  s=$RT/sysroot
  if [ ! -d "$s/lib" ]; then
    mkdir -p "$s/lib"
    ln -sfn /usr/include/wasm32-wasi "$s/include"
    ln -sfn /usr/lib/wasm32-wasi "$s/lib/$TARGET"
  fi
  echo "$s"
}

# C_SOURCE OUT.o [CFLAGS...]: the C source and runtime.py's IR, linked and optimized, in $t with $W
runtime_object() {
  # runtime.py's IR declares the C library's memcmp, memchr and memmem with LP64's i64 lengths:
  # wasi_stubs.c's pys_wasi_* take those and convert them (a mismatched call would trap)
  # shellcheck disable=SC2086 # (PYSTACHY and W are word lists)
  $PYSTACHY rt runtime.py -o "$t/rt-py.ll"
  "$PY" wasm/wasm32_ir.py "$t/rt-py.ll" "$t/rt-py-wasi.ll"
  c_source=$1
  out=$2
  shift 2
  # shellcheck disable=SC2086
  "${LLVM}clang" $W "$@" -O2 -c -emit-llvm "$c_source" -o "$t/rt-c.bc"
  # (runtime.py's module has no data layout: runtime.c's gives the linked one)
  "${LLVM}llvm-link" "$t/rt-c.bc" "$t/rt-py-wasi.ll" -o "$t/rt.bc" 2> "$t/link.err" || { cat "$t/link.err" >&2; exit 1; }
  "${LLVM}opt" -O2 "$t/rt.bc" -o "$t/rt-opt.bc"
  # (wasm_lto=thin: bitcode with a ThinLTO summary, which a -flto=thin link optimizes with the program)
  "${LLVM}clang" --target=$TARGET -O2 ${wasm_lto:+-flto=$wasm_lto} -c "$t/rt-opt.bc" -o "$out"
}

# $RT/runtime-safepoints.lto.o: the runtime of the compiler built as Wasm, which collects only at
# the compiler's safe points (runtime.c's WASI_GC_SAFEPOINTS), after wasm/build.sh runtime. It is
# ThinLTO bitcode: compiler-wasm links it with the compiler's, so that wasm-ld inlines the runtime's
# small helpers (pys_list_get and the like) into the compiler's code, as a native build, which links
# the runtime's bitcode with the program's, does. Its C is compiled with -fexceptions (and Wasm's
# exception model), as a native runtime's is: without it clang marks runtime.c's functions nounwind,
# pys_raise and its callers too, and the compiler's handlers around the calls that LTO then sees into
# would be dropped
safepoint_runtime() {
  runtime
  if [ -f "$RT/runtime-safepoints.lto.o" ] && [ -z "$(find "$RT/runtime.stamp" -newer "$RT/runtime-safepoints.lto.o")" ]; then
    return 0
  fi
  t=$(mktemp -d "$RT/rt.XXXXXX")
  trap 'rm -rf "$t"' EXIT
  W="--target=$TARGET --sysroot=$SYS -isystem wasm/include -include pystachy_wasi.h $EMUL"
  wasm_lto=thin runtime_object runtime.c "$t/runtime-safepoints.lto.o" -DWASI_GC_SAFEPOINTS -fexceptions -fwasm-exceptions
  mv "$t/runtime-safepoints.lto.o" "$RT/runtime-safepoints.lto.o"
  rm -rf "$t"; trap - EXIT
}

runtime() {
  mkdir -p "$RT"
  SYS=$(sysroot)
  stamp=$RT/runtime.stamp
  if [ -f "$stamp" ] && [ -f "$RT/runtime.o" ] && [ -f "$RT/stubs.o" ] && [ -f "$RT/command-eh.o" ] &&
    [ -z "$(find runtime.c runtime.py ryu mpz wasm pystachy.py src -newer "$stamp" -type f | head -1)" ]; then
    return 0
  fi
  t=$(mktemp -d "$RT/rt.XXXXXX")
  trap 'rm -rf "$t"' EXIT
  W="--target=$TARGET --sysroot=$SYS -isystem wasm/include -include pystachy_wasi.h $EMUL"
  runtime_object "${1:-runtime.c}" "$t/runtime.o"
  # shellcheck disable=SC2086
  "${LLVM}clang" $W -O2 -Wall -Wextra -Werror -c wasm/wasi_stubs.c -o "$t/stubs.o"
  # shellcheck disable=SC2086
  "${LLVM}clang" $W -O2 -fwasm-exceptions -Wall -Wextra -Werror -c wasm/command_eh.c -o "$t/command-eh.o"
  mv "$t/command-eh.o" "$RT/command-eh.o"
  mv "$t/runtime.o" "$RT/runtime.o"; mv "$t/stubs.o" "$RT/stubs.o"
  rm -rf "$t"; trap - EXIT
  touch "$stamp"
}

program() ( # source|ir INPUT OUTPUT (a dash streams IR input or Wasm output)
  [ -f "$RT/runtime.o" ] && [ -f "$RT/stubs.o" ] || { echo "wasm/build.sh: no runtime in $RT: run wasm/build.sh runtime" >&2; exit 1; }
  SYS=$(sysroot)
  t=$(mktemp -d "${TMPDIR:-/tmp}/pystachy-wasm.XXXXXX")
  trap 'rm -rf "$t"' EXIT
  ir=$2
  if [ "$1" = source ]; then
    ir=$t/prog.ll
    # shellcheck disable=SC2086
    $PYSTACHY ir "$2" --target-platform wasi -o "$ir"
  elif [ "$ir" = - ]; then
    ir=$t/prog.ll
    cat > "$ir"
  fi
  destination=$3
  output=$destination
  if [ "$output" = - ]; then output=$t/program.wasm; fi
  # (wasm32's constants and main: wasm/wasm32_ir.py)
  "$PY" wasm/wasm32_ir.py "$ir" "$t/prog-wasi.ll"
  set -- "${runtime_object:-$RT/runtime.o}" "$RT/stubs.o"
  ehflag=
  standard_command=false
  if grep -q '^declare void @pys_wasi_uncaught(ptr)$' "$t/prog-wasi.ll"; then
    [ -f "$RT/command-eh.o" ] || { echo "wasm/build.sh: rebuild the exception runtime with wasm/build.sh runtime" >&2; exit 1; }
    if [ "$EH" = standard ]; then
      command -v wasm-opt >/dev/null || { echo "wasm/build.sh: WASM_EH=standard needs Binaryen wasm-opt for LLVM exception handlers" >&2; exit 1; }
      standard_command=true
      output=$t/legacy.wasm
    fi
    ehflag=-fwasm-exceptions
    set -- "$@" "$RT/command-eh.o"
  fi
  # wasm_lto=thin: the program as ThinLTO bitcode, linked with a runtime_object built so. Code generation
  # then moves to wasm-ld, which -fwasm-exceptions does not reach: without its settings there, the
  # program's handlers were dropped, and a compile that caught an exception trapped. It imports
  # functions of up to 20 instructions across modules: LLVM's default of 100 made the compiler built as
  # Wasm a third larger (14.2 MB rather than 10.9 MB) to run about 5% fewer instructions per compile
  ltoflags=
  if [ -n "$wasm_lto" ]; then
    ltoflags="-flto=$wasm_lto -O$OPT -Wl,-mllvm,-import-instr-limit=20"
    [ -z "$ehflag" ] || ltoflags="$ltoflags -Wl,-mllvm,-wasm-enable-eh -Wl,-mllvm,-exception-model=wasm -Wl,-mllvm,-mattr=+exception-handling"
  fi
  # shellcheck disable=SC2086
  "${LLVM}clang" --target=$TARGET -O"$OPT" ${ehflag:+"$ehflag"} ${wasm_lto:+-flto=$wasm_lto} -c -x ir "$t/prog-wasi.ll" -o "$t/prog.o" -Wno-override-module
  # --fatal-warnings: a call whose signature differs from its definition's (which would trap)
  # shellcheck disable=SC2086
  "${LLVM}clang" --target=$TARGET --sysroot="$SYS" $ltoflags "$t/prog.o" "$@" -o "$t/linked.wasm" \
    -Wl,--fatal-warnings -Wl,-z,stack-size=8388608 $LIBS
  # the references in WebAssembly locals, where the collector's scan finds them; this turns it on
  # (WASM_SPILL_CONTROL=1 turns it on without them: CI's control, which must then fail). With
  # collect=no the module keeps no frames, and runtime.c, which collects only in rewritten
  # modules, never collects there.
  if [ "${collect:-yes}" = no ]; then
    cp "$t/linked.wasm" "$output"
  else
    "$PY" wasm/spill_roots.py ${WASM_SPILL_CONTROL:+--no-spill} "$t/linked.wasm" "$output"
  fi
  if [ "$standard_command" = true ]; then
    # (an exnref block type needs reference types, which LLVM 18's target features lack)
    wasm-opt --enable-exception-handling --enable-reference-types --emit-exnref "$output" -o "$t/standard.wasm"
    output=$t/standard.wasm
    if [ "$destination" != - ]; then mv "$output" "$destination"; fi
  fi
  if [ "$destination" = - ]; then cat "$output"; fi
)

runtime_wasm() {
  runtime "$@"
  SYS=$(sysroot)
  if [ -f "$RT/runtime.wasm" ] && [ -z "$(find "$RT/runtime.o" "$RT/stubs.o" wasm/reactor.c wasm/spill_roots.py \
    wasm/check_no_collect.py wasm/tir_wasm.py -newer "$RT/runtime.wasm" | head -1)" ]; then
    return 0
  fi
  t=$(mktemp -d "$RT/rtw.XXXXXX")
  trap 'rm -rf "$t"' EXIT
  "${LLVM}clang" --target=$TARGET --sysroot="$SYS" -O2 -Wall -Wextra -Werror -c wasm/reactor.c -o "$t/reactor.o"
  # a reactor (no main) exporting every symbol: a program module imports the runtime's functions
  # and the recursion state by name. Object callbacks use the two modules' shared table.
  # shellcheck disable=SC2086
  "${LLVM}clang" --target=$TARGET --sysroot="$SYS" -mexec-model=reactor "$t/reactor.o" "$RT/runtime.o" "$RT/stubs.o" \
    -o "$t/linked.wasm" -Wl,--export-all -Wl,--growable-table -Wl,--export=__stack_pointer -Wl,--fatal-warnings -Wl,-z,stack-size=8388608 $LIBS
  # (as program's: the runtime's frames keep its references where the collector's scan reads them)
  "$PY" wasm/spill_roots.py ${WASM_SPILL_CONTROL:+--no-spill} "$t/linked.wasm" "$t/runtime.wasm"
  # (the runtime calls after which the direct emitter keeps no roots must not collect and return)
  PYTHONPATH=.${PYTHONPATH:+:$PYTHONPATH} "$PY" wasm/check_no_collect.py "$t/runtime.wasm"
  mv "$t/runtime.wasm" "$RT/runtime.wasm"
  rm -rf "$t"; trap - EXIT
}

emitter() {
  mkdir -p "$RT"
  # (the two programs at once: neither reads the other, and the compiler's caches take concurrent builds)
  # shellcheck disable=SC2086 # PYSTACHY can be a hosted compiler command
  PYSTACHY_PATH=. $PYSTACHY build wasm/tir_wasm.py -o "$RT/tir_wasm" &
  tir=$!
  status=0
  # shellcheck disable=SC2086
  PYSTACHY_PATH=. $PYSTACHY build tools/wasm_from_source.py -o "$RT/wasm_from_source" || status=$?
  wait "$tir" || status=$?
  return "$status"
}

direct() {
  # the native tools (wasm/build.sh emitter) while no source they hold has changed since they were
  # built: a stale binary would emit the old emitter's output. Otherwise the hosted tool
  if [ -x "$RT/wasm_from_source" ] && [ -z "$(find tools/wasm_from_source.py wasm/tir_wasm.py wasm/wasi_abi.py \
      src/pystachy_compiler -name '*.py' -newer "$RT/wasm_from_source" | head -n 1)" ]; then
    PYSTACHY_HOME=${PYSTACHY_HOME:-$PWD} "$RT/wasm_from_source" "$@"
  else
    PYTHONPATH=.${PYTHONPATH:+:$PYTHONPATH} "$PY" tools/wasm_from_source.py "$@"
  fi
}

tir() {
  [ -f "$RT/runtime.wasm" ] || { echo "wasm/build.sh: no $RT/runtime.wasm: run wasm/build.sh runtime-wasm" >&2; exit 1; }
  # On refusal the frontend can lower the same finalized functions for the LLVM route.
  # Give each build its own temporary IR and publish the output only after a successful build.
  d=$(mktemp -d "${TMPDIR:-/tmp}/pystachy-tir.XXXXXX")
  trap 'rm -rf "$d"' EXIT
  status=0
  direct "$1" "$d/program.wasm" "$d/program.ll" 2> "$d/err" || status=$?
  case $status in
    0)
      cat "$d/err" >&2
      if [ -n "${WASM_TIR_LOG:-}" ]; then printf '%s emitted\n' "$1" >> "$WASM_TIR_LOG"; fi ;;
    3)
      if [ -n "${WASM_TIR_LOG:-}" ]; then
        IFS= read -r why < "$d/err" || why="emitter refused"
        printf '%s refused: %s\n' "$1" "${why#tir_wasm: refused: }" >> "$WASM_TIR_LOG"
      fi
      program ir "$d/program.ll" "$d/program.wasm" ;;
    *) cat "$d/err" >&2; return "$status" ;;
  esac
  mv "$d/program.wasm" "$2"
}

case ${1:-} in
  runtime) runtime ;;
  program) [ $# = 3 ] || { echo "usage: wasm/build.sh program FILE.py OUT.wasm" >&2; exit 2; }; program source "$2" "$3" ;;
  link) [ $# = 1 ] || { echo "usage: wasm/build.sh link < INPUT.ll > OUT.wasm" >&2; exit 2; }; OPT=${WASM_OPT:-0}; program ir - - ;;
  runtime-wasm) runtime_wasm ;;
  gc-globals-probe)
    RT=$RT/gc-globals
    runtime_wasm wasm/test_gc_globals.c ;;
  gc-mark-probe)
    [ $# = 2 ] || { echo "usage: wasm/build.sh gc-mark-probe OUT.wasm" >&2; exit 2; }
    SYS=$(sysroot)
    # shellcheck disable=SC2086 # EMUL and LIBS are compiler argument lists
    "${LLVM}clang" --target=$TARGET --sysroot="$SYS" -isystem wasm/include -include pystachy_wasi.h $EMUL \
      -O2 wasm/test_gc_mark.c wasm/wasi_stubs.c -Wl,--fatal-warnings $LIBS -o "$2" ;;
  emitter) emitter ;;
  # (collecting only at the compiler's safe points, src/pystachy_compiler/utils.py's safepoint: the
  # collector's frames on every call that can collect would make the module four times larger and its
  # compiles several times slower, and without a collector a compile that imports logging needs 1.2 GiB)
  compiler-wasm) safepoint_runtime
    PYSTACHY_PATH=. runtime_object=$RT/runtime-safepoints.lto.o wasm_lto=thin program source tools/wasm_from_source.py "$RT/wasm_from_source.wasm" ;;
  # the code mode package (wasm/package.mjs), which a page can also serve as it is
  package|web) [ $# = 2 ] || { echo "usage: wasm/build.sh package DIR" >&2; exit 2; }; node wasm/package.mjs "$2" ;;
  direct) [ $# = 3 ] || { echo "usage: wasm/build.sh direct FILE.py OUT.wasm" >&2; exit 2; }; direct "$2" "$3" ;;
  tir) [ $# = 3 ] || { echo "usage: wasm/build.sh tir FILE.py OUT.wasm" >&2; exit 2; }; tir "$2" "$3" ;;
  *) echo "usage: wasm/build.sh runtime | program FILE.py OUT.wasm | runtime-wasm | emitter | compiler-wasm | package DIR | link | {direct|tir} FILE.py OUT.wasm | gc-mark-probe OUT.wasm | gc-globals-probe" >&2; exit 2 ;;
esac
