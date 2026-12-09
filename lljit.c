/* Pystachy's JIT runner: what `pystachy run` executes in place of LLVM's lli on Linux, an in-process
   LLJIT (ORC) launcher on LLVM's C API. The driver builds it at first use with the selected toolchain's
   clang, against the declarations below (no LLVM headers are needed), linked to the libLLVM that the
   toolchain's lli loads, and caches it beside the runtime (driver.py's jit_launcher; docs/internals.md).
   Where it cannot be built, or with PYSTACHY_JIT_LAUNCHER=lli, the driver runs lli as before.

   It takes the part of lli's command line that the driver's launch uses:
     lljit [-O0|-O1|-O2|-O3] [-dlopen=LIB]... [-extra-object=OBJ]... [-extra-archive=AR]...
           [LLVM-OPTION]... INPUT.bc [ARG]...
   and runs the program as LLVM 18's lli runs it with its default ORC JIT (runOrcJIT): the -dlopen
   libraries are loaded first (dlopen RTLD_LAZY | RTLD_GLOBAL), then LLJIT, with JITLink and the
   process's symbols, gets the input module, then the archives, then the objects; the module's
   constructors (llvm.global_ctors) run in priority order before main and its destructors
   (llvm.global_dtors) after main returns, as LLJIT's generic IR platform runs them; main is called as
   main(argc, argv, envp) with argv[0] the input's name, and its result is the exit status. As in lli,
   code with debug information (PYSTACHY_DEBUG_LINES=1) is registered with debuggers and profilers
   through the GDB JIT interface. Other options go to LLVM's option parser, as lli's do (the driver's
   -profile-guided-section-prefix=false).
   An error ends the process with status 1 and its message on stderr, as in lli, behind this
   program's name (lljit:) where lli puts its own; a symbol that no input defines is "JIT session
   error: Symbols not found: [ NAME ]", from ORC itself. It differs from lli in five ways:
   - -O selects the level of code generation (lli's ORC generates code at -O2, whatever -O says), so
     that PYSTACHY_JIT_CODEGEN=0 needs no llc;
   - LLVM's signal handlers, stack printer and perf listener are not set up: the program starts with
     its caller's signal dispositions;
   - the JIT is not torn down after main returns: the process exits with the code mapped (lli frees
     it before the C library's exit handlers run; Pystachy's runtime registers none: pys_finish);
   - LLVM's option parser ignores an option it does not know (the C API's reports no error; lli's
     exits), so the driver passes only options that LLVM 18 to 23 know;
   - an unwind table section in which libgcc would ignore a function's FDE (code at a 4 GiB
     boundary) is registered as a copy that it reads in full (__register_frame below, #1924).
   With PYSTACHY_TIMING=1 it adds the driver's stage records for its own steps (docs/internals.md).
   -self-check (no other argument) runs a module of its own and exits 0 if it behaves as a program
   must: the driver runs it once after building this program, before using it.

   The Orc C API is marked experimental and changes between LLVM versions; two changes are gated on
   LLVM_VERSION_MAJOR below, both at 21. The driver uses this program for LLVM 18 to 23 only. */
#ifdef LLJIT_LLVM_HEADERS   /* (a check: the declarations below must agree with LLVM's own headers) */
#include <llvm-c/BitReader.h>
#include <llvm-c/Core.h>
#include <llvm-c/Error.h>
#include <llvm-c/IRReader.h>
#include <llvm-c/LLJIT.h>
#include <llvm-c/LLJITUtils.h>
#include <llvm-c/Orc.h>
#include <llvm-c/Support.h>
#include <llvm-c/Target.h>
#include <llvm-c/TargetMachine.h>
#else
#include <stddef.h>
#include <stdint.h>
#ifndef LLVM_VERSION_MAJOR
#error "lljit.c: define LLVM_VERSION_MAJOR, the major version of the libLLVM it is linked with"
#endif
/* The part of LLVM's C API (llvm-c, LLVM 18 to 23) that this program calls, declared here so that it
   builds without LLVM's headers (Ubuntu's llvm-18 package and the toolchains pystachy_toolchain.py
   provisions have none). A C API function keeps its signature within a major version. With
   -DLLJIT_LLVM_HEADERS, LLVM's headers come first, and each function below declares it again. */
typedef int LLVMBool;
typedef struct LLVMOpaqueContext *LLVMContextRef;
typedef struct LLVMOpaqueModule *LLVMModuleRef;
typedef struct LLVMOpaqueType *LLVMTypeRef;
typedef struct LLVMOpaqueValue *LLVMValueRef;
typedef struct LLVMOpaqueBasicBlock *LLVMBasicBlockRef;
typedef struct LLVMOpaqueBuilder *LLVMBuilderRef;
typedef struct LLVMOpaqueMemoryBuffer *LLVMMemoryBufferRef;
typedef struct LLVMOpaqueError *LLVMErrorRef;
typedef struct LLVMTarget *LLVMTargetRef;
typedef struct LLVMOpaqueTargetMachine *LLVMTargetMachineRef;
typedef struct LLVMOrcOpaqueThreadSafeContext *LLVMOrcThreadSafeContextRef;
typedef struct LLVMOrcOpaqueThreadSafeModule *LLVMOrcThreadSafeModuleRef;
typedef struct LLVMOrcOpaqueJITTargetMachineBuilder *LLVMOrcJITTargetMachineBuilderRef;
typedef struct LLVMOrcOpaqueLLJITBuilder *LLVMOrcLLJITBuilderRef;
typedef struct LLVMOrcOpaqueLLJIT *LLVMOrcLLJITRef;
typedef struct LLVMOrcOpaqueJITDylib *LLVMOrcJITDylibRef;
typedef struct LLVMOrcOpaqueObjectLayer *LLVMOrcObjectLayerRef;
typedef struct LLVMOrcOpaqueDefinitionGenerator *LLVMOrcDefinitionGeneratorRef;
typedef uint64_t LLVMOrcExecutorAddress;
typedef enum { LLVMCodeGenLevelNone, LLVMCodeGenLevelLess, LLVMCodeGenLevelDefault, LLVMCodeGenLevelAggressive } LLVMCodeGenOptLevel;
typedef enum { LLVMRelocDefault, LLVMRelocStatic, LLVMRelocPIC } LLVMRelocMode;   /* (the start of each) */
typedef enum { LLVMCodeModelDefault, LLVMCodeModelJITDefault } LLVMCodeModel;

/* Target.h: the native target's initialization (static inline functions there) */
#if defined(__x86_64__)
void LLVMInitializeX86TargetInfo(void);
void LLVMInitializeX86Target(void);
void LLVMInitializeX86TargetMC(void);
void LLVMInitializeX86AsmPrinter(void);
static inline LLVMBool LLVMInitializeNativeTarget(void) {
  LLVMInitializeX86TargetInfo(); LLVMInitializeX86Target(); LLVMInitializeX86TargetMC(); return 0;
}
static inline LLVMBool LLVMInitializeNativeAsmPrinter(void) { LLVMInitializeX86AsmPrinter(); return 0; }
#elif defined(__aarch64__)
void LLVMInitializeAArch64TargetInfo(void);
void LLVMInitializeAArch64Target(void);
void LLVMInitializeAArch64TargetMC(void);
void LLVMInitializeAArch64AsmPrinter(void);
static inline LLVMBool LLVMInitializeNativeTarget(void) {
  LLVMInitializeAArch64TargetInfo(); LLVMInitializeAArch64Target(); LLVMInitializeAArch64TargetMC(); return 0;
}
static inline LLVMBool LLVMInitializeNativeAsmPrinter(void) { LLVMInitializeAArch64AsmPrinter(); return 0; }
#else
#error "lljit.c: no native target declarations for this architecture (x86-64 and AArch64 only)"
#endif
#endif

/* Core.h, BitReader.h, IRReader.h, Error.h, Support.h */
void LLVMGetVersion(unsigned *Major, unsigned *Minor, unsigned *Patch);
LLVMContextRef LLVMContextCreate(void);
LLVMContextRef LLVMGetModuleContext(LLVMModuleRef M);
const char *LLVMGetTarget(LLVMModuleRef M);
LLVMValueRef LLVMGetNamedGlobal(LLVMModuleRef M, const char *Name);
LLVMBool LLVMIsDeclaration(LLVMValueRef Global);
LLVMValueRef LLVMGetInitializer(LLVMValueRef GlobalVar);
void LLVMDeleteGlobal(LLVMValueRef GlobalVar);
int LLVMGetNumOperands(LLVMValueRef Val);
LLVMValueRef LLVMGetOperand(LLVMValueRef Val, unsigned Index);
LLVMValueRef LLVMGetAggregateElement(LLVMValueRef C, unsigned Idx);
LLVMValueRef LLVMIsAFunction(LLVMValueRef Val);
LLVMValueRef LLVMIsAConstantExpr(LLVMValueRef Val);
LLVMValueRef LLVMIsAConstantInt(LLVMValueRef Val);
unsigned long long LLVMConstIntGetZExtValue(LLVMValueRef ConstantVal);
LLVMTypeRef LLVMVoidTypeInContext(LLVMContextRef C);
LLVMTypeRef LLVMFunctionType(LLVMTypeRef ReturnType, LLVMTypeRef *ParamTypes, unsigned ParamCount, LLVMBool IsVarArg);
LLVMTypeRef LLVMGlobalGetValueType(LLVMValueRef Global);
LLVMValueRef LLVMAddFunction(LLVMModuleRef M, const char *Name, LLVMTypeRef FunctionTy);
LLVMBasicBlockRef LLVMAppendBasicBlockInContext(LLVMContextRef C, LLVMValueRef Fn, const char *Name);
LLVMBuilderRef LLVMCreateBuilderInContext(LLVMContextRef C);
void LLVMPositionBuilderAtEnd(LLVMBuilderRef Builder, LLVMBasicBlockRef Block);
LLVMValueRef LLVMBuildCall2(LLVMBuilderRef, LLVMTypeRef, LLVMValueRef Fn, LLVMValueRef *Args, unsigned NumArgs, const char *Name);
LLVMValueRef LLVMBuildRetVoid(LLVMBuilderRef);
void LLVMDisposeBuilder(LLVMBuilderRef Builder);
LLVMBool LLVMCreateMemoryBufferWithContentsOfFile(const char *Path, LLVMMemoryBufferRef *OutMemBuf, char **OutMessage);
LLVMMemoryBufferRef LLVMCreateMemoryBufferWithMemoryRangeCopy(const char *InputData, size_t InputDataLength, const char *BufferName);
void LLVMDisposeMemoryBuffer(LLVMMemoryBufferRef MemBuf);
LLVMBool LLVMParseBitcodeInContext2(LLVMContextRef ContextRef, LLVMMemoryBufferRef MemBuf, LLVMModuleRef *OutModule);
LLVMBool LLVMParseIRInContext(LLVMContextRef ContextRef, LLVMMemoryBufferRef MemBuf, LLVMModuleRef *OutM, char **OutMessage);
char *LLVMGetErrorMessage(LLVMErrorRef Err);
void LLVMDisposeErrorMessage(char *ErrMsg);
void LLVMConsumeError(LLVMErrorRef Err);
LLVMBool LLVMLoadLibraryPermanently(const char *Filename);
void LLVMParseCommandLineOptions(int argc, const char *const *argv, const char *Overview);

/* TargetMachine.h */
char *LLVMGetDefaultTargetTriple(void);
LLVMBool LLVMGetTargetFromTriple(const char *Triple, LLVMTargetRef *T, char **ErrorMessage);
LLVMTargetMachineRef LLVMCreateTargetMachine(LLVMTargetRef T, const char *Triple, const char *CPU,
                                             const char *Features, LLVMCodeGenOptLevel Level,
                                             LLVMRelocMode Reloc, LLVMCodeModel CodeModel);

/* Orc.h, LLJIT.h, LLJITUtils.h */
#if LLVM_VERSION_MAJOR >= 21
LLVMOrcThreadSafeContextRef LLVMOrcCreateNewThreadSafeContextFromLLVMContext(LLVMContextRef Ctx);
#else
LLVMOrcThreadSafeContextRef LLVMOrcCreateNewThreadSafeContext(void);
LLVMContextRef LLVMOrcThreadSafeContextGetContext(LLVMOrcThreadSafeContextRef TSCtx);
#endif
void LLVMOrcDisposeThreadSafeContext(LLVMOrcThreadSafeContextRef TSCtx);
LLVMOrcThreadSafeModuleRef LLVMOrcCreateNewThreadSafeModule(LLVMModuleRef M, LLVMOrcThreadSafeContextRef TSCtx);
LLVMOrcJITTargetMachineBuilderRef LLVMOrcJITTargetMachineBuilderCreateFromTargetMachine(LLVMTargetMachineRef TM);
void LLVMOrcJITDylibAddGenerator(LLVMOrcJITDylibRef JD, LLVMOrcDefinitionGeneratorRef DG);
#if LLVM_VERSION_MAJOR >= 21
LLVMErrorRef LLVMOrcCreateStaticLibrarySearchGeneratorForPath(LLVMOrcDefinitionGeneratorRef *Result,
                                                              LLVMOrcObjectLayerRef ObjLayer, const char *FileName);
#endif
LLVMOrcLLJITBuilderRef LLVMOrcCreateLLJITBuilder(void);
void LLVMOrcLLJITBuilderSetJITTargetMachineBuilder(LLVMOrcLLJITBuilderRef Builder, LLVMOrcJITTargetMachineBuilderRef JTMB);
LLVMErrorRef LLVMOrcCreateLLJIT(LLVMOrcLLJITRef *Result, LLVMOrcLLJITBuilderRef Builder);
LLVMOrcJITDylibRef LLVMOrcLLJITGetMainJITDylib(LLVMOrcLLJITRef J);
LLVMOrcObjectLayerRef LLVMOrcLLJITGetObjLinkingLayer(LLVMOrcLLJITRef J);
LLVMErrorRef LLVMOrcLLJITAddObjectFile(LLVMOrcLLJITRef J, LLVMOrcJITDylibRef JD, LLVMMemoryBufferRef ObjBuffer);
LLVMErrorRef LLVMOrcLLJITAddLLVMIRModule(LLVMOrcLLJITRef J, LLVMOrcJITDylibRef JD, LLVMOrcThreadSafeModuleRef TSM);
LLVMErrorRef LLVMOrcLLJITLookup(LLVMOrcLLJITRef J, LLVMOrcExecutorAddress *Result, const char *Name);
LLVMErrorRef LLVMOrcLLJITEnableDebugSupport(LLVMOrcLLJITRef J);   /* (LLJITUtils.h) */

#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

extern char **environ;

#if LLVM_VERSION_MAJOR < 21
/* LLVM 18 to 20 define LLVMOrcCreateStaticLibrarySearchGeneratorForPath without the TargetTriple
   parameter that their header declares, so with C++ linkage (OrcV2CBindings.cpp): libLLVM exports no
   symbol of that name, only the C++ one bound here (LLVM 21's header drops the parameter) */
#ifdef __APPLE__
#define STATIC_GENERATOR "__Z48LLVMOrcCreateStaticLibrarySearchGeneratorForPathPP32LLVMOrcOpaqueDefinitionGeneratorP24LLVMOrcOpaqueObjectLayerPKc"
#else
#define STATIC_GENERATOR "_Z48LLVMOrcCreateStaticLibrarySearchGeneratorForPathPP32LLVMOrcOpaqueDefinitionGeneratorP24LLVMOrcOpaqueObjectLayerPKc"
#endif
LLVMErrorRef static_generator(LLVMOrcDefinitionGeneratorRef *, LLVMOrcObjectLayerRef, const char *)
  __asm__(STATIC_GENERATOR);
#endif

static const char *self = "lljit";
static int timing;   /* PYSTACHY_TIMING=1: the stage records (utils.py's timing_end) */
static struct timespec last;

static void stage(const char *name) {
  if (!timing) return;
  struct timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  fprintf(stderr, "pystachy-timing\t%s\t%.9f\n", name, (double)(t.tv_sec - last.tv_sec) + (t.tv_nsec - last.tv_nsec) / 1e9);
  last = t;
}

_Noreturn static void fail(const char *what, const char *detail) {
  fprintf(stderr, "%s: %s%s%s\n", self, what, detail && *detail ? ": " : "", detail ? detail : "");
  exit(1);
}

static void check(LLVMErrorRef err, const char *what) {
  if (!err) return;
  char *msg = LLVMGetErrorMessage(err);
  if (what) fprintf(stderr, "%s: %s: %s\n", self, what, msg);
  else fprintf(stderr, "%s: %s\n", self, msg);
  LLVMDisposeErrorMessage(msg);
  exit(1);
}

/* The functions that list NAME (llvm.global_ctors or llvm.global_dtors) names, called in priority order
   (entries of one priority in the list's order) by a new external function FN, which replaces the list;
   0 if the module has none. LLJIT's generic IR platform makes the same function of each list
   (__orc_init_func), which the C API cannot run (it has no LLJIT::initialize). */
static int collect(LLVMModuleRef m, const char *name, const char *fn) {
  LLVMValueRef list = LLVMGetNamedGlobal(m, name);
  if (!list || LLVMIsDeclaration(list)) return 0;
  LLVMValueRef init = LLVMGetInitializer(list);
  unsigned n = init ? (unsigned)LLVMGetNumOperands(init) : 0;   /* (0 for zeroinitializer) */
  LLVMValueRef *fns = calloc(n + 1, sizeof *fns);
  unsigned long long *prio = calloc(n + 1, sizeof *prio);
  if (!fns || !prio) fail("out of memory", NULL);
  unsigned k = 0;
  for (unsigned i = 0; i < n; i++) {
    LLVMValueRef entry = LLVMGetOperand(init, i);
    LLVMValueRef p = LLVMGetAggregateElement(entry, 0), f = LLVMGetAggregateElement(entry, 1);
    if (f && !LLVMIsAFunction(f) && LLVMIsAConstantExpr(f)) f = LLVMGetOperand(f, 0);   /* (a cast) */
    if (!f || !LLVMIsAFunction(f) || !p || !LLVMIsAConstantInt(p)) continue;          /* (null) */
    unsigned long long v = LLVMConstIntGetZExtValue(p);
    unsigned j = k++;
    for (; j > 0 && prio[j - 1] > v; j--) { fns[j] = fns[j - 1]; prio[j] = prio[j - 1]; }
    fns[j] = f;
    prio[j] = v;
  }
  LLVMContextRef ctx = LLVMGetModuleContext(m);
  LLVMValueRef run = LLVMAddFunction(m, fn, LLVMFunctionType(LLVMVoidTypeInContext(ctx), NULL, 0, 0));
  LLVMBuilderRef b = LLVMCreateBuilderInContext(ctx);
  LLVMPositionBuilderAtEnd(b, LLVMAppendBasicBlockInContext(ctx, run, "entry"));
  for (unsigned i = 0; i < k; i++) LLVMBuildCall2(b, LLVMGlobalGetValueType(fns[i]), fns[i], NULL, 0, "");
  LLVMBuildRetVoid(b);
  LLVMDisposeBuilder(b);
  LLVMDeleteGlobal(list);
  free(fns);
  free(prio);
  return 1;
}

static void *lookup(LLVMOrcLLJITRef jit, const char *name) {
  LLVMOrcExecutorAddress addr = 0;
  check(LLVMOrcLLJITLookup(jit, &addr, name), NULL);
  return (void *)(uintptr_t)addr;
}

/* The JIT code's unwind tables (#1924). JITLink hands each object's .eh_frame section to
   __register_frame (ORC's EH-frame registration), where the unwinder finds them; libgcc's, the
   unwinder of glibc systems, takes the whole section. Its FDEs give each function's start as a
   4-byte offset from where that is stored (DW_EH_PE_pcrel | DW_EH_PE_sdata4: JITLink's small code
   model), and libgcc takes an FDE whose start has 0 in those 32 bits for a removed link-once
   function's and ignores it (unwind-dw2-fde.c: "Assume 0 in the representable bits is NULL"). A
   function that JITLink places at a 4 GiB boundary then has no unwind table: an exception raised
   through it stops there and ends the program as though nothing caught it. Only a page's first
   byte lies there, and a code segment's first function starts at one: about one run in 2^20. So
   the runner defines __register_frame and __deregister_frame, which libLLVM's calls reach before
   libgcc's (an executable's symbols come first), and gives libgcc, for a section with such an FDE,
   a copy in which every pointer is absolute and 8 bytes wide (DW_EH_PE_absptr, which libgcc takes
   for a removed function's only when all 64 bits are 0). Any other section goes to it as it is, as
   does one that the copy cannot carry (a pointer encoded otherwise than absolutely or relative to
   where it is stored, a 64-bit length, an augmentation other than z, P, L, R and S, or a CFA
   instruction other than those below, such as DW_CFA_set_loc, whose address has the FDE's
   encoding), and each where the unwinder is LLVM's libunwind, whose __register_frame takes one
   FDE (__unw_add_dynamic_fde names it). lli registers the sections as they are. */
static const uint8_t *eh_leb(const uint8_t *p, const uint8_t *end, uint64_t *v, int sign) {   /* (s)leb128 */
  uint64_t r = 0;
  unsigned s = 0;
  uint8_t b;
  do {
    if (p >= end) return NULL;
    b = *p++;
    if (s < 64) r |= (uint64_t)(b & 127) << s;
    s += 7;
  } while (b & 128);
  if (sign && s < 64 && (b & 64)) r |= ~(uint64_t)0 << s;
  *v = r;
  return p;
}
/* a pointer in DWARF encoding enc at p, as libgcc reads it (0 stays 0, a null pointer), and its
   size; NULL for an encoding the copy does not carry or a pointer that does not fit before end */
static const uint8_t *eh_ptr(const uint8_t *p, const uint8_t *end, int enc, uint64_t *v, int *size) {
  int n;
  switch (enc & 15) {
  case 0: case 4: case 12: n = 8; break;   /* absptr (64-bit), udata8, sdata8 */
  case 3: case 11: n = 4; break;           /* udata4, sdata4 */
  case 2: case 10: n = 2; break;           /* udata2, sdata2 */
  default: return NULL;
  }
  if ((enc & 0x70) > 0x10 || end - p < n) return NULL;   /* (absolute or pc-relative only) */
  uint64_t r = 0;
  memcpy(&r, p, (size_t)n);                /* (little-endian) */
  if ((enc & 8) && n < 8 && (r >> (8 * n - 1) & 1)) r |= ~(uint64_t)0 << (8 * n);
  if (r) {
    if (enc & 0x10) r += (uintptr_t)p;
    if (enc & 0x80) memcpy(&r, (const void *)(uintptr_t)r, 8);   /* indirect */
  }
  *v = r;
  *size = n;
  return p + n;
}
/* 1 if [p, end) holds only CFA instructions that a copy keeps as they are */
static int eh_insns(const uint8_t *p, const uint8_t *end) {
  uint64_t v;
  while (p < end) {
    int op = *p++, legs = 0, block = 0, skip = 0;
    if (op >> 6 == 2) legs = 1;            /* DW_CFA_offset */
    else if (op >> 6) continue;            /* DW_CFA_advance_loc, DW_CFA_restore */
    else switch (op) {
    case 0x00: case 0x0a: case 0x0b: case 0x2d: break;   /* nop, remember_state, restore_state,
                                                            GNU_window_save (AArch64: negate_ra_state) */
    case 0x02: skip = 1; break;            /* advance_loc1, 2, 4 */
    case 0x03: skip = 2; break;
    case 0x04: skip = 4; break;
    case 0x06: case 0x07: case 0x08: case 0x0d: case 0x0e: case 0x13: case 0x2e: legs = 1; break;
    case 0x05: case 0x09: case 0x0c: case 0x11: case 0x12: case 0x14: case 0x15: case 0x2f: legs = 2; break;
    case 0x0f: block = 1; break;           /* def_cfa_expression */
    case 0x10: case 0x16: legs = 1; block = 1; break;   /* expression, val_expression */
    default: return 0;                     /* set_loc (0x01) and those unknown */
    }
    for (; legs; legs--)
      if (!(p = eh_leb(p, end, &v, 0))) return 0;
    if (block && (!(p = eh_leb(p, end, &v, 0)) || v > (uint64_t)(end - p))) return 0;
    if (block) p += v;
    if (skip > end - p) return 0;
    p += skip;
  }
  return 1;
}
/* The copy of the section at sec, written to out (or only measured, out NULL): each record 8-byte
   aligned (padded with DW_CFA_nop), a CIE's augmentation data absolute pointers ('P': the
   personality routine itself, 'L' and 'R': encoding 0), an FDE's start, length and LSDA absolute
   (its CFA instructions, relative to its start, as they were); its size, or 0 where no FDE needs
   it or it cannot carry the section. */
typedef struct { const uint8_t *at; int renc, lenc; size_t to; } EhCie;
static size_t eh_copy(const uint8_t *sec, uint8_t *out) {
  EhCie cies[16];
  int ncie = 0, need = 0, size;
  size_t at = 0;                           /* (the copy's size so far) */
  for (const uint8_t *p = sec;;) {
    uint32_t len, id;
    memcpy(&len, p, 4);
    if (!len) break;
    if (len < 4 || len == 0xffffffff) return 0;
    const uint8_t *end = p + 4 + len, *q = p + 8, *d, *dend;
    memcpy(&id, p + 4, 4);
    uint8_t *o = out ? out + at : NULL;
    uint64_t v;
    size_t n;                              /* (the record's size in the copy, after its length) */
    if (!id) {                             /* a CIE: version to return address column as they were */
      if (ncie == 16) return 0;
      EhCie *c = &cies[ncie++];
      c->at = p; c->to = at; c->renc = 0; c->lenc = -1;
      int version = *q++;
      const char *aug = (const char *)q;
      size_t al = strnlen(aug, (size_t)(end - q));
      if (al == (size_t)(end - q) || aug[0] != 'z') return 0;
      q += al + 1 + (version >= 4 ? 2 : 0);
      if (!(q = eh_leb(q, end, &v, 0)) || !(q = eh_leb(q, end, &v, 1))) return 0;
      if (version == 1) q++;
      else if (!(q = eh_leb(q, end, &v, 0))) return 0;
      const uint8_t *raw = q;
      if (!(q = eh_leb(q, end, &v, 0)) || v > (uint64_t)(end - q)) return 0;
      d = q; dend = q + v;
      size_t augn = 0;
      uint64_t pers = 0;
      for (const char *a = aug + 1; *a; a++) {
        if ((*a == 'R' || *a == 'L' || *a == 'P') && d >= dend) return 0;
        if (*a == 'R') { c->renc = *d++; augn += 1; }
        else if (*a == 'L') { c->lenc = *d++; augn += 1; }
        else if (*a == 'P') { int e = *d++; if (!(d = eh_ptr(d, dend, e, &pers, &size))) return 0; augn += 9; }
        else if (*a != 'S') return 0;
      }
      if (d != dend || c->renc == 0xff || c->lenc == 0xff || !eh_insns(dend, end)) return 0;
      n = 4 + (size_t)(raw - (p + 8)) + 1 + augn + (size_t)(end - dend);
      if (o) {
        uint8_t *w = o + 4;
        memset(w, 0, 4); w += 4;
        memcpy(w, p + 8, (size_t)(raw - (p + 8))); w += raw - (p + 8);
        *w++ = (uint8_t)augn;
        for (const char *a = aug + 1; *a; a++) {
          if (*a == 'R' || *a == 'L') *w++ = 0;
          else if (*a == 'P') { *w++ = 0; memcpy(w, &pers, 8); w += 8; }
        }
        memcpy(w, dend, (size_t)(end - dend));
      }
    } else {                               /* an FDE of a CIE before it */
      EhCie *c = NULL;
      for (int k = 0; k < ncie; k++)
        if (cies[k].at == p + 4 - id) c = &cies[k];
      uint64_t pc, range, lsda = 0;
      int psize;
      if (!c || !(q = eh_ptr(q, end, c->renc, &pc, &psize)) || !(q = eh_ptr(q, end, c->renc & 15, &range, &size)))
        return 0;
      if (psize < 8 && pc && !(pc & (((uint64_t)1 << 8 * psize) - 1))) need = 1;   /* (what libgcc ignores) */
      if (!(q = eh_leb(q, end, &v, 0)) || v > (uint64_t)(end - q)) return 0;
      d = q; dend = q + v;
      if (c->lenc >= 0 && !(d = eh_ptr(d, dend, c->lenc, &lsda, &size))) return 0;
      if (d != dend || !eh_insns(dend, end)) return 0;
      n = 4 + 16 + 1 + (c->lenc >= 0 ? 8 : 0) + (size_t)(end - dend);
      if (o) {
        uint32_t back = (uint32_t)(at + 4 - c->to);   /* (from this field to the CIE's copy) */
        uint8_t *w = o + 4;
        memcpy(w, &back, 4); memcpy(w + 4, &pc, 8); memcpy(w + 12, &range, 8); w += 20;
        *w++ = c->lenc >= 0 ? 8 : 0;
        if (c->lenc >= 0) { memcpy(w, &lsda, 8); w += 8; }
        memcpy(w, dend, (size_t)(end - dend));
      }
    }
    size_t pad = (8 - (4 + n) % 8) % 8;
    if (o) {
      uint32_t l = (uint32_t)(n + pad);
      memcpy(o, &l, 4);
      memset(o + 4 + n, 0, pad);
    }
    at += 4 + n + pad;
    p = end;
  }
  if (out) memset(out + at, 0, 4);         /* (the terminator) */
  return need ? at + 4 : 0;
}
typedef struct EhCopy { const void *sec; uint8_t *copy; struct EhCopy *next; } EhCopy;
static EhCopy *eh_copies;                  /* (the sections given to libgcc as copies) */
static int eh_lock;
static void eh_take(void) { while (__atomic_exchange_n(&eh_lock, 1, __ATOMIC_ACQUIRE)) {} }
static void eh_give(void) { __atomic_store_n(&eh_lock, 0, __ATOMIC_RELEASE); }
void __register_frame(void *sec) {
  static void (*reg)(void *);
  if (!reg) *(void **)&reg = dlsym(RTLD_NEXT, "__register_frame");
  if (!reg) return;
  uint32_t head[2];
  memcpy(head, sec, 8);
  size_t n = 0;
  if (__BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__ && head[0] && !head[1] && !dlsym(RTLD_DEFAULT, "__unw_add_dynamic_fde"))
    n = eh_copy(sec, NULL);                /* (a section, starting with a CIE, to libgcc) */
  EhCopy *e = n ? malloc(sizeof *e) : NULL;
  uint8_t *copy = e ? malloc(n) : NULL;
  if (copy && eh_copy(sec, copy) == n) {
    e->sec = sec; e->copy = copy;
    eh_take(); e->next = eh_copies; eh_copies = e; eh_give();
    reg(copy);
    return;
  }
  free(copy);
  free(e);
  reg(sec);
}
void __deregister_frame(void *sec) {
  static void (*dereg)(void *);
  if (!dereg) *(void **)&dereg = dlsym(RTLD_NEXT, "__deregister_frame");
  EhCopy *e = NULL;
  eh_take();
  for (EhCopy **l = &eh_copies; *l; l = &(*l)->next)
    if ((*l)->sec == sec) { e = *l; *l = e->next; break; }
  eh_give();
  if (dereg) dereg(e ? e->copy : sec);
  if (e) { free(e->copy); free(e); }
}

/* -self-check's module: two constructors, listed out of their priorities' order (1 then 2 makes x 12),
   main, which writes its last argument through the C library (a process symbol) and returns x + argc
   if argv ends with a null pointer, as C's does (else 0), and a destructor, which writes after main
   has returned */
static const char check_ir[] =
  "@x = internal global i32 0\n"
  "@m = private constant [6 x i8] c\"lljit\\00\"\n"
  "@llvm.global_ctors = appending global [2 x { i32, ptr, ptr }] [{ i32, ptr, ptr } { i32 200, ptr @two, ptr null },"
  " { i32, ptr, ptr } { i32 100, ptr @one, ptr null }]\n"
  "@llvm.global_dtors = appending global [1 x { i32, ptr, ptr }] [{ i32, ptr, ptr } { i32 0, ptr @fini, ptr null }]\n"
  "declare i32 @puts(ptr)\n"
  "define internal void @one() {\n  %v = load i32, ptr @x\n  %w = mul i32 %v, 10\n  %r = add i32 %w, 1\n"
  "  store i32 %r, ptr @x\n  ret void\n}\n"
  "define internal void @two() {\n  %v = load i32, ptr @x\n  %w = mul i32 %v, 10\n  %r = add i32 %w, 2\n"
  "  store i32 %r, ptr @x\n  ret void\n}\n"
  "define internal void @fini() {\n  %r = call i32 @puts(ptr @m)\n  ret void\n}\n"
  "define i32 @main(i32 %argc, ptr %argv) {\n  %n = sub i32 %argc, 1\n  %i = sext i32 %n to i64\n"
  "  %p = getelementptr ptr, ptr %argv, i64 %i\n  %a = load ptr, ptr %p\n  %r = call i32 @puts(ptr %a)\n"
  "  %e = sext i32 %argc to i64\n  %q = getelementptr ptr, ptr %argv, i64 %e\n  %z = load ptr, ptr %q\n"
  "  %ok = icmp eq ptr %z, null\n  %v = load i32, ptr @x\n  %s = add i32 %v, %argc\n"
  "  %t = select i1 %ok, i32 %s, i32 0\n  ret i32 %t\n}\n";

int main(int argc, char **argv) {
  const char *t = getenv("PYSTACHY_TIMING");
  timing = t && !strcmp(t, "1");
  if (timing) clock_gettime(CLOCK_MONOTONIC, &last);
  unsigned major = 0, minor, patch;
  LLVMGetVersion(&major, &minor, &patch);
  if (major != LLVM_VERSION_MAJOR) {
    fprintf(stderr, "%s: built for LLVM %d, but libLLVM is %u.%u.%u\n", self, LLVM_VERSION_MAJOR, major, minor, patch);
    return 1;
  }
  LLVMCodeGenOptLevel level = LLVMCodeGenLevelDefault;   /* (lli's ORC level) */
  const char **llvmopts = calloc((size_t)argc + 1, sizeof *llvmopts);
  const char **objects = calloc((size_t)argc + 1, sizeof *objects);
  const char **archives = calloc((size_t)argc + 1, sizeof *archives);
  if (!llvmopts || !objects || !archives) fail("out of memory", NULL);
  int nllvm = 0, nobj = 0, nar = 0, selfcheck = 0, i = 1;
  llvmopts[nllvm++] = self;
  for (; i < argc && argv[i][0] == '-'; i++) {
    const char *a = argv[i];
    if (!strcmp(a, "--")) { i++; break; }
    if (a[1] == '-' && a[2]) a++;   /* (--name as -name, as LLVM's option parser takes it) */
    if (!strcmp(a, "-O0")) level = LLVMCodeGenLevelNone;
    else if (!strcmp(a, "-O1")) level = LLVMCodeGenLevelLess;
    else if (!strcmp(a, "-O2")) level = LLVMCodeGenLevelDefault;
    else if (!strcmp(a, "-O3")) level = LLVMCodeGenLevelAggressive;
    else if (!strcmp(a, "-self-check")) selfcheck = 1;
    else if (!strncmp(a, "-dlopen=", 8)) {
      /* (lli's loadDylibs: before anything else, where the JIT's process symbols find them) */
      if (LLVMLoadLibraryPermanently(a + 8)) {
        const char *why = dlerror();
        fail(why ? why : a + 8, why ? NULL : "cannot be loaded");
      }
    } else if (!strncmp(a, "-extra-object=", 14)) objects[nobj++] = a + 14;
    else if (!strncmp(a, "-extra-archive=", 15)) archives[nar++] = a + 15;
    else llvmopts[nllvm++] = argv[i];
  }
  if (selfcheck == (i < argc)) fail(selfcheck ? "-self-check takes no input" : "no input file", NULL);
  const char *input = selfcheck ? "self-check" : argv[i++];
  if (nllvm > 1) LLVMParseCommandLineOptions(nllvm, llvmopts, "Pystachy's JIT runner\n");
  LLVMInitializeNativeTarget();
  LLVMInitializeNativeAsmPrinter();

  /* the program's module, read whole (lli's loadModule: parseIRFile) */
  LLVMMemoryBufferRef buf;
  char *msg = NULL;
  if (selfcheck) buf = LLVMCreateMemoryBufferWithMemoryRangeCopy(check_ir, sizeof check_ir - 1, input);
  else if (LLVMCreateMemoryBufferWithContentsOfFile(input, &buf, &msg)) fail(input, msg);
  LLVMModuleRef mod;
#if LLVM_VERSION_MAJOR >= 21   /* (21 removed LLVMOrcThreadSafeContextGetContext) */
  LLVMContextRef ctx = LLVMContextCreate();
  int bad = selfcheck ? LLVMParseIRInContext(ctx, buf, &mod, &msg) : LLVMParseBitcodeInContext2(ctx, buf, &mod);
  LLVMOrcThreadSafeContextRef tsc = bad ? NULL : LLVMOrcCreateNewThreadSafeContextFromLLVMContext(ctx);
#else
  LLVMOrcThreadSafeContextRef tsc = LLVMOrcCreateNewThreadSafeContext();
  LLVMContextRef ctx = LLVMOrcThreadSafeContextGetContext(tsc);
  int bad = selfcheck ? LLVMParseIRInContext(ctx, buf, &mod, &msg) : LLVMParseBitcodeInContext2(ctx, buf, &mod);
#endif
  if (bad) fail(input, msg ? msg : "invalid bitcode");
  if (!selfcheck) LLVMDisposeMemoryBuffer(buf);   /* (LLVMParseIRInContext takes the buffer) */
  int ctors = collect(mod, "llvm.global_ctors", "__pystachy_lljit_init");
  int dtors = collect(mod, "llvm.global_dtors", "__pystachy_lljit_fini");
  stage("program.jit_load");

  /* the target: the module's triple (lli: JITTargetMachineBuilder(TT)) and no CPU or features beyond
     it (lli's -mcpu and -mattr defaults), at the level selected; LLJIT makes JITLink's relocation
     model PIC and its code model small */
  char *triple = LLVMGetTarget(mod)[0] ? strdup(LLVMGetTarget(mod)) : LLVMGetDefaultTargetTriple();
  LLVMTargetRef target;
  if (!triple || LLVMGetTargetFromTriple(triple, &target, &msg)) fail(triple ? triple : "no target", msg);
  LLVMTargetMachineRef tm = LLVMCreateTargetMachine(target, triple, "", "", level, LLVMRelocPIC, LLVMCodeModelJITDefault);
  if (!tm) fail(triple, "no target machine");
  LLVMOrcLLJITBuilderRef builder = LLVMOrcCreateLLJITBuilder();
  LLVMOrcLLJITBuilderSetJITTargetMachineBuilder(builder, LLVMOrcJITTargetMachineBuilderCreateFromTargetMachine(tm));
  LLVMOrcLLJITRef jit;
  check(LLVMOrcCreateLLJIT(&jit, builder), NULL);
  /* objects with debug information registered with the GDB JIT interface, which debuggers and
     profilers read (lli's tryEnableDebugSupport, whose failure is no error either) */
  LLVMErrorRef debug = LLVMOrcLLJITEnableDebugSupport(jit);
  if (debug) LLVMConsumeError(debug);
  LLVMOrcJITDylibRef jd = LLVMOrcLLJITGetMainJITDylib(jit);
  check(LLVMOrcLLJITAddLLVMIRModule(jit, jd, LLVMOrcCreateNewThreadSafeModule(mod, tsc)), NULL);
  LLVMOrcDisposeThreadSafeContext(tsc);   /* (the module keeps its context alive) */
  for (int k = 0; k < nar; k++) {
    LLVMOrcDefinitionGeneratorRef gen;
#if LLVM_VERSION_MAJOR >= 21
    check(LLVMOrcCreateStaticLibrarySearchGeneratorForPath(&gen, LLVMOrcLLJITGetObjLinkingLayer(jit), archives[k]), NULL);
#else
    check(static_generator(&gen, LLVMOrcLLJITGetObjLinkingLayer(jit), archives[k]), NULL);
#endif
    LLVMOrcJITDylibAddGenerator(jd, gen);
  }
  for (int k = 0; k < nobj; k++) {
    if (LLVMCreateMemoryBufferWithContentsOfFile(objects[k], &buf, &msg)) fail(objects[k], msg);
    check(LLVMOrcLLJITAddObjectFile(jit, jd, buf), NULL);
  }

  /* the first lookup compiles the module and links it with what it needs */
  void (*init)(void) = ctors ? (void (*)(void))lookup(jit, "__pystachy_lljit_init") : NULL;
  int (*entry)(int, char **, char **) = (int (*)(int, char **, char **))lookup(jit, "main");
  void (*fini)(void) = dtors ? (void (*)(void))lookup(jit, "__pystachy_lljit_fini") : NULL;
  stage("program.jit_codegen");

  /* the input's name, -self-check's two arguments, the program's, then argv's null pointer */
  char **args = calloc(1 + (selfcheck ? 2 : 0) + (size_t)(argc - i) + 1, sizeof *args);
  if (!args) fail("out of memory", NULL);
  int n = 0;
  args[n++] = (char *)input;   /* (lli's runAsMain: argv[0] is the input's name) */
  if (selfcheck) {
    args[n++] = (char *)"one";
    args[n++] = (char *)"two";
  }
  for (; i < argc; i++) args[n++] = argv[i];
  if (init) init();
  int status = entry(n, args, environ);
  if (fini) fini();
  if (selfcheck) {   /* (two arguments: x 12 + argc 3; the driver checks what was written) */
    fflush(stdout);
    return status == 15 ? 0 : 1;
  }
  return status;   /* (exit(status), with the code still mapped while the C library's exit handlers run) */
}
