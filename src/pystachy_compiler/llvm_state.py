"""LLVM output owned by one lowering attempt, separate from frontend state.

Only lowering.py and lower_module.py consume this state, through the module they lower
(IRModule.llvm). Semantic and ABI decisions remain in the finalized typed IR and the
module's tables; each IRModule starts with an empty LLVMState, as a typed-IR reader does.
The frontend's Gen holds none, so Frame save/restore and dry traversal cannot reach it.
"""


class LLVMFunctionState:
    def __init__(self):
        self.lowblk = ""  # the block being lowered (gen.start's phi names it)
        # Field addresses and their LLVM TBAA access tags. Another function's %tN
        # is no field address of this one.
        self.ftags: dict[str, str] = {}
        # Tuple values returned by value, their stored slots (by "%tN k"), and
        # aggregate call results with their LLVM types.
        self.vtuples: dict[str, bool] = {}
        self.vslots: dict[str, str] = {}
        self.vaggs: dict[str, str] = {}
        # Slots packed from str constants (slot.pack of an @s. symbol), whose str == str
        # calls go through pys.streq
        self.strconsts: dict[str, bool] = {}


class LLVMState:
    def __init__(self):
        # Completed function chunks and the current function's lines, in order.
        self.out: list[str] = []
        self.function = LLVMFunctionState()
        # Builtin layouts referenced by lowered operations: lower_module declares
        # the corresponding runtime classes only when one is used.
        self.rangeused = False
        self.objectused = False
        self.complexused = False
        # Helpers and intrinsics needed by lowered generator and recursion ops.
        self.gendrops = False
        self.gendrops_counted = False
        self.entries = False
        self.resumes_counted = False
        self.coros = False
        # Whether a str == str call against a str constant used the pys.streq helper.
        self.streq = False
        # Module-wide TBAA numbers, by "<class> <index>" of the class that lays
        # out the field, and whether each class's members all have known sizes.
        self.tbaa: dict[str, int] = {}
        self.tbaacls: dict[str, bool] = {}

    def begin_function(self) -> None:
        # A single reset point keeps every function's scratch separate while the
        # module's output, declarations and metadata keep accumulating.
        self.function = LLVMFunctionState()
