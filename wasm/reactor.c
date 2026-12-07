/* runtime.wasm's entry (wasm/README.md): a WASI reactor that a program module, compiled from
   typed IR without LLVM (wasm/tir_wasm.py), runs on. wasm/run.mjs instantiates it, allocates the
   program's data with its malloc, instantiates the program, which imports its memory and
   functions, and calls pys_wasi_run: the program's arguments, pys_init, the program's module
   code (its export init, which this module imports as program.init), pys_finish. */
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <unwind.h>
#include <wasi/api.h>

typedef int64_t I;
void pys_init(int argc, char **argv, char *sb, I **roots, I nroots);
void pys_finish(void);
__attribute__((import_module("program"), import_name("init"))) void program_init(void);
__attribute__((import_module("program"), import_name("raise"))) void program_raise(void *exc);

/* A row per static class in the finalized module, in O<id> order. Each function
   pointer is a wasm32 index in the table shared by the reactor and the guest.
   Calling here lets a Python exception unwind directly back into guest code. */
typedef struct {
  void *(*repr)(void *, void *);
  _Bool (*eq)(void *, void *);
  _Bool (*cmp)(I, void *, void *);
  I (*hash)(void *);
} ObjectDispatch;
_Static_assert(sizeof(ObjectDispatch) == 16, "wasm32 object dispatch row");
_Static_assert(offsetof(ObjectDispatch, repr) == 0 && offsetof(ObjectDispatch, eq) == 4 &&
               offsetof(ObjectDispatch, cmp) == 8 && offsetof(ObjectDispatch, hash) == 12,
               "wasm32 object dispatch columns");

static const ObjectDispatch *object_dispatch;
static uint32_t object_classes;

void pys_wasi_set_object_dispatch(const ObjectDispatch *rows, uint32_t count) {
  object_dispatch = rows;
  object_classes = count;
}

static const ObjectDispatch *object_row(I id) {
  if ((uint64_t)id >= object_classes) __builtin_trap();
  return &object_dispatch[(uint32_t)id];
}

void *pys_obj_repr(I c, I a, I b) {
  const ObjectDispatch *row = object_row(c);
  if (!row->repr) __builtin_trap();
  return row->repr((void *)(uintptr_t)a, (void *)(uintptr_t)b);
}

I pys_obj_eq(I c, I a, I b) {
  /* An H<id> key calls equality with -1 - id to request its hash. */
  const ObjectDispatch *row = object_row(c < 0 ? -1 - c : c);
  if (c < 0) {
    if (!row->hash) __builtin_trap();
    return row->hash((void *)(uintptr_t)a);
  }
  if (!row->eq) __builtin_trap();
  return row->eq((void *)(uintptr_t)a, (void *)(uintptr_t)b);
}

/* Dynamic Any's comparisons by a class's own methods, as lower_module.gen_dispatch's
   pys_obj_cmp makes them: pys_obj_cmp(-1 - id, 0, a, b) is a != b where the class defines
   __ne__ (DF_NE: @o.ne.<class>), and pys_obj_cmp(-1 - id, op, a, b) with op 1 to 6 a's
   comparison with b, an Any value of another type (DF_X: @o.x.<class>). */
typedef struct {
  _Bool (*ne)(void *, void *);
  I (*x)(I, void *, void *);
} DynamicDispatch;
_Static_assert(sizeof(DynamicDispatch) == 8, "wasm32 dynamic dispatch row");

static const DynamicDispatch *dynamic_dispatch;

void pys_wasi_set_dynamic_dispatch(const DynamicDispatch *rows, uint32_t count) {
  if (count != object_classes) __builtin_trap();   /* (one row a class ID, as object_dispatch's) */
  dynamic_dispatch = rows;
}

I pys_obj_cmp(I c, I op, I a, I b) {
  if (c < 0) {
    if (!dynamic_dispatch) __builtin_trap();
    const DynamicDispatch *dyn = &dynamic_dispatch[object_row(-1 - c) - object_dispatch];
    if (op == 0 && dyn->ne) return dyn->ne((void *)(uintptr_t)a, (void *)(uintptr_t)b);
    if (!dyn->x) __builtin_trap();
    return dyn->x(op, (void *)(uintptr_t)a, (void *)(uintptr_t)b);
  }
  const ObjectDispatch *row = object_row(c);
  if (!row->cmp) __builtin_trap();
  return row->cmp(op, (void *)(uintptr_t)a, (void *)(uintptr_t)b);
}

/* The header is the first field of runtime.c's Exc. While a direct program is running,
   the host throws that pointer with the tag imported by its landing pads. If the pointer
   escaped the program, the host lets the first unwind from pys_throw return to C to report it. Exceptions
   from guest callbacks during reporting or pys_finish still use the guest tag. */
_Unwind_Reason_Code _Unwind_ForcedUnwind(struct _Unwind_Exception *e, _Unwind_Stop_Fn stop, void *arg) {
  (void)stop; (void)arg;
  program_raise(e);
  return _URC_END_OF_STACK;
}

/* The guest start function supplies the addresses of its global pointer slots.
   The host relocates their table before entering pys_wasi_run. */
static I **program_roots;
static uint32_t program_nroots;
__attribute__((export_name("pys_wasi_set_global_roots")))
void pys_wasi_set_global_roots(I **roots, uint32_t count) {
  program_roots = roots;
  program_nroots = count;
}

/* The guest's start function calls this when the program keeps its reference locals where the
   collector's stack scan reads them (tir_wasm.py's guest roots). Without it, collection stays off. */
extern int wasi_guest_unrooted;
static int guest_rooted;
__attribute__((export_name("pys_wasi_set_guest_roots")))
void pys_wasi_set_guest_roots(void) { guest_rooted = 1; }

__attribute__((export_name("pys_wasi_run"))) int pys_wasi_run(void) {
  __wasi_size_t argc, size;
  if (__wasi_args_sizes_get(&argc, &size)) abort();
  char **argv = calloc(argc + 1, sizeof *argv), *buf = malloc(size);
  if (!argv || !buf || __wasi_args_get((uint8_t **)argv, (uint8_t *)buf)) abort();
  wasi_guest_unrooted = !guest_rooted;
  pys_init((int)argc, argv, __builtin_frame_address(0), program_roots, program_nroots);
  program_init();
  pys_finish();
  return 0;
}
