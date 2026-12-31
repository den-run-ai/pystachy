"""Gen component of the self-hosting Pystachy compiler."""
from __future__ import annotations
from src.pystachy_compiler.diagnostics import STATICFILES, Rejoin
from src.pystachy_compiler.source_lines import SourceLines, wanted
from src.pystachy_compiler.scalar_ir import (
    gen_scalar as scalar_ir_scalar,
    gen_scalar_cast as scalar_ir_scalar_cast,
    gen_scalar_cmp as scalar_ir_scalar_cmp,

    gen_verify_scalar as scalar_ir_verify_scalar,
)
from src.pystachy_compiler.union_arithmetic import (
    gen_ucmp as union_arithmetic_ucmp,
    gen_ucontains as union_arithmetic_ucontains,
    gen_uorder as union_arithmetic_uorder,
    gen_uidentity as union_arithmetic_uidentity,
    gen_uvalue_orders as union_arithmetic_uvalue_orders,
    gen_unumeric as union_arithmetic_unumeric,
    gen_unumeric_case as union_arithmetic_unumeric_case,
    gen_uorders as union_arithmetic_uorders,
    gen_unequal_types as union_arithmetic_unequal_types,
    gen_usplit as union_arithmetic_usplit,
)
from src.pystachy_compiler.memory_ir import (
    gen_mload as memory_ir_mload,
    gen_mstore as memory_ir_mstore,
    gen_maddr as memory_ir_maddr,
    gen_verify_memory as memory_ir_verify_memory,
)
from src.pystachy_compiler.bigints import (
    gen_big_builtin as bigints_big_builtin,
    gen_big_method as bigints_big_method,
    gen_big_compare as bigints_big_compare,
    gen_big_binop as bigints_big_binop,
    gen_int_policy as bigints_int_policy,
    gen_read_policy as bigints_read_policy,
    gen_big as bigints_big,
    gen_big_lo as bigints_big_lo,
    gen_big_hi as bigints_big_hi,
    gen_to_big as bigints_to_big,
    gen_big_fits as bigints_big_fits,
    gen_big_call as bigints_big_call,
    gen_big_arith as bigints_big_arith,
    gen_big_known as bigints_big_known,
    gen_big_truediv as bigints_big_truediv,
    gen_big_unary as bigints_big_unary,
    gen_big_abs as bigints_big_abs,
    gen_big_cmp as bigints_big_cmp,
    gen_big_float_cmp as bigints_big_float_cmp,
    gen_big_truth as bigints_big_truth,
    gen_big_str as bigints_big_str,
    gen_big_hash as bigints_big_hash,
    gen_big_float as bigints_big_float,
    gen_big_narrow as bigints_big_narrow,
    gen_big_index as bigints_big_index,
    gen_big_byte as bigints_big_byte,
    gen_big_parse as bigints_big_parse,
    gen_big_item as bigints_big_item,
    gen_big_tuple_hash as bigints_big_tuple_hash,
    gen_big_tuple_view as bigints_big_tuple_view,
    gen_big_view_test as bigints_big_view_test,
    gen_big_tuple_narrow as bigints_big_tuple_narrow,
    gen_big_box as bigints_big_box,
    gen_big_unbox as bigints_big_unbox,
    gen_big_opt_narrow as bigints_big_opt_narrow,
    gen_big_opt_str as bigints_big_opt_str,
    gen_big_opt_hash as bigints_big_opt_hash,
    gen_big_opt_or as bigints_big_opt_or,
    gen_big_status as bigints_big_status,
    gen_big_len as bigints_big_len,
    gen_big_slot as bigints_big_slot,
    gen_big_list_value as bigints_big_list_value,
    gen_item_type as bigints_item_type,
    gen_big_list_store as bigints_big_list_store,
    gen_list_coerce as bigints_list_coerce,
    gen_list_hold as bigints_list_hold,
    gen_big_items as bigints_big_items,
    gen_update_pairs as bigints_update_pairs,
    gen_search_hold as bigints_search_hold,
    gen_held_read as bigints_held_read,
    gen_held_default as bigints_held_default,
    gen_held_pair as bigints_held_pair,
    gen_key_hold as bigints_key_hold,
    gen_held_value as bigints_held_value,
    gen_dict_int as bigints_dict_int,
    gen_big_dict_value as bigints_big_dict_value,
    gen_dict_bigkey as bigints_dict_bigkey,
    gen_key_coerce as bigints_key_coerce,
    gen_key_slot as bigints_key_slot,
    gen_big_key_entry as bigints_big_key_entry,
    gen_dict_key_args as bigints_dict_key_args,
    gen_dict_key_fn as bigints_dict_key_fn,
    gen_dict_put as bigints_dict_put,
    gen_big_key as bigints_big_key,
    gen_dict_value as bigints_dict_value,
    gen_dict_key as bigints_dict_key,
    gen_big_dict_key as bigints_big_dict_key,
    gen_dict_box as bigints_dict_box,
    gen_big_dict_method as bigints_big_dict_method,
    gen_big_dict_call as bigints_big_dict_call,
    gen_big_popitem as bigints_big_popitem,
    gen_dict_store as bigints_dict_store,
    gen_set_int as bigints_set_int,
    gen_big_set_value as bigints_big_set_value,
    gen_set_value as bigints_set_value,
    gen_set_coerce as bigints_set_coerce,
    gen_set_store as bigints_set_store,
    gen_big_set_method as bigints_big_set_method,
    gen_big_list_minmax as bigints_big_list_minmax,
    gen_big_list_find as bigints_big_list_find,
    gen_big_list_method as bigints_big_list_method,
    gen_big_hashed as bigints_big_hashed,
    gen_bool_numeric as bigints_bool_numeric,
    gen_big_tuple_repr as bigints_big_tuple_repr,
    gen_big_literal as bigints_big_literal,
)
from src.pystachy_compiler.dynamic import (
    gen_dyn_again as dynamic_dyn_again,
    gen_dyn_ahead as dynamic_dyn_ahead,
    gen_dyn_arith as dynamic_dyn_arith,
    gen_dyn_arity as dynamic_dyn_arity,
    gen_dyn_arm as dynamic_dyn_arm,
    gen_dyn_asked as dynamic_dyn_asked,
    gen_dyn_bind as dynamic_dyn_bind,
    gen_dyn_body as dynamic_dyn_body,
    gen_dyn_bound as dynamic_dyn_bound,
    gen_dyn_index as dynamic_dyn_index,
    gen_dyn_box as dynamic_dyn_box,
    gen_dyn_id_box as dynamic_dyn_id_box,
    gen_dyn_boxable as dynamic_dyn_boxable,
    gen_dyn_builtin as dynamic_dyn_builtin,
    gen_dyn_update as dynamic_dyn_update,
    gen_dyn_tuple as dynamic_dyn_tuple,
    gen_dyn_hasattr as dynamic_dyn_hasattr,
    gen_dyn_builtin_arg as dynamic_dyn_builtin_arg,
    gen_dyn_builtin_methods as dynamic_dyn_builtin_methods,
    gen_dyn_builtin_takes as dynamic_dyn_builtin_takes,
    gen_dyn_percent as dynamic_dyn_percent,
    gen_dyn_call as dynamic_dyn_call,
    gen_dyn_call_args as dynamic_dyn_call_args,
    gen_dyn_call_value as dynamic_dyn_call_value,
    gen_dyn_star_call as dynamic_dyn_star_call,
    gen_dyn_callables as dynamic_dyn_callables,
    gen_dyn_check as dynamic_dyn_check,
    gen_dyn_class_type as dynamic_dyn_class_type,
    gen_dyn_cmp2 as dynamic_dyn_cmp2,
    gen_dyn_compare as dynamic_dyn_compare,
    gen_dyn_contains as dynamic_dyn_contains,
    gen_dyn_delitem as dynamic_dyn_delitem,
    gen_dyn_dispatcher as dynamic_dyn_dispatcher,
    gen_dyn_dry as dynamic_dyn_dry,
    gen_dyn_dispatchers as dynamic_dyn_dispatchers,
    gen_dyn_fallback as dynamic_dyn_fallback,
    gen_dyn_field_stores as dynamic_dyn_field_stores,
    gen_dyn_fields as dynamic_dyn_fields,
    gen_dyn_float as dynamic_dyn_float,
    gen_dyn_real as dynamic_dyn_real,
    gen_dyn_format as dynamic_dyn_format,
    gen_dyn_fn_arms as dynamic_dyn_fn_arms,
    gen_dyn_fn_box as dynamic_dyn_fn_box,
    gen_dyn_fn_takes as dynamic_dyn_fn_takes,
    gen_dyn_fn_type as dynamic_dyn_fn_type,
    gen_dyn_kind_type as dynamic_dyn_kind_type,
    gen_dyn_fresh as dynamic_dyn_fresh,
    gen_dyn_packed_fixed as dynamic_dyn_packed_fixed,
    gen_declined_at as dynamic_declined_at,
    gen_wanted_at as dynamic_wanted_at,
    gen_set_param as dynamic_set_param,
    gen_set_fglob as dynamic_set_fglob,
    gen_set_pending as dynamic_set_pending,
    gen_set_ftype as dynamic_set_ftype,
    gen_set_lastikey as dynamic_set_lastikey,
    gen_set_refl as dynamic_set_refl,
    gen_joins_again as dynamic_joins_again,
    gen_join_reads as dynamic_join_reads,
    gen_joins_settled as dynamic_joins_settled,
    gen_redeclined as dynamic_redeclined,
    gen_refine_global as dynamic_refine_global,
    gen_undo_hole as dynamic_undo_hole,
    gen_tried as dynamic_tried,
    gen_dyn_packed_fixed_fn as dynamic_dyn_packed_fixed_fn,
    gen_dyn_attr_runtime as dynamic_dyn_attr_runtime,
    gen_dyn_fresh_items as dynamic_dyn_fresh_items,
    gen_dyn_dir as dynamic_dyn_dir,
    gen_dyn_vars as dynamic_dyn_vars,
    gen_dyn_getattr as dynamic_dyn_getattr,
    gen_dyn_getitem as dynamic_dyn_getitem,
    gen_dyn_global_ahead as dynamic_dyn_global_ahead,
    gen_dyn_guessed as dynamic_dyn_guessed,
    gen_dyn_hash as dynamic_dyn_hash,
    gen_json_any as dynamic_json_any,
    gen_dyn_id_held as dynamic_dyn_id_held,
    gen_lazy_field as dynamic_lazy_field,
    gen_proven_call as dynamic_proven_call,
    gen_id_move as dynamic_id_move,
    gen_id_live as dynamic_id_live,
    gen_id_dead as dynamic_id_dead,
    gen_id_quiet_copy as dynamic_id_quiet_copy,
    gen_id_stmt as dynamic_id_stmt,
    gen_lazy_fields as dynamic_lazy_fields,
    gen_lazy_test as dynamic_lazy_test,
    gen_lazy_value as dynamic_lazy_value,
    gen_lazy_inert as dynamic_lazy_inert,
    gen_lazy_barrier as dynamic_lazy_barrier,
    gen_lazy_resolve as dynamic_lazy_resolve,
    gen_lazy_store as dynamic_lazy_store,
    gen_lazy_assign as dynamic_lazy_assign,
    gen_lazy_on as dynamic_lazy_on,
    gen_lazy_share as dynamic_lazy_share,
    gen_lazy_while as dynamic_lazy_while,
    gen_dyn_id_read as dynamic_dyn_id_read,
    gen_dyn_id_fresh as dynamic_dyn_id_fresh,
    gen_dyn_id_arg as dynamic_dyn_id_arg,
    gen_dyn_id_store as dynamic_dyn_id_store,
    gen_dyn_identity as dynamic_dyn_identity,
    gen_dyn_search_same as dynamic_dyn_search_same,
    gen_dyn_int as dynamic_dyn_int,
    gen_dyn_isa as dynamic_dyn_isa,
    gen_dyn_isinst as dynamic_dyn_isinst,
    gen_dyn_seq_types as dynamic_dyn_seq_types,
    gen_dyn_seq_regular as dynamic_dyn_seq_regular,
    gen_dyn_isinst_types as dynamic_dyn_isinst_types,
    gen_dyn_items_ahead as dynamic_dyn_items_ahead,
    gen_dyn_len as dynamic_dyn_len,
    gen_dyn_lookup as dynamic_dyn_lookup,
    gen_dyn_method as dynamic_dyn_method,
    gen_dyn_method_found as dynamic_dyn_method_found,
    gen_dyn_mixed as dynamic_dyn_mixed,
    gen_dyn_narrow_type as dynamic_dyn_narrow_type,
    gen_dyn_narrowed as dynamic_dyn_narrowed,
    gen_dyn_none_first as dynamic_dyn_none_first,
    gen_dyn_payload as dynamic_dyn_payload,
    gen_dyn_raw as dynamic_dyn_raw,
    gen_dyn_object_only as dynamic_dyn_object_only,
    gen_dyn_policy as dynamic_dyn_policy,
    gen_dyn_pairs as dynamic_dyn_pairs,
    gen_static_value as dynamic_static_value,
    gen_class_identity as dynamic_class_identity,
    gen_fn_identity as dynamic_fn_identity,
    gen_global_identity as dynamic_global_identity,
    gen_idhere as dynamic_idhere,
    gen_dyn_proven_int as dynamic_dyn_proven_int,
    gen_dyn_reflected as dynamic_dyn_reflected,
    gen_dyn_repr as dynamic_dyn_repr,
    gen_dyn_return as dynamic_dyn_return,
    gen_dyn_select as dynamic_dyn_select,
    gen_dyn_setattr as dynamic_dyn_setattr,
    gen_dyn_setitem as dynamic_dyn_setitem,
    gen_dyn_slice as dynamic_dyn_slice,
    gen_dyn_stores_ahead as dynamic_dyn_stores_ahead,
    gen_dyn_str as dynamic_dyn_str,
    gen_dyn_sum as dynamic_dyn_sum,
    gen_dyn_sum_slots as dynamic_dyn_sum_slots,
    gen_dyn_sum_start as dynamic_dyn_sum_start,
    gen_dyn_sum_item as dynamic_dyn_sum_item,
    gen_dyn_sum_end as dynamic_dyn_sum_end,
    gen_dyn_supports as dynamic_dyn_supports,
    gen_dyn_tagged_type as dynamic_dyn_tagged_type,
    gen_dyn_takes as dynamic_dyn_takes,
    gen_dyn_test as dynamic_dyn_test,
    gen_dyn_truth as dynamic_dyn_truth,
    gen_dyn_type as dynamic_dyn_type,
    gen_dyn_type_module as dynamic_dyn_type_module,
    gen_dyn_type_name as dynamic_dyn_type_name,
    gen_dyn_typeof as dynamic_dyn_typeof,
    gen_dyn_is_dataclass as dynamic_dyn_is_dataclass,
    gen_dyn_types_of as dynamic_dyn_types_of,
    gen_dyn_unary as dynamic_dyn_unary,
    gen_dyn_unbox as dynamic_dyn_unbox,
    gen_dyn_unboxable as dynamic_dyn_unboxable,
    gen_dyn_union_box as dynamic_dyn_union_box,
    gen_dyn_untyped_empty as dynamic_dyn_untyped_empty,
    gen_dyn_untyped_items as dynamic_dyn_untyped_items,
    gen_dyn_value_type as dynamic_dyn_value_type,
    gen_dyn_widen as dynamic_dyn_widen,
    gen_dyn_widened as dynamic_dyn_widened,
    gen_dyn_xbody as dynamic_dyn_xbody,
    gen_xdecline as dynamic_xdecline,
    gen_dyn_xhelper as dynamic_dyn_xhelper,
    gen_dyn_xmethod as dynamic_dyn_xmethod,
    gen_empty_ctor as dynamic_empty_ctor,
    gen_rtdata as dynamic_rtdata,
)
from src.pystachy_compiler.interfaces import (
    Iface,
    ITab,
    gen_iface_adapter as interfaces_iface_adapter,
    gen_iface_ann as interfaces_iface_ann,
    gen_iter_field_ann as interfaces_iter_field_ann,
    gen_iter_field_class as interfaces_iter_field_class,
    gen_iface_box as interfaces_iface_box,
    gen_iface_call as interfaces_iface_call,
    gen_iface_cmp as interfaces_iface_cmp,
    gen_iface_finish as interfaces_iface_finish,
    gen_iface_impl as interfaces_iface_impl,
    gen_iface_kwcall as interfaces_iface_kwcall,
    gen_iface_signature as interfaces_iface_signature,
    gen_iface_make as interfaces_iface_make,
    gen_iface_obj as interfaces_iface_obj,
    gen_iface_of as interfaces_iface_of,
    gen_iface_reflect as interfaces_iface_reflect,
    gen_iface_respec as interfaces_iface_respec,
    gen_iface_spec as interfaces_iface_spec,
    gen_iface_use as interfaces_iface_use,
    gen_iface_early as interfaces_iface_early,
    gen_iface_inert as interfaces_iface_inert,
    gen_iface_widens as interfaces_iface_widens,
    gen_iface_item as interfaces_iface_item,
    gen_iter_join as interfaces_iter_join,
    gen_protocol_params as interfaces_protocol_params,
    gen_protocol_problem as interfaces_protocol_problem,
    gen_iface_table as interfaces_iface_table,
    gen_iface_tables as interfaces_iface_tables,
    gen_is_iface as interfaces_is_iface,
    gen_protocol_base as interfaces_protocol_base,
    gen_protocol_class as interfaces_protocol_class,
    gen_to_iface as interfaces_to_iface,
    gen_iface_op as interfaces_iface_op,
    gen_iface_apply as interfaces_iface_apply,
    gen_iface_none as interfaces_iface_none,
    gen_iface_eq as interfaces_iface_eq,
    gen_iface_hash as interfaces_iface_hash,
    gen_iface_member as interfaces_iface_member,
    gen_iface_format as interfaces_iface_format,
    gen_iface_classes as interfaces_iface_classes,
    gen_iface_held as interfaces_iface_held,
    gen_iface_isinst as interfaces_iface_isinst,
    gen_iface_narrow as interfaces_iface_narrow,
    gen_iface_narrowed as interfaces_iface_narrowed,
)
from src.pystachy_compiler.unions import (
    gen_field_key as unions_field_key,
    gen_fnkey as unions_fnkey,
    gen_join_at as unions_join_at,
    gen_join_hint as unions_join_hint,
    gen_join_spent as unions_join_spent,
    gen_join_type as unions_join_type,
    gen_joinable as unions_joinable,
    gen_local_hint as unions_local_hint,
    gen_hint as unions_hint,
    gen_hint_has as unions_hint_has,
    gen_hint_scan as unions_hint_scan,
    gen_hint_mark as unions_hint_mark,
    gen_hint_first as unions_hint_first,
    gen_hint_log as unions_hint_log,
    gen_is_declined as unions_is_declined,
    gen_is_wanted as unions_is_wanted,
    gen_fact_read as unions_fact_read,
    gen_last_pass as unions_last_pass,
    gen_join_span as unions_join_span,
    gen_stable as unions_stable,
    gen_ueq_type as unions_ueq_type,
    gen_object_union as unions_object_union,
    gen_scalar_union as unions_scalar_union,
    gen_num_union as unions_num_union,
    gen_cx_union as unions_cx_union,
    gen_tuple_union as unions_tuple_union,
    gen_value_union as unions_value_union,
    gen_uop as unions_uop,
    gen_scalar_view as unions_scalar_view,
    gen_uequal as unions_uequal,
    gen_reference_union as unions_reference_union,
    gen_umethod as unions_umethod,
    gen_ureject as unions_ureject,
    gen_uonly as unions_uonly,
    gen_uiter_items as unions_uiter_items,
    gen_uiterable as unions_uiterable,
    gen_useq_used as unions_useq_used,
    gen_useq_next as unions_useq_next,
    gen_uvalue_method as unions_uvalue_method,
    gen_uboxes as unions_uboxes,
    gen_umember_problem as unions_umember_problem,
    gen_union_type as unions_union_type,
    gen_utag as unions_utag,
    gen_ubox as unions_ubox,
    gen_uget as unions_uget,
    gen_utest as unions_utest,
    gen_to_union as unions_to_union,
    gen_narrow_val as unions_narrow_val,
    gen_class_union as unions_class_union,
    gen_union_base as unions_union_base,
    gen_unarrowed as unions_unarrowed,
    gen_path_key as unions_path_key,
    gen_path_void as unions_path_void,
    gen_cell_void as unions_cell_void,
    gen_path_stamp as unions_path_stamp,
    gen_path_event as unions_path_event,
    gen_path_live as unions_path_live,
    gen_path_mark as unions_path_mark,
    gen_path_undo as unions_path_undo,
    gen_path_redo as unions_path_redo,
    gen_path_read as unions_path_read,
    gen_path_dominates as unions_path_dominates,
    gen_path_again as unions_path_again,
    gen_path_seen as unions_path_seen,
    gen_path_type as unions_path_type,
    gen_path_value as unions_path_value,
    gen_narrows_path as unions_narrows_path,
    gen_narrows_paths as unions_narrows_paths,
    gen_narrows_leaf as unions_narrows_leaf,
    gen_uisinst as unions_uisinst,
    gen_now_type as unions_now_type,
    gen_isinst_narrow as unions_isinst_narrow,
    gen_holds as unions_holds,
)
from src.pystachy_compiler.reflection import (
    RArm,
    RLeaf,
    RText,
    gen_refl_typeof as reflection_refl_typeof,
    gen_refl_concrete as reflection_refl_concrete,
    gen_refl_may_none as reflection_refl_may_none,
    gen_refl_split as reflection_refl_split,
    gen_refl_split_class as reflection_refl_split_class,
    gen_refl_type_name as reflection_refl_type_name,
    gen_refl_record as reflection_refl_record,
    gen_refl_builtin_class as reflection_refl_builtin_class,
    gen_refl_class_problem as reflection_refl_class_problem,
    gen_refl_class_value as reflection_refl_class_value,
    gen_refl_type_value as reflection_refl_type_value,
    gen_refl_standin_pick as reflection_refl_standin_pick,
    gen_refl_standin_of as reflection_refl_standin_of,
    gen_refl_dynamic_type as reflection_refl_dynamic_type,
    gen_refl_type_of as reflection_refl_type_of,
    gen_refl_class_of as reflection_refl_class_of,
    gen_refl_type_attr as reflection_refl_type_attr,
    gen_refl_type_operand as reflection_refl_type_operand,
    gen_refl_dyn_type_cmp as reflection_refl_dyn_type_cmp,
    gen_refl_callable_source as reflection_refl_callable_source,
    gen_refl_callable_kinds as reflection_refl_callable_kinds,
    gen_refl_callable_kind as reflection_refl_callable_kind,
    gen_refl_callable_dyntype as reflection_refl_callable_dyntype,
    gen_refl_callable_type as reflection_refl_callable_type,
    gen_refl_type_cmp as reflection_refl_type_cmp,
    gen_refl_derived_only as reflection_refl_derived_only,
    gen_refl_replace_changes as reflection_refl_replace_changes,
    gen_refl_hasattr_lit as reflection_refl_hasattr_lit,
    gen_refl_prop_in as reflection_refl_prop_in,
    gen_refl_name_list as reflection_refl_name_list,
    gen_refl_names_table as reflection_refl_names_table,
    gen_refl_runtime_name as reflection_refl_runtime_name,
    gen_refl_find as reflection_refl_find,
    gen_refl_hasattr as reflection_refl_hasattr,
    gen_refl_otext as reflection_refl_otext,
    gen_refl_lookup as reflection_refl_lookup,
    gen_refl_lookup_text as reflection_refl_lookup_text,
    gen_refl_arm_text as reflection_refl_arm_text,
    gen_refl_setattr_runtime as reflection_refl_setattr_runtime,
    gen_refl_union_str as reflection_refl_union_str,
    gen_refl_dc_class as reflection_refl_dc_class,
    gen_refl_dc_check as reflection_refl_dc_check,
    gen_refl_dc_names as reflection_refl_dc_names,
    gen_refl_unroll_fields as reflection_refl_unroll_fields,
    gen_refl_dc_type as reflection_refl_dc_type,
    gen_refl_dc_copy as reflection_refl_dc_copy,
    gen_refl_dataclasses as reflection_refl_dataclasses,
    gen_copy_prim as reflection_copy_prim,
    gen_copy_check as reflection_copy_check,
    gen_copy_clone as reflection_copy_clone,
    gen_copy_fields as reflection_copy_fields,
    gen_copy_hooks as reflection_copy_hooks,
    gen_copy_share as reflection_copy_share,
    gen_refl_order as reflection_refl_order,
    gen_copy_own as reflection_copy_own,
    gen_copy_private as reflection_copy_private,
    gen_enum_alias as reflection_enum_alias,
    gen_enum_class_test as reflection_enum_class_test,
    gen_enum_is as reflection_enum_is,
    gen_enum_is_static as reflection_enum_is_static,
    gen_enum_own as reflection_enum_own,
    gen_enum_own_call as reflection_enum_own_call,
    gen_enum_member as reflection_enum_member,
    gen_enum_missing as reflection_enum_missing,
    gen_enum_new as reflection_enum_new,
    gen_enum_view as reflection_enum_view,
    gen_enum_view_class as reflection_enum_view_class,
    gen_enum_viewed as reflection_enum_viewed,
    gen_enum_typed as reflection_enum_typed,
    gen_refl_dir_names as reflection_refl_dir_names,
    gen_refl_dir as reflection_refl_dir,
    gen_refl_dir_of as reflection_refl_dir_of,
    gen_refl_dict_copy as reflection_refl_dict_copy,
    gen_refl_dict_format as reflection_refl_dict_format,
    gen_refl_percent as reflection_refl_percent,
    gen_refl_format_map as reflection_refl_format_map,
    gen_refl_unroll_dict as reflection_refl_unroll_dict,
    gen_refl_size_check as reflection_refl_size_check,
    gen_refl_dict_operand as reflection_refl_dict_operand,
    gen_refl_supported as reflection_refl_supported,
    gen_refl_defines as reflection_refl_defines,
    gen_refl_names as reflection_refl_names,
    gen_refl_listed as reflection_refl_listed,
    gen_refl_init_order as reflection_refl_init_order,
    gen_refl_dict_order as reflection_refl_dict_order,
    gen_refl_stored as reflection_refl_stored,
    gen_refl_late as reflection_refl_late,
    gen_refl_fields_table as reflection_refl_fields_table,
    gen_refl_layout_record as reflection_refl_layout_record,
    gen_refl_dict_of as reflection_refl_dict_of,
    gen_refl_vars_text as reflection_refl_vars_text,
    gen_refl_textual as reflection_refl_textual,
    gen_refl_defer as reflection_refl_defer,
    gen_refl_finish as reflection_refl_finish,
    gen_refl_bound_once as reflection_refl_bound_once,
    gen_refl_const_names as reflection_refl_const_names,
    gen_refl_unroll_for as reflection_refl_unroll_for,
    gen_refl_name as reflection_refl_name,
    gen_refl_args as reflection_refl_args,
    gen_refl_has as reflection_refl_has,
    gen_refl_join as reflection_refl_join,
    gen_refl_phi as reflection_refl_phi,
    gen_refl_catch_attr as reflection_refl_catch_attr,
    gen_refl_getattr as reflection_refl_getattr,
    gen_refl_setattr as reflection_refl_setattr,
)
from src.pystachy_compiler.builtins import (
    gen_anyall as builtins_anyall,
    gen_as_list as builtins_as_list,
    gen_len_hint as builtins_len_hint,
    gen_obj_len_hint as builtins_obj_len_hint,
    gen_obj_into as builtins_obj_into,
    gen_typed_list as builtins_typed_list,
    gen_bmethod as builtins_bmethod,
    gen_none_special as builtins_none_special,
    gen_tmethod as builtins_tmethod,
    gen_vtuple_scan as builtins_vtuple_scan,
    gen_dict_pairs as builtins_dict_pairs,
    gen_isclose as builtins_isclose,
    gen_dist_any as builtins_dist_any,
    gen_dyn_stream as builtins_dyn_stream,
    gen_prod_seq as builtins_prod_seq,
    gen_prod_item as builtins_prod_item,
    gen_builtin as builtins_builtin,
    gen_call_key as builtins_call_key,
    gen_callable_type as builtins_callable_type,
    gen_consume as builtins_consume,
    gen_dotted as builtins_dotted,
    gen_is_mapcall as builtins_is_mapcall,
    gen_iterator_call as builtins_iterator_call,
    gen_key_check as builtins_key_check,
    gen_key_free as builtins_key_free,
    gen_key_minmax as builtins_key_minmax,
    gen_key_minmax2 as builtins_key_minmax2,
    gen_key_minmax_next as builtins_key_minmax_next,
    gen_key_none as builtins_key_none,
    gen_key_none_join as builtins_key_none_join,
    gen_iter_object as builtins_iter_object,
    gen_key_sort as builtins_key_sort,
    gen_keys_of as builtins_keys_of,
    gen_mapgen as builtins_mapgen,
    gen_modattr as builtins_modattr,
    gen_parse_expr as builtins_parse_expr,
    gen_print_ as builtins_print_,
    gen_next_ as builtins_next_,
    gen_iter_ as builtins_iter_,
    gen_iter_obj as builtins_iter_obj,
    gen_range_fields as builtins_range_fields,
    gen_ba_prim as builtins_ba_prim,
    gen_complex_new as builtins_complex_new,
    gen_range_prim as builtins_range_prim,
    gen_walk as builtins_walk,
    gen_pwrite as builtins_pwrite,
    gen_reduce as builtins_reduce,
    gen_reduce_item as builtins_reduce_item,
    gen_comp_end as builtins_comp_end,
    gen_neumaier as builtins_neumaier,
    gen_sum_union_item as builtins_sum_union_item,
    gen_sum_objects as builtins_sum_objects,
    gen_sum_object_item as builtins_sum_object_item,
    gen_sum_object_end as builtins_sum_object_end,
    gen_sum_union_end as builtins_sum_union_end,
    gen_reverse_arg as builtins_reverse_arg,
    gen_bytes_ as builtins_bytes_,
    gen_bytes_method as builtins_bytes_method,
    gen_int_bytes as builtins_int_bytes,
    gen_reverse_val as builtins_reverse_val,
    gen_stream_start as builtins_stream_start,
    gen_update as builtins_update,
    gen_minmax_default as builtins_minmax_default,
    gen_vnode as builtins_vnode,
)
from src.pystachy_compiler.calls import (
    gen_adapter as calls_adapter,
    gen_default_late as calls_default_late,
    gen_instance_callback as calls_instance_callback,
    gen_instance_bound as calls_instance_bound,
    gen_callback_dispatch as calls_callback_dispatch,
    gen_callback_body as calls_callback_body,
    gen_bound_callback_code as calls_bound_callback_code,
    gen_unbound_callback_code as calls_unbound_callback_code,
    gen_class_function_value as calls_class_function_value,
    gen_bind_callback as calls_bind_callback,
    gen_method_family as calls_method_family,
    gen_adapter_ret as calls_adapter_ret,
    gen_arity as calls_arity,
    gen_arity_error as calls_arity_error,
    gen_asdict as calls_asdict,
    gen_dc_replace as calls_dc_replace,
    gen_bound as calls_bound,
    gen_cached_wrapper as calls_cached_wrapper,
    gen_getattr_name as calls_getattr_name,
    gen_call as calls_call,
    gen_call_cache as calls_call_cache,
    gen_call_callable as calls_call_callable,
    gen_icall as calls_icall,
    gen_call_fn as calls_call_fn,
    gen_call_value as calls_call_value,
    gen_class_new as calls_class_new,
    gen_callable_pat as calls_callable_pat,
    gen_close_temp as calls_close_temp,
    gen_dispatches as calls_dispatches,
    gen_ffi_at as calls_ffi_at,
    gen_at_arg as calls_at_arg,
    gen_fname as calls_fname,
    gen_kw_dict as calls_kw_dict,
    gen_kw_list as calls_kw_list,
    gen_kw_method as calls_kw_method,
    gen_kw_record as calls_kw_record,
    gen_kw_repr as calls_kw_repr,
    gen_kw_tuple as calls_kw_tuple,
    gen_kw_type as calls_kw_type,
    gen_method as calls_method,
    gen_method_value as calls_method_value,
    gen_init_result as calls_init_result,
    gen_new_obj as calls_new_obj,
    gen_not_callable as calls_not_callable,
    gen_obj_call as calls_obj_call,
    gen_open_ as calls_open_,
    gen_open_call as calls_open_call,
    gen_pat_arg as calls_pat_arg,
    gen_pcoerce as calls_pcoerce,
    gen_scalar_call_types as calls_scalar_call_types,
    gen_print_star as calls_print_star,
    gen_replace as calls_replace,
    gen_nt_make as calls_nt_make,
    gen_nt_new as calls_nt_new,
    gen_star_call as calls_star_call,
    gen_star_who as calls_star_who,
    gen_zip_pack as calls_zip_pack,
    gen_zip_unzip as calls_zip_unzip,
    gen_runtime_str_format as calls_runtime_str_format,
    gen_static_callee as calls_static_callee,
    gen_tests as calls_tests,
    gen_to_callable as calls_to_callable,
    gen_unbound_call as calls_unbound_call,
    gen_virtual_call as calls_virtual_call,
    gen_shared_dispatch as calls_shared_dispatch,
    gen_dispatch_call as calls_dispatch_call,
)
from src.pystachy_compiler.class_values import (
    gen_class_value_named as class_values_class_value_named,
    gen_class_value_problem as class_values_class_value_problem,
    gen_class_value as class_values_class_value,
    gen_class_value_static as class_values_class_value_static,
    gen_class_value_annotated as class_values_class_value_annotated,
    gen_class_value_box as class_values_class_value_box,
    gen_class_value_isa as class_values_class_value_isa,
    gen_class_value_unbox as class_values_class_value_unbox,
    gen_class_value_typed as class_values_class_value_typed,
    gen_class_value_kinds as class_values_class_value_kinds,
    gen_class_value_templates as class_values_class_value_templates,
    gen_class_value_bases as class_values_class_value_bases,
    gen_class_value_builtin as class_values_class_value_builtin,
    gen_class_value_having as class_values_class_value_having,
    gen_class_value_lacks as class_values_class_value_lacks,
    gen_class_value_type as class_values_class_value_type,
    gen_class_value_builtin_record as class_values_class_value_builtin_record,
    gen_class_value_chain as class_values_class_value_chain,
    gen_class_value_holds as class_values_class_value_holds,
    gen_class_value_of as class_values_class_value_of,
    gen_class_value_objects as class_values_class_value_objects,
    gen_class_value_name as class_values_class_value_name,
    gen_class_value_asks as class_values_class_value_asks,
    gen_class_value_cmp as class_values_class_value_cmp,
    gen_class_value_is as class_values_class_value_is,
    gen_class_value_sub as class_values_class_value_sub,
    gen_class_value_isinst as class_values_class_value_isinst,
    gen_class_value_issub as class_values_class_value_issub,
    gen_dyn_class_issub as class_values_dyn_class_issub,
    gen_dyn_class_object as class_values_dyn_class_object,
    gen_class_value_held as class_values_class_value_held,
    gen_class_value_union_typeof as class_values_class_value_union_typeof,
    gen_class_value_dynamic as class_values_class_value_dynamic,
    gen_class_value_call as class_values_class_value_call,
    gen_class_value_attr as class_values_class_value_attr,
    gen_class_value_method as class_values_class_value_method,
)
from src.pystachy_compiler.containers import (
    gen_list_id_kind as containers_list_id_kind,
    gen_list_find as containers_list_find,
    gen_list_scan as containers_list_scan,
    gen_list_object_method as containers_list_object_method,
    gen_list_object_search as containers_list_object_search,
    gen_list_object_searchable as containers_list_object_searchable,
    gen_search_check as containers_search_check,
    gen_list_identity as containers_list_identity,
    gen_list_item as containers_list_item,
    gen_list_value as containers_list_value,
    gen_list_store as containers_list_store,
    gen_list_minmax as containers_list_minmax,
    gen_none_container as containers_none_container,
    gen_affix_any as containers_affix_any,
    gen_bool_find as containers_bool_find,
    gen_int_any_lookup as containers_int_any_lookup,
    gen_int_key_entry as containers_int_key_entry,
    gen_dict_any_method as containers_dict_any_method,
    gen_dkey as containers_dkey,
    gen_elem_problem as containers_elem_problem,
    gen_emptyfs_pair as containers_emptyfs_pair,
    gen_fromkeys as containers_fromkeys,
    gen_hash_classes as containers_hash_classes,
    gen_hash_desc as containers_hash_desc,
    gen_hash_kind as containers_hash_kind,
    gen_hash_items as containers_hash_items,
    gen_hash_union as containers_hash_union,
    gen_hash_value as containers_hash_value,
    gen_hashable as containers_hashable,
    gen_iter_elem as containers_iter_elem,
    gen_vtuple_holds as containers_vtuple_holds,
    gen_key_class as containers_key_class,
    gen_key_fx as containers_key_fx,
    gen_key_items as containers_key_items,
    gen_key_kind as containers_key_kind,
    gen_key_problem as containers_key_problem,
    gen_key_union as containers_key_union,
    gen_key_repr as containers_key_repr,
    gen_keyed as containers_keyed,
    gen_keys_list as containers_keys_list,
    gen_none_arg as containers_none_arg,
    gen_none_dkey as containers_none_dkey,
    gen_nonekey as containers_nonekey,
    gen_obj_hash as containers_obj_hash,
    gen_obj_str as containers_obj_str,
    gen_optdefault as containers_optdefault,
    gen_repr as containers_repr,
    gen_sargs as containers_sargs,
    gen_sdiscard as containers_sdiscard,
    gen_set_display as containers_set_display,
    gen_set_kind as containers_set_kind,
    gen_set_new as containers_set_new,
    gen_set_pair as containers_set_pair,
    gen_set_rekind as containers_set_rekind,
    gen_set_some as containers_set_some,
    gen_setop as containers_setop,
    gen_sgen as containers_sgen,
    gen_sitems as containers_sitems,
    gen_siter as containers_siter,
    gen_smethod as containers_smethod,
    gen_stake as containers_stake,
    gen_star_display as containers_star_display,
    gen_star_items as containers_star_items,
    gen_store_elem as containers_store_elem,
    gen_store_key as containers_store_key,
    gen_supdate as containers_supdate,
    gen_to_str as containers_to_str,
    gen_union_hash as containers_union_hash,
)
from src.pystachy_compiler.conversions import (
    gen_num_cast as conversions_num_cast,
    gen_num_cmp as conversions_num_cmp,
    gen_int_ucmp as conversions_int_ucmp,
    gen_ptr_cmp as conversions_ptr_cmp,
    gen_as_float as conversions_as_float,
    gen_as_int as conversions_as_int,
    gen_index_of as conversions_index_of,
    gen_method_index as conversions_method_index,
    gen_coerce as conversions_coerce,
    gen_desc as conversions_desc,
    gen_fset_unboxes as conversions_fset_unboxes,
    gen_floats as conversions_floats,
    gen_ufloats as conversions_ufloats,
    gen_from_slot as conversions_from_slot,
    gen_slot_word as conversions_slot_word,
    gen_from_word as conversions_from_word,
    gen_is_dc as conversions_is_dc,
    gen_isnum as conversions_isnum,
    gen_isref as conversions_isref,
    gen_rarg as conversions_rarg,
    gen_rres as conversions_rres,
    gen_to_slot as conversions_to_slot,
)
from src.pystachy_compiler.declarations import (
    gen_add_field as declarations_add_field,
    gen_galias_class as declarations_galias_class,
    gen_alias_ann as declarations_alias_ann,
    gen_alias_args as declarations_alias_args,
    gen_alias_arity as declarations_alias_arity,
    gen_alias_kept as declarations_alias_kept,
    gen_newtype_name as declarations_newtype_name,
    gen_ann_reads as declarations_ann_reads,
    gen_def_ann_reads as declarations_def_ann_reads,
    gen_alias_params as declarations_alias_params,
    gen_alias_problem as declarations_alias_problem,
    gen_alias_tvars as declarations_alias_tvars,
    gen_alias_value as declarations_alias_value,
    gen_sentinel_param as declarations_sentinel_param,
    gen_alias_variadic as declarations_alias_variadic,
    gen_alias_whole as declarations_alias_whole,
    gen_rec_type as declarations_rec_type,
    gen_rec_fold as declarations_rec_fold,
    gen_recursive_aliases as declarations_recursive_aliases,
    gen_rec_edge as declarations_rec_edge,
    gen_rec_generic as declarations_rec_generic,
    gen_rec_instance as declarations_rec_instance,
    gen_rec_members as declarations_rec_members,
    gen_rec_named as declarations_rec_named,
    gen_rec_names as declarations_rec_names,
    gen_ann as declarations_ann,
    gen_bound_annotation as declarations_bound_annotation,
    gen_lexical_ann as declarations_lexical_ann,
    gen_ann_base as declarations_ann_base,
    gen_ann_items as declarations_ann_items,
    gen_literal_ann as declarations_literal_ann,
    gen_ann_none as declarations_ann_none,
    gen_ann_problem as declarations_ann_problem,
    gen_any_in as declarations_any_in,
    gen_any_variables as declarations_any_variables,
    gen_boxto as declarations_boxto,
    gen_boxwider as declarations_boxwider,
    gen_class_family as declarations_class_family,
    gen_class_params as declarations_class_params,
    gen_class_tvars as declarations_class_tvars,
    gen_ctype as declarations_ctype,
    gen_dc_methods as declarations_dc_methods,
    gen_declare_fields as declarations_declare_fields,
    gen_class_fields as declarations_class_fields,
    gen_declare_fn as declarations_declare_fn,
    gen_exc_attr as declarations_exc_attr,
    gen_bad_class as declarations_bad_class,
    gen_fgep as declarations_fgep,
    gen_fn_attr_read as declarations_fn_attr_read,
    gen_callback_source as declarations_callback_source,
    gen_class_override as declarations_class_override,
    gen_glue_field as declarations_glue_field,
    gen_field as declarations_field,
    gen_field_early as declarations_field_early,
    gen_field_fill as declarations_field_fill,
    gen_field_modfill as declarations_field_modfill,
    gen_field_guess as declarations_field_guess,
    gen_field_root as declarations_field_root,
    gen_field_type as declarations_field_type,
    gen_none_field as declarations_none_field,
    gen_none_field_store as declarations_none_field_store,
    gen_deferred_field_store as declarations_deferred_field_store,
    gen_deferred_field as declarations_deferred_field,
    gen_late_absent as declarations_late_absent,
    gen_late_fields as declarations_late_fields,
    gen_late_state as declarations_late_state,
    gen_late_store as declarations_late_store,
    gen_hole_field as declarations_hole_field,
    gen_hole_early as declarations_hole_early,
    gen_field_lookahead as declarations_field_lookahead,
    gen_field_fills as declarations_field_fills,
    gen_set_fkk as declarations_set_fkk,
    gen_field_default_typed as declarations_field_default_typed,
    gen_field_empty as declarations_field_empty,
    gen_refine_field_hole as declarations_refine_field_hole,
    gen_field_hole_fill as declarations_field_hole_fill,
    gen_field_hole_store as declarations_field_hole_store,
    gen_refine_field as declarations_refine_field,
    gen_holds_union as declarations_holds_union,
    gen_set_elsewhere as declarations_set_elsewhere,
    gen_frozen as declarations_frozen,
    gen_frozen_store as declarations_frozen_store,
    gen_dc_field as declarations_dc_field,
    gen_dc_fields as declarations_dc_fields,
    gen_dc_factory as declarations_dc_factory,
    gen_is_prop as declarations_is_prop,
    gen_prop_store as declarations_prop_store,
    gen_generic_base as declarations_generic_base,
    gen_getfield as declarations_getfield,
    gen_guess as declarations_guess,
    gen_guess_iter as declarations_guess_iter,
    gen_class_reads as declarations_class_reads,
    gen_guess_args as declarations_guess_args,
    gen_has_path as declarations_has_path,
    gen_imported_ref as declarations_imported_ref,
    gen_init_after as declarations_init_after,
    gen_iter_ann as declarations_iter_ann,
    gen_tv_plan as declarations_tv_plan,
    gen_tv_bound as declarations_tv_bound,
    gen_tv_self as declarations_tv_self,
    gen_tv_through as declarations_tv_through,
    gen_iter_item as declarations_iter_item,
    gen_join as declarations_join,
    gen_class_join as declarations_class_join,
    gen_none_items as declarations_none_items,
    gen_nt_base as declarations_nt_base,
    gen_nt_class as declarations_nt_class,
    gen_nt_defaults as declarations_nt_defaults,
    gen_nt_dflt_display as declarations_nt_dflt_display,
    gen_nt_dflt_type as declarations_nt_dflt_type,
    gen_nt_fields as declarations_nt_fields,
    gen_opt as declarations_opt,
    gen_optional as declarations_optional,
    gen_path_union as declarations_path_union,
    gen_pathlike as declarations_pathlike,
    gen_scan_fields as declarations_scan_fields,
    gen_scan_target as declarations_scan_target,
    gen_target_types as declarations_target_types,
    gen_guess_varargs as declarations_guess_varargs,
    gen_self_type as declarations_self_type,
    gen_setfield as declarations_setfield,
    gen_setfield_store as declarations_setfield_store,
    gen_shadowed as declarations_shadowed,
    gen_stub as declarations_stub,
    gen_subst as declarations_subst,
    gen_subst_ann as declarations_subst_ann,
    gen_synth as declarations_synth,
    gen_tvar as declarations_tvar,
    gen_typeof as declarations_typeof,
    gen_typevar_def as declarations_typevar_def,
    gen_typevar_in as declarations_typevar_in,
    gen_typing_attr as declarations_typing_attr,
    gen_typing_forms as declarations_typing_forms,
    gen_typing_name as declarations_typing_name,
    gen_typing_ref as declarations_typing_ref,
    gen_seq_ann as declarations_seq_ann,
    gen_seq_default as declarations_seq_default,
    gen_unalias as declarations_unalias,
    gen_unalias_all as declarations_unalias_all,
    gen_union_members as declarations_union_members,
    gen_unpack_ann as declarations_unpack_ann,
    gen_vtype as declarations_vtype,
    gen_widens as declarations_widens,
    gen_widens_items as declarations_widens_items,
    gen_wider as declarations_wider,
)
from src.pystachy_compiler.emission import (
    gen_add as emission_add,
    gen_alloc_fixed as emission_alloc_fixed,
    gen_alloca as emission_alloca,
    gen_boxes as emission_boxes,
    gen_vtuple_fits as emission_vtuple_fits,
    gen_br as emission_br,
    gen_cbr as emission_cbr,
    gen_switch as emission_switch,
    gen_checked as emission_checked,
    gen_convert_at as emission_convert_at,
    gen_convert_in as emission_convert_in,
    gen_converts as emission_converts,
    gen_deref as emission_deref,
    gen_err as emission_err,
    gen_err_ends as emission_err_ends,
    gen_guard as emission_guard,
    gen_hole as emission_hole,
    gen_decide_hole as emission_decide_hole,
    gen_settle_program as emission_settle_program,
    gen_reopen as emission_reopen,
    gen_decide_global as emission_decide_global,
    gen_decide_value as emission_decide_value,
    gen_incoming as emission_incoming,
    gen_iop as emission_iop,
    gen_jump as emission_jump,
    gen_label as emission_label,
    gen_mem_load as emission_mem_load,
    gen_mem_store as emission_mem_store,
    gen_notnone as emission_notnone,
    gen_phi as emission_phi,
    gen_place as emission_place,
    gen_primitive as emission_primitive,
    gen_put as emission_put,
    gen_reboxes as emission_reboxes,
    gen_restore as emission_restore,
    gen_ret_ as emission_ret_,
    gen_returned_none as emission_returned_none,
    gen_rt as emission_rt,
    gen_instantiate as emission_instantiate,
    gen_settle as emission_settle,
    gen_list_get as emission_list_get,
    gen_list_len as emission_list_len,
    gen_list_write as emission_list_write,
    gen_runtime as emission_runtime,
    gen_save as emission_save,
    gen_sconst as emission_sconst,
    gen_bconst as emission_bconst,
    gen_cast as emission_cast,
    gen_number_casts as emission_number_casts,
    gen_select as emission_select,
    gen_slot as emission_slot,
    gen_tmp as emission_tmp,
    gen_unreachable as emission_unreachable,
    gen_unwrap as emission_unwrap,
)
from src.pystachy_compiler.exceptions import (
    gen_as_type as exceptions_as_type,
    gen_assert_fails as exceptions_assert_fails,
    gen_bind_as as exceptions_bind_as,
    gen_catch_item as exceptions_catch_item,
    gen_catch_named as exceptions_catch_named,
    gen_catch_set as exceptions_catch_set,
    gen_catch_test as exceptions_catch_test,
    gen_catch_values as exceptions_catch_values,
    gen_catches as exceptions_catches,
    gen_cause as exceptions_cause,
    gen_cause_value as exceptions_cause_value,
    gen_class_defaults as exceptions_class_defaults,
    gen_clause_or as exceptions_clause_or,
    gen_exc_args as exceptions_exc_args,
    gen_exc_brepr as exceptions_exc_brepr,
    gen_exc_class as exceptions_exc_class,
    gen_exc_classes as exceptions_exc_classes,
    gen_exc_any as exceptions_exc_any,
    gen_exc_each as exceptions_exc_each,
    gen_exc_none_class as exceptions_exc_none_class,
    gen_exc_call as exceptions_exc_call,
    gen_exc_class_value as exceptions_exc_class_value,
    gen_exc_ctor_arity as exceptions_exc_ctor_arity,
    gen_exc_ctor_classes as exceptions_exc_ctor_classes,
    gen_exc_ctor_takes as exceptions_exc_ctor_takes,
    gen_exc_ctors as exceptions_exc_ctors,
    gen_exc_dynamic as exceptions_exc_dynamic,
    gen_exc_flat as exceptions_exc_flat,
    gen_exc_held as exceptions_exc_held,
    gen_exc_holds as exceptions_exc_holds,
    gen_exc_helpers as exceptions_exc_helpers,
    gen_exc_disp as exceptions_exc_disp,
    gen_exc_set_module as exceptions_exc_set_module,
    gen_exc_make as exceptions_exc_make,
    gen_exc_sub as exceptions_exc_sub,
    gen_exc_tables as exceptions_exc_tables,
    gen_exc_strict as exceptions_exc_strict,
    gen_exc_test as exceptions_exc_test,
    gen_exc_tree as exceptions_exc_tree,
    gen_exc_type_of as exceptions_exc_type_of,
    gen_exc_isinst as exceptions_exc_isinst,
    gen_exc_overlap as exceptions_exc_overlap,
    gen_exc_join_call as exceptions_exc_join_call,
    gen_exc_join_key as exceptions_exc_join_key,
    gen_exc_unjoined as exceptions_exc_unjoined,
    gen_exc_pending as exceptions_exc_pending,
    gen_exc_join_early as exceptions_exc_join_early,
    gen_join_param as exceptions_join_param,
    gen_exc_init_keeps as exceptions_exc_init_keeps,
    gen_exc_keep as exceptions_exc_keep,
    gen_exc_argv as exceptions_exc_argv,
    gen_exc_args_read as exceptions_exc_args_read,
    gen_exc_args_of as exceptions_exc_args_of,
    gen_exc_stop_value as exceptions_exc_stop_value,
    gen_key_error as exceptions_key_error,
    gen_bytes_lookup as exceptions_bytes_lookup,
    gen_exc_kw as exceptions_exc_kw,
    gen_exc_match as exceptions_exc_match,
    gen_exc_object as exceptions_exc_object,
    gen_exc_of as exceptions_exc_of,
    gen_exc_vals as exceptions_exc_vals,
    gen_exc_str_args as exceptions_exc_str_args,
    gen_exc_value as exceptions_exc_value,
    gen_exc_value_of as exceptions_exc_value_of,
    gen_exit_ as exceptions_exit_,
    gen_exit_ints as exceptions_exit_ints,
    gen_exit_member as exceptions_exit_member,
    gen_exit_value as exceptions_exit_value,
    gen_global_reader as exceptions_global_reader,
    gen_landing as exceptions_landing,
    gen_no_code as exceptions_no_code,
    gen_os_error as exceptions_os_error,
    gen_unicode_error as exceptions_unicode_error,
    gen_raise_ as exceptions_raise_,
    gen_raise_stmt as exceptions_raise_stmt,
    gen_super_call as exceptions_super_call,
    gen_super_own_init as exceptions_super_own_init,
    gen_throw as exceptions_throw,
    gen_try_ as exceptions_try_,
    gen_unbind as exceptions_unbind,
    gen_unkept as exceptions_unkept,
    gen_unbinds as exceptions_unbinds,
    gen_unnarrowed as exceptions_unnarrowed,
    gen_unshadow as exceptions_unshadow,
)
from src.pystachy_compiler.expressions import (
    gen_list_hint_type as expressions_list_hint_type,
    gen_argtype as expressions_argtype,
    gen_arith as expressions_arith,
    gen_low32 as expressions_low32,
    gen_low32_const as expressions_low32_const,
    gen_low32_tree as expressions_low32_tree,
    gen_masked as expressions_masked,
    gen_wexpr as expressions_wexpr,
    gen_wflag as expressions_wflag,
    gen_boolop as expressions_boolop,
    gen_cat as expressions_cat,
    gen_class_attr as expressions_class_attr,
    gen_class_shadow as expressions_class_shadow,
    gen_class_slot as expressions_class_slot,
    gen_template_class_call as expressions_template_class_call,
    gen_cls_dispatch as expressions_cls_dispatch,
    gen_class_call as expressions_class_call,
    gen_class_ready as expressions_class_ready,
    gen_class_store as expressions_class_store,
    gen_cls_bound as expressions_cls_bound,
    gen_cmp2 as expressions_cmp2,
    gen_cmp3 as expressions_cmp3,
    gen_titem_eq as expressions_titem_eq,
    gen_titem_union as expressions_titem_union,
    gen_titem_nt as expressions_titem_nt,
    gen_big_union as expressions_big_union,
    gen_titem_big as expressions_titem_big,
    gen_union_same as expressions_union_same,
    gen_cmp_method as expressions_cmp_method,
    gen_concrete_cmp as expressions_concrete_cmp,
    gen_comparable as expressions_comparable,
    gen_numeric_comparable as expressions_numeric_comparable,
    gen_compare as expressions_compare,
    gen_complex_value as expressions_complex_value,
    gen_complex_parts as expressions_complex_parts,
    gen_complex_arith as expressions_complex_arith,
    gen_complex_cmp as expressions_complex_cmp,
    gen_complex_ueq as expressions_complex_ueq,
    gen_exc_kinds as expressions_exc_kinds,
    gen_cmp_kinds as expressions_cmp_kinds,
    gen_cmp_pick as expressions_cmp_pick,
    gen_object_eq as expressions_object_eq,
    gen_may_decline as expressions_may_decline,
    gen_decl_flag as expressions_decl_flag,
    gen_cmp_cands as expressions_cmp_cands,
    gen_ordering as expressions_ordering,
    gen_declining_call as expressions_declining_call,
    gen_cmp_stage as expressions_cmp_stage,
    gen_cmp_declining as expressions_cmp_declining,
    gen_enum_intlike as expressions_enum_intlike,
    gen_enum_scalar as expressions_enum_scalar,
    gen_enum_builtin as expressions_enum_builtin,
    gen_enum_compare as expressions_enum_compare,
    gen_inherit_cmp as expressions_inherit_cmp,
    gen_cmp_alts as expressions_cmp_alts,
    gen_class_members as expressions_class_members,
    gen_cmp_object as expressions_cmp_object,
    gen_cmp_try as expressions_cmp_try,
    gen_cmp_key as expressions_cmp_key,
    gen_cmp_arm as expressions_cmp_arm,
    gen_cmp_rest as expressions_cmp_rest,
    gen_cmp_null as expressions_cmp_null,
    gen_cmp_tags as expressions_cmp_tags,
    gen_cmp_widen as expressions_cmp_widen,
    gen_inherit_contains as expressions_inherit_contains,
    gen_member_item as expressions_member_item,
    gen_iter_in as expressions_iter_in,
    gen_concat as expressions_concat,
    gen_cond as expressions_cond,
    gen_conversion as expressions_conversion,
    gen_cvar as expressions_cvar,
    gen_cvar_stores as expressions_cvar_stores,
    gen_cvar_home as expressions_cvar_home,
    gen_class_stores as expressions_class_stores,
    gen_dunder as expressions_dunder,
    gen_eqcall as expressions_eqcall,
    gen_exc_eq as expressions_exc_eq,
    gen_exc_id as expressions_exc_id,
    gen_expr as expressions_expr,
    gen_scalar_read_value as expressions_scalar_read_value,
    gen_scalar_read_index as expressions_scalar_read_index,
    gen_plain_field as expressions_plain_field,
    gen_class_field as expressions_class_field,
    gen_scalar_receiver as expressions_scalar_receiver,
    gen_sized_receiver as expressions_sized_receiver,
    gen_seq_index as expressions_seq_index,
    gen_fmt_error as expressions_fmt_error,
    gen_fmt_raise as expressions_fmt_raise,
    gen_format_arg as expressions_format_arg,
    gen_format_args as expressions_format_args,
    gen_format_of as expressions_format_of,
    gen_const_str as expressions_const_str,
    gen_format_dup as expressions_format_dup,
    gen_format_merge as expressions_format_merge,
    gen_format_kw as expressions_format_kw,
    gen_foreign_eq as expressions_foreign_eq,
    gen_forget as expressions_forget,
    gen_forget_walrus as expressions_forget_walrus,
    gen_format_ as expressions_format_,
    gen_has as expressions_has,
    nested_hint as expressions_nested_hint,
    gen_ifexp as expressions_ifexp,
    gen_numeric_phi as expressions_numeric_phi,
    gen_index as expressions_index,
    gen_indexed_ord as expressions_indexed_ord,
    gen_isinst as expressions_isinst,
    gen_cabc_ref as expressions_cabc_ref,
    gen_cabc_isinst as expressions_cabc_isinst,
    gen_cabc_exact as expressions_cabc_exact,
    gen_cabc_methods as expressions_cabc_methods,
    gen_cabc_issub as expressions_cabc_issub,
    gen_class_matches as expressions_class_matches,
    gen_obj_isinst as expressions_obj_isinst,
    gen_isinst_reads as expressions_isinst_reads,
    gen_isnone as expressions_isnone,
    gen_dict_class as expressions_dict_class,
    gen_dict_object as expressions_dict_object,
    gen_isnull as expressions_isnull,
    gen_iter_ret as expressions_iter_ret,
    gen_keep_stack as expressions_keep_stack,
    gen_key_read as expressions_key_read,
    gen_knownobj as expressions_knownobj,
    gen_list_read as expressions_list_read,
    gen_bytes_read as expressions_bytes_read,
    gen_listcomp as expressions_listcomp,
    gen_lookup_key as expressions_lookup_key,
    gen_narrow_by as expressions_narrow_by,
    gen_narrowable as expressions_narrowable,
    gen_narrows as expressions_narrows,
    gen_callable_narrow as expressions_callable_narrow,
    gen_no_class_attr as expressions_no_class_attr,
    gen_nonefmt as expressions_nonefmt,
    gen_ntop as expressions_ntop,
    gen_ntup as expressions_ntup,
    gen_nt_eq as expressions_nt_eq,
    gen_nt_wide as expressions_nt_wide,
    gen_numkey as expressions_numkey,
    gen_obj_iter as expressions_obj_iter,
    gen_obj_iterator as expressions_obj_iterator,
    gen_is_iterator as expressions_is_iterator,
    gen_next_type as expressions_next_type,
    gen_optbound as expressions_optbound,
    gen_optcmp as expressions_optcmp,
    gen_optint as expressions_optint,
    gen_percent as expressions_percent,
    gen_percent_map as expressions_percent_map,
    gen_percent_opt as expressions_percent_opt,
    gen_pformat as expressions_pformat,
    gen_str_field as expressions_str_field,
    gen_str_fields as expressions_str_fields,
    gen_str_format as expressions_str_format,
    gen_probe_type as expressions_probe_type,
    gen_protocol as expressions_protocol,
    gen_slice_written as expressions_slice_written,
    gen_puretype as expressions_puretype,
    gen_richcmp as expressions_richcmp,
    gen_slice_bound as expressions_slice_bound,
    gen_slice_dyn as expressions_slice_dyn,
    gen_slice_late as expressions_slice_late,
    gen_slice_step as expressions_slice_step,
    gen_slice_tuple as expressions_slice_tuple,
    gen_stack_key as expressions_stack_key,
    gen_stack_ok as expressions_stack_ok,
    gen_stack_target as expressions_stack_target,
    gen_stack_tuple as expressions_stack_tuple,
    gen_stack_uses as expressions_stack_uses,
    gen_static as expressions_static,
    gen_static_len as expressions_static_len,
    gen_static_reads as expressions_static_reads,
    gen_static_type as expressions_static_type,
    gen_subscript as expressions_subscript,
    gen_unone as expressions_unone,
    gen_usub_items as expressions_usub_items,
    gen_usubscript as expressions_usubscript,
    gen_tget as expressions_tget,
    gen_tstore as expressions_tstore,
    gen_tput as expressions_tput,
    gen_tslot as expressions_tslot,
    gen_truth as expressions_truth,
    gen_tuple_ as expressions_tuple_,
    gen_list_const as expressions_list_const,
    gen_vtuple_make as expressions_vtuple_make,
    gen_vtuple_item as expressions_vtuple_item,
    gen_tuple_const as expressions_tuple_const,
    gen_dict_merge as expressions_dict_merge,
    gen_unroll as expressions_unroll,
    gen_pick as expressions_pick,
    gen_iter_static as expressions_iter_static,
    gen_tuple_order as expressions_tuple_order,
    gen_list_pair_eq as expressions_list_pair_eq,
    gen_container_pair_type as expressions_container_pair_type,
    gen_pair_item_eq as expressions_pair_item_eq,
    gen_container_pair_eq as expressions_container_pair_eq,
    gen_tuple_pair_eq as expressions_tuple_pair_eq,
    gen_dict_pair_eq as expressions_dict_pair_eq,
    gen_dict_view as expressions_dict_view,
    gen_dict_view_has as expressions_dict_view_has,
    gen_dict_view_cmp as expressions_dict_view_cmp,
    gen_unary as expressions_unary,
)
from src.pystachy_compiler.flow import (
    Flow,
    gen_default_home as flow_default_home,
    gen_exc_shadows as flow_exc_shadows,
    gen_fl_defaults as flow_fl_defaults,
    gen_fl_expr as flow_fl_expr,
    gen_fl_fields as flow_fl_fields,
    gen_fl_nested as flow_fl_nested,
    gen_fl_super as flow_fl_super,
    gen_fl_stmt as flow_fl_stmt,
    gen_fl_stmts as flow_fl_stmts,
    gen_fl_target as flow_fl_target,
    gen_flow_body as flow_flow_body,
    gen_flow_function as flow_flow_function,
    gen_flow_program as flow_flow_program,
    gen_scc as flow_scc,
    gen_user_call as flow_user_call,
)
from src.pystachy_compiler.coroutines import (
    gen_agen_call as coroutines_agen_call,
    gen_agen_callee as coroutines_agen_callee,
    gen_agen_declare as coroutines_agen_declare,
    gen_agen_for as coroutines_agen_for,
    gen_agen_genexp as coroutines_agen_genexp,
    gen_agen_type as coroutines_agen_type,
    gen_async_for as coroutines_async_for,
    gen_async_with as coroutines_async_with,
    gen_await_dead as coroutines_await_dead,
    gen_await_handle as coroutines_await_handle,
    gen_await_object as coroutines_await_object,
    gen_await_value as coroutines_await_value,
    gen_coro_declare as coroutines_coro_declare,
    gen_coro_method as coroutines_coro_method,
    gen_coro_prim as coroutines_coro_prim,
    gen_coro_returned as coroutines_coro_returned,
    gen_coro_settle as coroutines_coro_settle,
    gen_coro_stop as coroutines_coro_stop,
    gen_coro_type as coroutines_coro_type,
    gen_stop_keep as coroutines_stop_keep,
    gen_stop_pattern as coroutines_stop_pattern,
    gen_stop_read as coroutines_stop_read,
)
from src.pystachy_compiler.generators import (
    gen_exc_back as generators_exc_back,
    gen_exc_mark as generators_exc_mark,
    gen_pep479 as generators_pep479,
    gen_builtin_catch as generators_builtin_catch,
    gen_gen_ann_ret as generators_gen_ann_ret,
    gen_gen_begin as generators_gen_begin,
    gen_gen_cleanup as generators_gen_cleanup,
    gen_gen_contains as generators_gen_contains,
    gen_gen_unpack as generators_gen_unpack,
    gen_gen_declare as generators_gen_declare,
    gen_gen_drop as generators_gen_drop,
    gen_gen_end as generators_gen_end,
    gen_gen_enter as generators_gen_enter,
    gen_gen_list as generators_gen_list,
    gen_hidden_loop as generators_hidden_loop,
    gen_gen_name as generators_gen_name,
    gen_gen_name_ref as generators_gen_name_ref,
    gen_gen_standin as generators_gen_standin,
    gen_gen_standin_index as generators_gen_standin_index,
    gen_gen_standins as generators_gen_standins,
    gen_gen_next as generators_gen_next,
    gen_gen_resume_enter as generators_gen_resume_enter,
    gen_gen_none_end as generators_gen_none_end,
    gen_none_null as generators_none_null,
    gen_gen_promise as generators_gen_promise,
    gen_gen_ret as generators_gen_ret,
    gen_gen_method as generators_gen_method,
    gen_genexp_value as generators_genexp_value,
    gen_gen_next_value as generators_gen_next_value,
    gen_gen_unhandle as generators_gen_unhandle,
    gen_gen_return as generators_gen_return,
    gen_gen_stream as generators_gen_stream,
    gen_gen_suspend as generators_gen_suspend,
    gen_owned_gen as generators_owned_gen,
    gen_owned_node as generators_owned_node,
    gen_owned_loop as generators_owned_loop,
    gen_yield_from as generators_yield_from,
    gen_yield_stmt as generators_yield_stmt,
    gen_gen_type as generators_gen_type,
    gen_yield_value as generators_yield_value,
    gen_yield_from_proto as generators_yield_from_proto,
    gen_gen_keep as generators_gen_keep,
    gen_gen_slots as generators_gen_slots,
    gen_gen_words as generators_gen_words,
    gen_gen_value as generators_gen_value,
    gen_gen_value_type as generators_gen_value_type,
    gen_gen_returned as generators_gen_returned,
    gen_gen_forget as generators_gen_forget,
    gen_gen_finished as generators_gen_finished,
    gen_gen_stop as generators_gen_stop,
    gen_gen_raised as generators_gen_raised,
    gen_gen_close as generators_gen_close,
    gen_exc_operand as generators_exc_operand,
    gen_gen_throw_into as generators_gen_throw_into,
    gen_gen_throw as generators_gen_throw,
    gen_gen_send as generators_gen_send,
    gen_yield_from_iter as generators_yield_from_iter,
)
from src.pystachy_compiler.functions import (
    gen_enter as functions_enter,
    gen_extern_args as functions_extern_args,
    gen_externtype as functions_externtype,
    gen_function as functions_function,
    gen_function_body as functions_function_body,
    gen_receiver_fields as functions_receiver_fields,
    gen_numeric_proof as functions_numeric_proof,
    gen_materialize as functions_materialize,
    gen_untold as functions_untold,
)
from src.pystachy_compiler.frames import DMemo, Exit, FmtArgs, Frame, IterArg, Reduce, SeqStart, SetArg, StopCatch, Tried
from src.pystachy_compiler.ir import Blk, Data, IFn, Ins, Loop, Val, Values
from src.pystachy_compiler.symbols import ClassInfo, Closure, FnInfo
from src.pystachy_compiler.ircheck import (
    EffectSummaries,
    gen_bad_ir as ircheck_bad_ir,
    gen_effects as ircheck_effects,
    gen_nums as ircheck_nums,
    gen_opfx as ircheck_opfx,
    gen_verify as ircheck_verify,
    gen_verify_gen as ircheck_verify_gen,
)
from src.pystachy_compiler.lowering import (
    gen_eh_ir as lowering_eh_ir,
    gen_key_kinds as lowering_key_kinds,
    gen_tuple_rets as lowering_tuple_rets,
    gen_keep_bindings as lowering_keep_bindings,
)
from src.pystachy_compiler.lower_module import (
    ExternDecl,
    gen_cextern as lower_module_cextern,
    gen_extern_decl as lower_module_extern_decl,
    gen_validate_module as lower_module_validate_module,
)
from src.pystachy_compiler.module import Mod
from src.pystachy_compiler.optimizations import (
    gen_addr as optimizations_addr,
    gen_canon as optimizations_canon,
    gen_dictfuse as optimizations_dictfuse,
    gen_disjoint as optimizations_disjoint,
    gen_listget as optimizations_listget,
    gen_listguard as optimizations_listguard,
    gen_nullcheck as optimizations_nullcheck,
    gen_nullslot as optimizations_nullslot,
    gen_charslots as optimizations_charslots,
    gen_optimize as optimizations_optimize,
    gen_preds as optimizations_preds,
    gen_reaching as optimizations_reaching,
    gen_recursionscope as optimizations_recursionscope,
    gen_same as optimizations_same,
    gen_tag_read as optimizations_tag_read,
    gen_ufresh as optimizations_ufresh,
    gen_uleaves as optimizations_uleaves,
    gen_unionslots as optimizations_unionslots,
    gen_upaid as optimizations_upaid,
    gen_uparts as optimizations_uparts,
    gen_usplits as optimizations_usplits,
)
from src.pystachy_compiler.program import (
    gen_bound_problem as program_bound_problem,
    gen_tv_items as program_tv_items,
    gen_tv_names as program_tv_names,
    gen_tv_problem as program_tv_problem,
    gen_body_effect as program_body_effect,
    gen_body_names as program_body_names,
    gen_nested_class as program_nested_class,
    gen_multirun_of as program_multirun_of,
    gen_multirun_keep as program_multirun_keep,
    gen_multirun_frame as program_multirun_frame,
    gen_multirun_escapes as program_multirun_escapes,
    gen_class_effect as program_class_effect,
    gen_abc_class as program_abc_class,
    gen_abstract_defs as program_abstract_defs,
    gen_generic_aliases as program_generic_aliases,
    gen_abstract_of as program_abstract_of,
    gen_class_problem as program_class_problem,
    gen_decorators as program_decorators,
    gen_derives as program_derives,
    gen_eager as program_eager,
    gen_effect as program_effect,
    gen_exc_base as program_exc_base,
    gen_hook as program_hook,
    gen_inherit as program_inherit,
    gen_accessor as program_accessor,
    gen_class_ref as program_class_ref,
    gen_dc_options as program_dc_options,
    gen_init_template as program_init_template,
    gen_init_generic as program_init_generic,
    gen_fixed_ann as program_fixed_ann,
    gen_fixed_stores as program_fixed_stores,
    gen_fixed_init as program_fixed_init,
    gen_fixed_layout as program_fixed_layout,
    gen_fixed_layout_body as program_fixed_layout_body,
    gen_fixed_base_properties as program_fixed_base_properties,
    gen_fixed_hierarchy as program_fixed_hierarchy,
    gen_hierarchy_chain as program_hierarchy_chain,
    gen_request_fixed_params as program_request_fixed_params,
    gen_request_hierarchy as program_request_hierarchy,
    gen_admit_named_hierarchies as program_admit_named_hierarchies,
    gen_retry_hierarchy as program_retry_hierarchy,
    gen_template_fix as program_template_fix,
    gen_template_root as program_template_root,
    gen_tmpl_derives as program_tmpl_derives,
    gen_super_init_problem as program_super_init_problem,
    gen_template_subclass as program_template_subclass,
    gen_tmpl_member as program_tmpl_member,
    gen_tmpl_sub as program_tmpl_sub,
    gen_plain_chain as program_plain_chain,
    gen_template_under as program_template_under,
    gen_under_base as program_under_base,
    gen_under_tbase as program_under_tbase,
    gen_tmpl_hint as program_tmpl_hint,
    gen_sub_base as program_sub_base,
    gen_late_sub as program_late_sub,
    gen_template_hierarchy as program_template_hierarchy,
    gen_template_bases as program_template_bases,
    gen_super_arg_types as program_super_arg_types,
    gen_left_out as program_left_out,
    gen_makes_tmpl as program_makes_tmpl,
    gen_ann_classes as program_ann_classes,
    gen_fixed_template_field_ann as program_fixed_template_field_ann,
    gen_init_param_classes as program_init_param_classes,
    gen_init_makes_tmpl as program_init_makes_tmpl,
    gen_objects as program_objects,
    gen_partly as program_partly,
    gen_path_of as program_path_of,
    gen_plain as program_plain,
    gen_prepare_program as program_prepare_program,
    gen_discover_program as program_discover_program,
    gen_discover_code as program_discover_code,
    gen_pure as program_pure,
    gen_raisers as program_raisers,
    gen_subclass_problem as program_subclass_problem,
    gen_on_chain as program_on_chain,
    gen_ordered_class as program_ordered_class,
    gen_ordering_ops as program_ordering_ops,
    gen_trait_root as program_trait_root,
    gen_role_field as program_role_field,
    gen_role_chain as program_role_chain,
    gen_declarer as program_declarer,
    gen_declares as program_declares,
    gen_mro as program_mro,
    gen_mro_first as program_mro_first,
    gen_slotted_trait as program_slotted_trait,
    gen_generic_subclass as program_generic_subclass,
    gen_generic_traits as program_generic_traits,
    gen_implicit_tparams as program_implicit_tparams,
    gen_iter_abc as program_iter_abc,
    gen_inert_subscript as program_inert_subscript,
    gen_iterabc_derived as program_iterabc_derived,
    gen_tmpl_ann as program_tmpl_ann,
    gen_tmpl_of as program_tmpl_of,
)
from src.pystachy_compiler.ir_module import IRModule, gen_ir_module as ir_module_ir_module
from src.pystachy_compiler.pipeline import (
    NormalizedProgram,
    PipelineState,
    PreparedProgram,
    gen_analyze_program as pipeline_analyze_program,
    gen_optimize_program as pipeline_optimize_program,
    gen_finalize_program as pipeline_finalize_program,
    gen_lower_program as pipeline_lower_program,
    gen_typed_program as pipeline_typed_program,
    gen_program as pipeline_program,
)
from src.pystachy_compiler.specs import FIELDVAR, IROPS
from src.pystachy_compiler.statements import (
    gen_augassign as statements_augassign,
    gen_callable_guard as statements_callable_guard,
    gen_check_import as statements_check_import,
    gen_check_special as statements_check_special,
    gen_class_default as statements_class_default,
    gen_default_problem as statements_default_problem,
    gen_del_name as statements_del_name,
    gen_dflt_fn as statements_dflt_fn,
    gen_early_default as statements_early_default,
    gen_for_ as statements_for_,
    gen_for_range as statements_for_range,
    gen_for_rrange as statements_for_rrange,
    gen_for_seq as statements_for_seq,
    gen_hash_helper as statements_hash_helper,
    gen_hidden as statements_hidden,
    gen_hide as statements_hide,
    gen_hoist as statements_hoist,
    gen_hoist_class as statements_hoist_class,
    gen_imported as statements_imported,
    gen_inplace as statements_inplace,
    gen_inplace_subclasses as statements_inplace_subclasses,
    gen_iterable as statements_iterable,
    gen_iterarg as statements_iterarg,
    gen_ival as statements_ival,
    gen_leave as statements_leave,
    gen_decline as statements_decline,
    gen_with_cm as statements_with_cm,
    gen_cm_exits as statements_cm_exits,
    gen_suppress_item as statements_suppress_item,
    gen_loop as statements_loop,
    gen_may_change as statements_may_change,
    gen_mixed_items as statements_mixed_items,
    gen_no_class_names as statements_no_class_names,
    gen_none_operand as statements_none_operand,
    gen_none_operands as statements_none_operands,
    gen_nonemix as statements_nonemix,
    gen_obj_helpers as statements_obj_helpers,
    gen_objlen as statements_objlen,
    gen_owns as statements_owns,
    gen_range_args as statements_range_args,
    gen_range_vals as statements_range_vals,
    gen_recursed as statements_recursed,
    gen_reopt as statements_reopt,
    gen_scan_imports as statements_scan_imports,
    gen_seq_start as statements_seq_start,
    gen_seq_item as statements_seq_item,
    gen_stop_catch as statements_stop_catch,
    gen_next_in as statements_next_in,
    gen_stop_landing as statements_stop_landing,
    gen_stop_classes as statements_stop_classes,
    gen_drain as statements_drain,
    gen_drain_into as statements_drain_into,
    gen_stmt as statements_stmt,
    gen_stmt_main as statements_stmt_main,
    gen_stmts as statements_stmts,
    gen_str_append as statements_str_append,
    gen_unhashable as statements_unhashable,
    gen_while_ as statements_while_,
)
from src.pystachy_compiler.syntax import Node, mk
from src.pystachy_compiler.builtin_bases import (
    gen_bbase as builtin_bases_bbase,
    gen_bbuiltin as builtin_bases_bbuiltin,
    gen_bcalled as builtin_bases_bcalled,
    gen_bkeeps as builtin_bases_bkeeps,
    gen_bkept as builtin_bases_bkept,
    gen_bcompared as builtin_bases_bcompared,
    gen_bsearched as builtin_bases_bsearched,
    gen_bdecay as builtin_bases_bdecay,
    gen_bearly as builtin_bases_bearly,
    gen_bdecays as builtin_bases_bdecays,
    gen_bfill as builtin_bases_bfill,
    gen_bfound as builtin_bases_bfound,
    gen_bfrozen as builtin_bases_bfrozen,
    gen_binit as builtin_bases_binit,
    gen_bitems as builtin_bases_bitems,
    gen_bkind as builtin_bases_bkind,
    gen_bmake as builtin_bases_bmake,
    gen_bmissable as builtin_bases_bmissable,
    gen_bmissing as builtin_bases_bmissing,
    gen_bstored as builtin_bases_bstored,
    gen_bsuper as builtin_bases_bsuper,
    gen_bview as builtin_bases_bview,
)
from src.pystachy_compiler.structs import (
    StructFmt,
    gen_struct_call as structs_struct_call,
    gen_struct_format as structs_struct_format,
    gen_struct_helper as structs_struct_helper,
    gen_struct_nodes as structs_struct_nodes,
    gen_struct_pack as structs_struct_pack,
)
from src.pystachy_compiler.templates import (
    gen_bind as templates_bind,
    gen_constructor_unions as templates_constructor_unions,
    gen_fn_sig as templates_fn_sig,
    gen_fresh_again as templates_fresh_again,
    gen_fresh_param as templates_fresh_param,
    gen_fn_typevar as templates_fn_typevar,
    gen_instance as templates_instance,
    gen_recursion_candidate as templates_recursion_candidate,
    gen_recursion_hint as templates_recursion_hint,
    gen_recursion_seed as templates_recursion_seed,
    gen_generic_ann as templates_generic_ann,
    gen_mapping_ann as templates_mapping_ann,
    gen_generic_hint as templates_generic_hint,
    gen_named_param as templates_named_param,
    gen_named_params as templates_named_params,
    gen_want_params as templates_want_params,
    gen_want_tvars as templates_want_tvars,
    gen_match as templates_match,
    gen_match_items as templates_match_items,
    gen_match_key as templates_match_key,
    gen_names_tv as templates_names_tv,
    gen_specialize as templates_specialize,
    gen_factory_types as templates_factory_types,
    gen_factory_resolve as templates_factory_resolve,
    gen_new_tag as templates_new_tag,
    gen_member_spec as templates_member_spec,
    gen_literal_class as templates_literal_class,
    gen_literal_args as templates_literal_args,
    gen_lit_context as templates_lit_context,
    gen_const_of as templates_const_of,
    gen_const_fields as templates_const_fields,
    gen_selector_key as templates_selector_key,
    gen_selector_args as templates_selector_args,
    gen_selector_type as templates_selector_type,
    gen_selector_fail as templates_selector_fail,
    gen_selector_const as templates_selector_const,
)
from src.pystachy_compiler.utils import RtFn, fxmask
from src.pystachy_compiler.variables import (
    gen_none_extend as variables_none_extend,
    gen_global_setters as variables_global_setters,
    gen_none_arms as variables_none_arms,
    gen_none_global as variables_none_global,
    gen_none_global_resolve as variables_none_global_resolve,
    gen_none_global_store as variables_none_global_store,
    gen_adopt as variables_adopt,
    gen_ahead as variables_ahead,
    gen_applies as variables_applies,
    gen_assign as variables_assign,
    gen_ustore as variables_ustore,
    gen_unpack_next as variables_unpack_next,
    gen_list_slot as variables_list_slot,
    gen_assigned_to as variables_assigned_to,
    gen_calls_open as variables_calls_open,
    gen_cellvars as variables_cellvars,
    gen_genexp_cells as variables_genexp_cells,
    gen_genexp_late as variables_genexp_late,
    gen_class_ahead as variables_class_ahead,
    gen_closure as variables_closure,
    gen_decides as variables_decides,
    gen_declare as variables_declare,
    gen_deco_callee as variables_deco_callee,
    gen_decorate as variables_decorate,
    gen_fn_names as variables_fn_names,
    gen_lib_fn as variables_lib_fn,
    gen_wrap_names as variables_wrap_names,
    gen_default_want as variables_default_want,
    gen_dry as variables_dry,
    gen_cell_recheck as variables_cell_recheck,
    gen_cell_stale as variables_cell_stale,
    gen_stale_testable as variables_stale_testable,
    gen_early as variables_early,
    gen_empty as variables_empty,
    gen_empty_default_typed as variables_empty_default_typed,
    gen_empty_fill_type as variables_empty_fill_type,
    gen_empty_of as variables_empty_of,
    gen_fill as variables_fill,
    gen_fill_calls as variables_fill_calls,
    gen_fill_receiver as variables_fill_receiver,
    gen_fills as variables_fills,
    gen_first_binding as variables_first_binding,
    gen_fn_value as variables_fn_value,
    gen_foreign as variables_foreign,
    gen_global_var as variables_global_var,
    gen_globread as variables_globread,
    gen_gtype as variables_gtype,
    gen_ended_flag as variables_ended_flag,
    gen_imp_flag as variables_imp_flag,
    gen_is_global as variables_is_global,
    gen_items_join as variables_items_join,
    gen_items_kept as variables_items_kept,
    gen_items_remedy as variables_items_remedy,
    gen_item_fill_calls as variables_item_fill_calls,
    gen_item_fills as variables_item_fills,
    gen_live_blocks as variables_live_blocks,
    gen_load_name as variables_load_name,
    gen_lookahead as variables_lookahead,
    gen_lookahead_items as variables_lookahead_items,
    gen_modchk as variables_modchk,
    gen_modframe as variables_modframe,
    gen_modtype as variables_modtype,
    gen_never_filled as variables_never_filled,
    gen_new_closure as variables_new_closure,
    gen_new_global as variables_new_global,
    gen_no_type as variables_no_type,
    gen_none_ends as variables_none_ends,
    gen_none_field_empty as variables_none_field_empty,
    gen_none_read as variables_none_read,
    gen_none_resolve as variables_none_resolve,
    gen_none_type as variables_none_type,
    gen_none_values as variables_none_values,
    gen_only_empties as variables_only_empties,
    gen_own_binding as variables_own_binding,
    gen_own_field_stores as variables_own_field_stores,
    gen_qchain as variables_qchain,
    gen_qtype as variables_qtype,
    gen_qualname as variables_qualname,
    gen_read as variables_read,
    gen_read_ahead as variables_read_ahead,
    gen_refine as variables_refine,
    gen_retval as variables_retval,
    gen_rtype as variables_rtype,
    gen_scope_names as variables_scope_names,
    gen_sets as variables_sets,
    gen_slice_assign as variables_slice_assign,
    gen_slice_change as variables_slice_change,
    gen_slice_check as variables_slice_check,
    gen_slice_store as variables_slice_store,
    gen_slice_target as variables_slice_target,
    gen_star_assign as variables_star_assign,
    gen_static_now as variables_static_now,
    gen_static_whole as variables_static_whole,
    gen_store_name as variables_store_name,
    gen_target_type as variables_target_type,
    gen_tuple_hole as variables_tuple_hole,
    gen_twin as variables_twin,
    gen_twins as variables_twins,
    gen_type_reads as variables_type_reads,
    gen_typed_empty as variables_typed_empty,
    gen_typed_now as variables_typed_now,
    gen_unbound as variables_unbound,
    gen_unbound_local as variables_unbound_local,
    gen_unfilled as variables_unfilled,
    gen_unpacked as variables_unpacked,
    gen_unready as variables_unready,
    gen_walrus as variables_walrus,
    gen_where_def as variables_where_def,
)


class Gen:
    def __init__(self):
        self.pipeline = PipelineState()  # attempt-owned; never borrowed by a function Frame
        # Mark A of the attempt that normalized this load (pipeline.NormalizedProgram): prepare
        # makes it, and where the driver gives it to a new Gen, prepare starts from it instead of
        # normalizing again. Attempt-owned, as pipeline: no Frame, dry() or round holds or restores it
        self.normal: NormalizedProgram | None = None
        # whether gen_normalize_program runs, and the first fact other than a join's hint that it
        # read (fact_read: a decline, narrowing, pass, hierarchy, ...). Prepare takes no mark A
        # where normalizing read a fact, as a round would keep what it made of the facts as they
        # were. Attempt-owned, set before any function compiles: no Frame, dry() or round holds them
        self.normalizing = False
        self.normalfact = ""
        self.classes: dict[str, ClassInfo] = {}
        self.tmpl: dict[str, bool] = {}  # the class templates (an __init__ parameter without an annotation)
        self.compiling = False  # every declaration is made: code is being compiled (see guess)
        self.specing: dict[str, str] = {}  # the specializations being made, by template and argument types
        self.utags: dict[str, int] = {}
        self.specdone: dict[str, str] = {}  # and those made, which the same call gets again
        self.selfcls = ""  # the class whose method or fields are being declared: what typing.Self is
        self.funcs: dict[str, FnInfo] = {}
        self.aliases: dict[str, str] = {}
        self.imports: dict[str, str] = {}
        self.fglobals: dict[str, bool] = {}
        self.mvars: dict[str, bool] = {}  # module-level variables, also those functions assign
        self.gtypes: dict[str, str] = {}
        self.globs: list[Val] = []
        self.gcroots: list[str] = []
        self.consts: list[Data] = []
        self.fieldnames = False  # the program's static class-tag name table, shared by missing-field checks
        self.bconsts: dict[str, Val] = {}  # builtin module singleton values
        # the constant tuples of displays of literals (Gen.tuple_const): each one's name (@tc.N),
        # by its module and items, and each one's Data, by its name (tupleret reads its slots)
        self.tconsts: dict[str, str] = {}
        self.tconstdata: dict[str, Data] = {}
        # Immutable scalar list data, shared across functions/dry runs like the string pool.
        # Frame save/restore leaves this module state in place; a Rejoin creates a fresh Gen.
        self.lconsts: dict[str, str] = {}
        self.strs: dict[str, str] = {}
        self.bstrs: dict[str, str] = {}  # the name of each bytes constant (@b.N), by its bytes
        self.strvals: list[str] = []  # the text of each @s.N
        self.vnodes: list[Val] = []  # the values of "val" nodes, which the compiler makes (vnode)
        self.cmexit = -1  # does a class of the program define __exit__ (1), so that a with block may be skipped (cm_exits)
        # the runtime functions declared, by RUNTIME key, in the order of their first use (which
        # the program's declare lines keep)
        self.rtfns: dict[str, RtFn] = {}
        self.opfxs: dict[str, int] = {}  # the effects of each op of IROPS with fixed effects
        for op in IROPS:
            self.opfxs[op] = fxmask(IROPS[op].replace("T", "").replace("*", ""))
        self.source_lines = SourceLines(wanted(True))
        self.fns: list[IFn] = []  # the functions compiled, in the order they were completed
        self.fll: dict[str, int] = {}  # and their positions there by symbol, once the program is built
        # listguard (gen_listguard): how many calls of each function the program's IR makes, by
        # symbol, once the program is built and before any pass copies one (call_counts)
        self.callsites: dict[str, int] = {}
        self.summaries = EffectSummaries()
        self.ltype: dict[str, str] = {}
        self.lreg: dict[str, str] = {}
        self.gdecl: dict[str, bool] = {}
        self.assigned: dict[str, bool] = {}
        self.compvars: dict[str, int] = {}
        self.compshare: dict[str, str] = {}  # (the names a comprehension's for clause binds into an earlier clause's variables, and their types)
        self.drying = 0  # (dry() is typing an expression from further on in the function)
        # template_bases is making a template hierarchy's specializations, before code is compiled,
        # whose fields guess types: it may specialize the class templates they hold then too
        self.tbasing = 0
        self.loops: list[Loop] = []  # the loops the code being compiled is in, innermost last
        self.exits: list[Exit] = []  # what break, continue and return must do on their way out, innermost last
        self.wdepth: list[int] = []  # len(exits) when each enclosing loop began
        self.handler = ""  # the landing block of the innermost try statement around the code, or ""
        self.excs: list[Val] = []  # the exceptions being handled by the except clauses around it (bare raise)
        self.carried = Val("", "")  # a return's value while leave() runs the finally blocks it leaves
        # the names of except ... as clauses around it that have a variable of their own (another
        # type than the name has outside): [name, its type outside ("": a global), register, flag]
        self.shadows: list[list[str]] = []
        self.xcls: dict[str, bool] = {}  # exception classes whose objects are made: they get an ExcClass
        self.xvals: dict[str, bool] = {}  # exception classes of the program used as values: calls of class objects make them (exc_ctors)
        self.xmods: dict[str, bool] = {}  # exception classes whose __module__ the program assigns (C.__module__ = v: exc_set_module)
        self.xsigs: dict[str, int] = {}  # each argument type of calls of class objects ("": none): its table's number
        self.xctors: dict[str, bool] = {}  # the functions exc_ctors compiled ("<table>.<class>"): does the class's __init__ take it
        self.xtypes: dict[str, bool] = {}  # the static types of exceptions whose type() became a class object ("exc": any)
        self.exctree = ""  # the str constant of the exception classes with their bases (exc_tree), once made
        self.eh = False  # the program has try or with (closed world): exceptions are on (pys_eh_on)
        self.opts: dict[str, bool] = {}  # the optimizations on (optimizations()), once program() starts
        self.lcs: list[str] = []
        self.lct: list[str] = []
        self.lcsoft: list[bool] = []
        self.reds: dict[str, Reduce] = {}  # the reductions (reduce), by the key their items' node holds
        self.ret = "None"
        self.retann = False
        self.nn: dict[str, bool] = {}
        self.dynints: dict[str, bool] = {}  # the boxes a test proved hold an int or a bool (dynamic.py)
        self.dyntested: dict[str, bool] = {}  # the object boxes an isinstance() test narrowed (dynamic.py)
        self.selfname = ""
        self.lazy: dict[str, FnInfo] = {}
        self.lazyat: dict[str, int] = {}  # each lazy function's position in lazy, once it is complete
        self.wake: list[int] = []  # a min-heap of the positions of those called and not yet compiled
        self.called: dict[str, bool] = {}
        self.gflag: dict[str, bool] = {}
        self.ocls: dict[str, int] = {}  # classes and container-subclass unions: id in descriptors
        self.ocmp: dict[str, bool] = {}  # those of ocls a descriptor compares, not only prints (obj_helpers)
        self.fchk: dict[str, bool] = {}  # the records whose fields desc is checking
        self.hcls: dict[str, bool] = {}  # those of them that keys hash through the program (H<id>: obj_hash)
        self.one: dict[str, bool] = {}  # those whose != a dynamic value runs through the program (@o.ne: pys_dyn_ne)
        self.xobj: dict[str, bool] = {}  # those whose comparisons with a dynamic value of another type run their methods (@o.x: dyn_xhelper)
        self.lenient = False
        self.uflags: dict[str, bool] = {}
        self.lflag: dict[str, str] = {}
        # the names the function appends to (s += t, s = s + t: str_appends), and the "owned" flag
        # of each that is a str local: the slot of an int that is 1 where its str is one an append
        # made and that nothing else holds (see str_append); appending: the append's own read of it
        self.appends: dict[str, bool] = {}
        self.owned: dict[str, str] = {}
        self.appending = False
        # the box slot of each int or float local of a module that compiles Any as dyn, and of each
        # such module variable of a program that has one (gidbox), which holds the box its binding
        # has as an Any value, null until it has one: every crossing of the binding gives that one
        # object (dyn_box, #797)
        self.idbox: dict[str, str] = {}
        self.gidbox: dict[str, str] = {}
        # the classes the program makes a weak reference to (weakref.ref's __pys_weakref_new), and
        # "id" once it compiles id() of an Any value: what makes the lifetime of a local's object
        # observable, which keep_bindings then holds to the binding (#2143, #2148). Compiling only
        # adds to them, a speculative pass (dry, tried) too: an extra entry only keeps more bindings
        self.weakcls: dict[str, bool] = {}
        self.idseen: dict[str, bool] = {}
        # (class_values.py) the files of modules that opt in to dynamic Any whose classes are
        # read as class boxes (the driver's, kept across passes); those that read one as a typed
        # class object in this pass, but those that name type[C] of an ordinary class themselves;
        # the modules' statements, and the files of the modules that name one (clsann -1: not
        # looked for yet)
        self.clsany: dict[int, bool] = {}
        self.clsused: dict[int, bool] = {}
        self.clsbodies: list[Node] = []
        self.clsannfiles: dict[int, bool] = {}
        self.clsann = -1
        # the number of stores into each such slot (a new binding) that the compiler has emitted in
        # the function being compiled: a value read before one crosses with the box its slot held
        # at the read (dyn_id_held). It only grows there, and speculative compilation (dry) does not
        # undo it; Frame keeps a function's counts while it compiles another, whose slots' names
        # may repeat its own (#807)
        self.idstores: dict[str, int] = {}
        # the flags of the names that imports in try statements bind (imp_flag): module code's
        # globals defined so far, and the function's own, each name's slot or cell
        self.impg: dict[str, bool] = {}
        self.iflag: dict[str, str] = {}
        self.modlevel = False
        self.n = 0
        self.ncasts = 0  # (the casts made so far, numbered below zero until their function is complete: gen_cast)
        self.cur = "entry"
        self.term = False
        # the block convert_at's value reaches its phi from, which its caller reads at once (a
        # conversion's test may end it in a block of its own): no state a pass or dry() keeps
        self.convedge = ""
        self.line = 0
        self.curfn = FnInfo("<module>", "@main.init", mk("block", "", 0, []), "")
        self.fn = IFn(self.curfn)  # the function being built
        self.blk: Blk = self.fn.blocks[0]  # and its block that code goes to
        # parameters of a template's function whose argument is None, and the line from which one
        # may hold a value of another type: its first binding (none_ends), once compiled the line
        # that gives it that value (see assign, static_type)
        self.nonevars: dict[str, int] = {}
        # the statements that may assign each name, for a variable typed from None (none_type):
        # found once a function needs them (none_sites), then with the key ""
        self.nonesites: dict[str, list[Node]] = {}
        self.nonepending: dict[str, bool] = {}
        self.noneglobalpending: dict[str, bool] = {}  # unresolved global reads, shared by nested compiles
        # optional, union and class locals: the narrower type a read has here (see narrows)
        self.narrowed: dict[str, str] = {}
        # attribute paths that a test narrowed are entries of narrowed too (unions.py: path_key).
        # pseq numbers the operations that may change an attribute's value, and the facts: pcall
        # is the last that may run code of the program or write objects' fields, pstamps the
        # last store to each attribute name ("a" + name) and local slot ("l" + register), and
        # plogk/plogv their values before each stamp, which an if statement takes back for its
        # other branch (path_undo). pfield: the attribute whose store setfield is compiling.
        # preadn/preadv/preads: the attribute paths the statement being compiled has read, each
        # one's value and when; psess: the dry() sessions that are open, 0 for code that is kept
        self.pseq = 0
        self.pcall = 0
        self.pstamps: dict[str, int] = {}
        self.plogk: list[str] = []
        self.plogv: list[int] = []
        self.pfield = ""
        self.preadn: list[Node] = []
        self.preadv: list[Val] = []
        self.preads: list[int] = []
        self.preadb: list[str] = []  # (and the block that read it, for path_dominates; pdoms: its answers)
        self.pdoms: dict[str, bool] = {}
        self.psess: list[int] = [0]
        self.pdry = 0
        self.nonecmp = False  # the read being compiled is compared with None (see none_type)
        self.anyopt = False  # an optional, union or class local exists: narrows has work to do
        self.building: dict[str, bool] = {}  # the functions being compiled
        self.wide: dict[str, bool] = {}  # optional values read from a global or a field (function + register), which no test narrows
        self.soft = Node("", "", 0)  # a display compared with a value: what it holds widens the type expected of it (see wider)
        self.nokey = Node("", "", 0)
        self.stkkey = self.nokey  # a tuple display that a lookup takes as its key (lookup_key): made in the frame
        self.cmpnode = self.nokey  # the operand of x is None (is not None) being compiled (see none_field)
        self.fieldcmp = False  # the field read being compiled is that operand
        self.rolex = ""  # the object, typed as a secondary base, that the access being compiled knows to be of exactly that class (role_field)
        self.nonereads: dict[str, str] = {}  # Class.field -> where it was read as None, the only value it gets (none_field)
        self.fieldbusy: dict[str, bool] = {}  # Class.field whose type none_field is looking for
        self.attrvals: dict[str, list[Node]] = {}  # attribute name -> the values the program's code stores to it (attr_values)
        self.attrown: dict[str, list[Node]] = {}  # and the class statement whose method stores each to its self (or nokey)
        # joins (see join_hint): the types an earlier pass found for locations whose inferred type
        # took no value stored to them, which this pass compiles them with, as if annotated; the
        # ones this pass finds; whether a value a location does not take is an error (the last
        # pass, as for every compilation but driver.compile_program's earlier ones)
        self.hints: dict[str, str] = {}
        self.newhints: dict[str, str] = {}
        self.materialized: list[FnInfo] = []  # inherited methods given their own bodies (materialize), in order
        self.dynwlog: list[str] = []  # the locals dyn_widen made dynamic, "function\0name", in order (tried_back)
        # what set_param, set_fglob and set_pending wrote over, in order (tried_back)
        self.reclog_f: list[FnInfo] = []
        self.reclog_field: list[str] = []
        self.reclog_j: list[int] = []
        self.reclog_old: list[str] = []
        self.clslog_ci: list[ClassInfo] = []
        self.clslog_key: list[str] = []
        self.clslog_old: list[str] = []
        self.pendlog_key: list[str] = []
        self.pendlog_old: list[str] = []
        self.scalog_f: list[FnInfo] = []  # functions whose numeric proof changed, and what it was (numeric_proof)
        self.scalog_old: list[int] = []
        self.ftlog_ci: list[ClassInfo] = []  # fields typed where code first stores to them, and what they held (set_ftype)
        self.ftlog_key: list[str] = []
        self.ftlog_old: list[str] = []
        self.lklog_f: list[FnInfo] = []  # templates whose last instance key changed, and what it was (set_lastikey)
        self.lklog_old: list[str] = []
        self.fklog_key: list[str] = []  # fields whose holes' tokens changed (fkk), and what they held ("\x00": none; set_fkk)
        self.fklog_old: list[str] = []
        self.latelog_ci: list[ClassInfo] = []  # late fields whose state changed (flate), and what it was (late_state)
        self.latelog_key: list[str] = []
        self.latelog_old: list[str] = []
        # reflection records whose name or field table was attached, with the slots it held (set_refl)
        self.rflog_d: list[Data] = []
        self.rflog_ref: list[int] = []
        self.rflog_was: list[str] = []
        self.rflog_item: list[int] = []
        self.rflog_count: list[Val] = []
        # when this pass first read each key of hints, and each prefix it scanned, in reads made
        # (hint, hint_has, hint_scan; trimmed with the registries, tried_back); the joins each
        # compiled function found, and whether that function held the first read of every one
        # (function: for tools/inference_restarts.py, #1804)
        self.hintread: dict[str, int] = {}
        self.hintscan: dict[str, int] = {}
        self.hintn = 0
        self.hintwhere: dict[str, str] = {}
        self.joinspans: list[str] = []
        self.joinreplays = 0  # (function bodies compiled again with the joins they found: joins_again)
        self.replaying: list[str] = []  # (the joins of the body being compiled again so, until it reads them)
        self.final = True
        # comparison methods (Class.method) that @o.x.<class> does not call with an Any value, as
        # their call with one did not compile on an earlier pass (dyn_xbody); the ones this pass
        # finds; the method whose call with one is being compiled (then an error restarts: gen_err)
        self.xnot: dict[str, bool] = {}
        self.newx: dict[str, bool] = {}
        self.xwant: dict[str, bool] = {}  # narrowings of class tuples that a function needs (narrows, err)
        self.newwant: dict[str, bool] = {}  # and those this pass found it needs
        self.ncand: dict[str, bool] = {}  # the narrowings this pass did not make (narrows)
        self.xtry = ""
        # the optional attempts this pass declined where they were made (redeclined), each one's
        # function compiled again from where it started
        self.declined_here = 0
        # the bodies this pass compiled again from where they started with the narrowings that
        # their errors asked for (wanted_at)
        self.wanted_here = 0
        # the global types this pass refined, what each held before and its keys' kinds (gkk;
        # "\x00": none), and the holes it decided and what each held before, which compiling a
        # function again gives back (tried_back)
        self.undo_names: list[str] = []
        self.undo_types: list[str] = []
        self.undo_kinds: list[str] = []
        self.undo_holes: list[int] = []
        self.undo_holetypes: list[str] = []
        self.undo_holeops: list[Ins | None] = []  # (and each one's op, its type and its read mark)
        self.undo_optypes: list[str] = []
        self.undo_closed: list[str] = []
        # the specializations made so far (instance): each template, its key in the template's
        # insts, the name messages give it and its signature's bytes
        # the functions compiled so far and what each one's compile changes of it held before
        # (gen_function), which tried_back gives back to those whose compile it takes back
        self.compiled_fns: list[FnInfo] = []
        self.compiled_ret: list[str] = []
        self.compiled_noret: list[bool] = []
        self.compiled_node: list[Node] = []
        self.compiled_scalar: list[bool] = []
        self.compiled_only: list[bool] = []
        self.instfns: list[FnInfo] = []
        self.instkeys: list[str] = []
        self.instwho: list[str] = []
        self.instsize: list[int] = []
        # Protocol classes as interfaces (interfaces.py): their operations, which the program's
        # class statements give before any code is compiled; and the tables of the implementation
        # types converted to them, keyed "<impl> <interface>", which conversions add
        self.ifaces: dict[str, Iface] = {}
        self.itabs: dict[str, ITab] = {}
        # generic Protocols: their type variables, stubbed class statements and modules; the
        # interfaces of their bindings (and Iterator[T]'s) that this pass made, by key, and those
        # of the whole compilation (the driver's, kept across passes: iface_of)
        self.ifgeneric: dict[str, list[str]] = {}
        self.ifnodes: dict[str, Node] = {}
        self.ifmods: dict[str, str] = {}
        self.ifmade: dict[str, str] = {}
        self.ifspecs: dict[str, list[str]] = {}
        self.ifbad: dict[str, str] = {}  # Protocol classes that are no interface: why (protocol_problem)
        self.joinkind = ""  # the location being stored to, which a join may widen: "local", "global", "field"
        self.joinname = ""  # (its name: the variable's, or the field's key, see field_key)
        self.jointype = ""  # (and its type)
        self.joinsrc = self.nokey  # the value being assigned (see join_hint)
        self.retseen: dict[str, bool] = {}  # templates' functions a call used the return type of while they were compiled
        self.branch = 0  # how many if branches and loop bodies enclose the code being compiled
        self.making: list[str] = []  # the template functions being compiled, each with its call site
        self.template_bytes = 0  # bytes in the signatures of the active instance() calls
        self.template_instances = 0  # retained instances in this compilation, including completed ones
        self.template_retained = 0  # and the bytes of their signatures
        self.retainers: dict[str, int] = {}  # and those of each template, by the name messages give it
        self.unsupported: dict[str, str] = {}  # classes of imported modules that cannot be compiled: why
        # Program-wide names only: retained by fresh-Gen retries, never speculative layouts.
        self.hierarchies: dict[str, bool] = {}
        self.deferred_hierarchies: dict[str, bool] = {}
        # the classes that wait for a class that an import cycle's module declares first, their
        # base or a generic base's type argument, or for a class that waits so, with the name
        # that reads it in their bases: left out until a use requests them (program.late_chain),
        # then admitted after it (program.late_classes); prep_admit's, as unsupported is
        self.latebase: dict[str, Node] = {}
        # the imported modules' classes whose statements check the classes their bases name
        # where they run, with those names' nodes (statements' base_bound): all of them, in a
        # program where prep_admit admitted a class of latebase; prep_admit's too
        self.basereads: dict[str, list[Node]] = {}
        # admit_named_hierarchies: whether an earlier attempt's admissions failed (then it admits
        # nothing), and whether this pass admitted (the driver then compiles the passes after it
        # as a trial)
        self.noadmit = False
        self.admitted_named = False
        # whether this attempt started with no fact inferred from compiled code (no join, decline,
        # narrowing or pass counted: Facts.inferred would change nothing), so that an admission that
        # asks for more hierarchies runs again in place (program.py's gen_admit_program)
        self.uninferred = False
        # (admission admitted admit_named_hierarchies' hierarchies in place: the rest of this attempt
        # is the trial that the driver's next pass would have been)
        self.admitted_here = False
        # the specializations of subclasses whose own __init__ is a template that compiled code
        # made (program.py's late_sub), by specialize's key: the class and the argument types, made
        # where the classes are declared in each pass after (template_bases); retained by retries
        # as hierarchies. newlate: this pass added one, so it ends in NeedHierarchy
        self.tlate: dict[str, list[str]] = {}
        self.newlate = False
        # each class template under an ordinary class (program.py's template_under): that class,
        # which its specializations derive from, the template itself from none (made per pass)
        self.tbases: dict[str, str] = {}
        # the greatest class tag: those assigned as classes are declared, then those of a template
        # hierarchy's specializations, made later (templates.new_tag); never reused
        self.ntag = 0
        # the templates (by selector_key) whose instances are keyed by their calls' literal arguments
        # of the parameters named (space-separated): the driver's, which a pass whose only other
        # outcome was an error extends (gen_err, NeedSelectors); empty in all other programs
        self.selectors: dict[str, str] = {}
        self.cnodes: dict[int, Node] = {}  # every module-level class or subclass statement, by line
        self.hooks: dict[str, str] = {}  # see hook()
        self.chooks: dict[int, str] = {}
        self.flagged: dict[str, bool] = {}  # globals whose "is assigned" flag effect() reads
        self.unraised: dict[str, bool] = {}  # the modules where a class left out held an operation that may raise, not evaluated (left_out)
        self.noneglobals: dict[str, bool] = {}  # module globals of imported modules that are always None
        self.intglobals: dict[str, str] = {}  # single-binding module int literals, after normal read checks
        self.declflag = False  # a comparison method returns NotImplemented: its hidden variable is declared (decl_flag)
        self.abcsets = False  # an annotation names collections.abc.Set, which holds a frozenset once a pass is told so (ann_base, coerce)
        self.intat: dict[str, int] = {}  # the line of each constant's own binding (including from-imports)
        self.strglobals: dict[str, str] = {}  # single-binding module str literals: formats for str.format()
        self.guessvars: dict[str, str] = {}  # comprehension variables that guess binds to their items' types
        self.guessowner: dict[str, FnInfo] = {}  # and the function whose comprehension binds each
        self.globanns: dict[str, Node] = {}  # and the annotations of single-binding annotated globals (module_anns)
        # single-binding module globals: their values and modules (analysis.module_values), which
        # field inference types them by (guess); guessing: those whose value it is typing now
        self.globvalues: dict[str, Node] = {}
        self.globowners: dict[str, Mod] = {}
        self.globalts: dict[str, list[Node]] = {}  # (the values of other bindings in if branches)
        self.guessing: dict[str, bool] = {}
        # the types guess() gave constants' values within one guess of a constant's value, which
        # starts afresh, and the reads of a constant being guessed that it has cut (guess)
        self.globguess: dict[str, str] = {}
        self.guesscuts = 0
        self.strtuples: dict[str, list[str]] = {}  # and tuples of them: functools.wraps()'s assigned
        self.abstracts: dict[str, list[str]] = {}  # each class's own @abstractmethod methods (abstract_defs)
        self.abcmeta: dict[str, bool] = {}  # the classes whose statements pass metaclass=ABCMeta
        # each module's TYPE_CHECKING that is a constant False (false_flag()), and its names that hold a
        # test of the platform (Loader.platform_flags()): the literal each holds, "False" or "True"
        self.constflags: dict[str, str] = {}
        self.earlycopies: dict[str, str] = {}  # the types of modules' copies of other modules' constants (program.py), declared where a circular import reads them
        self.sentinelglobals: dict[str, bool] = {}  # the module globals whose one binding is NAME = object() (program.py: sentinel parameters)
        # an imported module's globals (and defs and classes) that other code may find unbound:
        # not assigned on every path through its module code, or before an import that may run
        # code calling back into the module
        self.late: dict[str, bool] = {}
        self.lib = False  # declaring an imported module's function: what it cannot compile is an error only where it is called
        self.ext = ""  # pystachy ext: the name of the CPython extension module the program becomes
        self.libdir = ""  # the lib/ beside the compiler, the last directory of the module path (lib_fn)
        self.prefix = ""  # the directory that holds it, absolute: sys.prefix (gen_modattr)
        self.moddirs: list[str] = []  # the module path, absolute: where imports are found, in order (importlib.metadata)
        self.csyms: dict[str, ExternDecl] = {}  # @ffi.extern: each C symbol's ABI plan (one signature per program)
        self.csymline: dict[str, int] = {}  # and the line that declared it
        self.cdirect: dict[str, bool] = {}  # the C symbols a GLUE module (lib/pyobj.py) calls directly, declared once
        self.extvars: dict[str, int] = {}  # pystachy ext: the main module's variables, and the line that binds each
        self.rtmode = False  # compiling runtime.py: its pys_* functions join runtime.c's under their C names (see runtime_ir)
        self.rtdefs: dict[str, FnInfo] = {}  # runtime mode: the pys_* functions this module defines, by C name
        self.rtcache = False  # runtime mode, for the driver's runtime cache: PYSTACHY_IRFX is the program's
        self.externs: dict[str, ExternDecl] = {}  # attempt-owned C adapters and runtime declarations, serialized only in lower_module
        self.deps: dict[str, str] = {}  # the modules each module's top-level code imports, space-separated
        self.comp: dict[str, str] = {}  # each module's strongly connected component of that graph (one of its modules)
        self.flowmod = ""
        self.flowctx: dict[str, list[dict[str, bool]]] = {}  # module globals, safe bindings and deletions for lazy method flow
        self.fvars: dict[str, bool] = {}  # the module's variables that its code so far has made functions (name = f: user_call)
        self.flowlater: list[Node] = []  # the bodies of module code's lambdas, analysed once flowctx has the module's (fl_nested)
        # the defs and lambdas inside functions, each as one function (an instance) compiles it: by
        # "<that function's symbol> <the node>" (closure_key), their position in closures
        self.closures: list[Closure] = []
        self.clokeys: dict[str, int] = {}
        self.cells: dict[str, str] = {}  # the function's variables that closures take: the cell of each (a pointer)
        self.adapters: dict[str, str] = {}  # "<function value type> <Callable type>" -> its adapter's symbol (Gen.adapter)
        self.adrets: dict[str, str] = {}  # "<function value type> <parameter types>" -> what it returns (Gen.adapter_ret)
        self.ncv = 0  # the adapters named (@cv.N), each before its body is compiled, which may name others
        self.dispatchers: dict[str, FnInfo] = {}  # "<receiver>.<method>(<argument types>)" -> its shared override selection (@vd.N, Gen.dispatch_call)
        self.cacheforms: dict[str, int] = {}  # cached calls: positional count and ordered keyword names
        self.decorated: dict[str, bool] = {}  # the defs of a module's top level that bind what their decorators give (decorate)
        self.decoexprs: dict[str, Node] = {}  # "<module> <line>" -> the dotted name of the decorator there (deco_callee)
        self.cvos: dict[str, bool] = {}  # the constant Callable objects defined (Gen.to_callable)
        self.nlw: dict[str, bool] = {}  # and those of them, or of the variables it takes, that a closure assigns (nonlocal)
        # the generator object a call of a generator function made last (the call's value), and that
        # function (Gen.call_fn): a loop over that value owns the generator (owned_gen)
        self.gencall = ""
        self.gencallf: FnInfo | None = None
        self.ngenexp = 0  # the generator expressions made values (genexp_value): each a function of its own
        self.vowned: dict[str, FnInfo] = {}  # val nodes of such generators (owned_node), by the node's text
        self.genplain: dict[str, bool] = {}  # the generator types none of whose bodies can recur (Gen.recursionscope)
        # the functions of closed recursion (Gen.recursionscope), whose depth lowering passes as
        # an argument
        self.rdpass: dict[str, bool] = {}
        # the program uses the generator protocol's send() or throw(), or the value of a yield
        # (generators.uses_protocol, closed world): its generators' promises hold what is sent and
        # thrown, and their yields take them (docs/internals.md#generators)
        self.gproto = False
        # the program reads the exception being handled, sys.exception() (generators.reads_handled):
        # a generator's try statements tell its own from its resumer's (exc_mark, exc_back)
        self.excread = False
        # the program reads an exception's __cause__ (generators.reads_cause): raise ... from c
        # and PEP 479's RuntimeError record it (pys_exc_setcause)
        self.causeread = False
        self.stmtexpr: Node | None = None  # the expression of the expression statement being compiled
        self.mcall: Node | None = None  # the call o.m(...) whose method Gen.method is compiling (close())
        # tupleret (Gen.tuple_rets): the functions lowered to return their tuple's slots by value,
        # by symbol, with how many slots, and the calls that take them so, by "<caller's symbol>
        # %tN". These ABI decisions belong to finalization; IRModule.llvm keeps only lowering scratch.
        self.vrets: dict[str, int] = {}
        self.vconst: dict[str, bool] = {}  # (those of them that may return a constant tuple: vagg)
        self.vcalls: dict[str, bool] = {}
        self.elsekids: list[Node] = []  # the body of a for/while ... else loop being compiled
        self.elsebrk = ""  # and the label after its else block
        self.brks: list[list[dict[str, str]]] = []  # for each loop being compiled, what narrowed holds at its breaks
        self.elsebrks: list[dict[str, str]] = []  # those of the last loop with an else block
        # empty [] and {} assigned to a variable without a type: its type has "?" until a use shows
        # what the container holds (see fill). The op that makes one holds a hole, which gets that
        # type (lowering prints a dict's key kind from it)
        self.allowq = False  # the read being compiled may see such a type (len(), a truth test)
        self.lkk: dict[str, str] = {}  # a local's holes, space-separated
        self.gkk: dict[str, str] = {}  # a global's
        self.fkk: dict[str, str] = {}  # a field's (its root class's "Class.name": Gen.field_root)
        self.fholes: dict[str, bool] = {}  # the names of fields that held no type yet (scan_fields)
        self.holes: list[str] = [""]  # each hole's type, "" until a use shows it (0: no hole)
        # the op that holds each hole (Gen.hole's rt op, typed_empty's empty.kind), which Gen.decide_hole
        # gives the hole's type as it is decided; like holes, it only grows (dry() and a discarded
        # body leave theirs unreachable), and the next pass of the program starts afresh
        self.holeops: list[Ins | None] = [None]
        self.holefns: list[IFn | None] = [None]  # (and the function each hole's op is in)
        # the functions built so far that Gen.settle left a placeholder in, which the frontend may
        # still decide (a module global's type, a template's return): gen_settle_program
        self.openfns: list[IFn] = []
        # the key kinds that lowering stores for those of dicts and sets, by the container's type:
        # a new one's (rt dict.new, set.new) and a result's (empty.kind, built). Gen.key_kinds
        # fills them once the typed program is final, and only lowering reads them: no frontend
        # or speculative compilation (dry, Frame) sees them, and Rejoin starts from a new Gen
        self.keykinds: dict[str, str] = {}
        self.builtkinds: dict[str, str] = {}
        # globals that hold the same empty container (X = Y at module level), one type: each one's
        # class of twins (named by a member), and each class's members
        self.twin_of: dict[str, str] = {}
        self.twin_set: dict[str, list[str]] = {}
        self.origin: dict[str, str] = {}  # X -> Y for those, where an annotation of the container belongs
        # code compiled before module code assigns what it reads (a template's function called
        # early, a function compiled early for a global's type: see ahead and early)
        self.inits: dict[str, FnInfo] = {}  # each module's top-level code, by module name
        self.mfile: dict[str, str] = {}  # each module's file, by module name
        # the modules whose code records where it has ended (@init.<name>$ended), which code of a
        # module they import reads as their package's attribute (Mod.endread, Gen.modchk)
        self.endread: dict[str, bool] = {}
        self.compiled: dict[str, bool] = {}  # the functions compiled so far, by their LLVM name
        self.busy: dict[str, bool] = {}  # the globals ahead() is typing
        self.pending: dict[str, bool] = {}  # default values' globals declared before their def or class statement
        # compiling a from-import of a global its module may leave unbound when the import runs:
        # CPython would raise ImportError, with the module's path, and Pystachy raises AttributeError,
        # so the global must have its type already (no ahead, early or twins)
        self.copying = False
        self.live = False  # fills skips the loops over the empty tuple too (see unfilled)
        self.dead = False  # and found a fill there, or in a branch a static test removes
        self.whole = 0  # static() for the if at this line that fills searches, -1 for none_ends
        self.unsure = False  # and a type not known yet left the test undecided (see static_type)
        # a template's function returning such an empty container without a type (see retval):
        # the locals it returns so, space-separated, by its LLVM name, and the functions whose
        # return type of that kind a call has used, so that it can no longer change (see adopt)
        self.qret: dict[str, str] = {}
        self.qholes: dict[str, list[int]] = {}  # direct/forwarded empty returns' layout holes, typed by adopt
        self.qused: dict[str, str] = {}  # layouts already consumed by recursive calls
        self.qforward: dict[str, bool] = {}  # open returns include a forwarded empty result
        self.qroot: dict[str, FnInfo] = {}  # by such a function: the one whose open result it returns, of a call cycle (qchain)
        self.inited: dict[str, bool] = {}  # the modules whose top-level code is compiled
        self.guessed: dict[str, str] = {}  # by function: why such a container is list[int] or dict[int, int] there, for a type error
        self.galias: dict[str, bool] = {}  # the classes whose body binds __class_getitem__ = classmethod(GenericAlias) (generic_aliases)
        self.nts: dict[str, bool] = {}  # the typing.NamedTuple classes: a dataclass whose fields cannot be assigned (see nt_class)
        self.cnts: dict[str, Node] = {}  # those namedtuple() makes, class templates: their "namedtuple" nodes (Loader.nt_class)
        self.ntdflts: dict[str, str] = {}  # the type of each one's _field_defaults, once its global is declared (nt_defaults)
        self.hasfrozen = False  # a @dataclass(frozen=True) class: except clauses list dataclasses.FrozenInstanceError
        self.scanning: dict[str, bool] = {}  # the properties whose setters scan_fields is scanning (C.x)
        self.lazyspec = False  # set while gen_late_fields reads a late store: a class not yet made raises Unmade (specialize, member_spec, iface_of)
        # the statements that run after each store whose setter scan_fields is scanning, outermost
        # first (those of its method that follow it, or a chained assignment's that follow it),
        # and the name of the object each of those methods assigns fields of (its first parameter)
        self.scanlater: list[Node] = []
        self.scanme: list[str] = []
        # "C.x": class attribute x of plain class C, which the program assigns through the class
        # (C.x = v, cls.x += 1): a global that objects read until they assign x (see cvar_stores)
        self.cvars: dict[str, bool] = {}
        # "C.x": each attribute the program assigns through class C's name, found before the
        # classes' fields are declared (class_stores): a class template's specialization made
        # before cvar_stores takes its class variables from it (specialize), and cvar_stores
        # then keeps those it found too; made per pass, as cvars
        self.cstores: dict[str, bool] = {}
        # Shadow globals survive dry/nested compilation like class defaults; a retry
        # creates a fresh Gen, and Frame save/restore does not discard their declarations.
        self.cshadowed: dict[str, bool] = {}
        self.typevars: list[str] = []  # module globals bound to typing.TypeVar(...) or TypeVarTuple(...), which only annotations may name
        self.tvtuples: dict[str, bool] = {}  # those bound to a TypeVarTuple, which an annotation unpacks (*Ts)
        self.tvdefaults: dict[str, bool] = {}  # and those with a default (TypeVar("T", default=...), class C[T = int])
        # the generic classes (class C(Generic[T, *Ts]) and class C[T, *Ts]): their type variables,
        # which the arguments of the call that makes an object bind (see bind)
        self.tparams: dict[str, list[str]] = {}
        # class V(G[X, ...], H[Y, ...]) of generic classes G and H that bind nothing
        # (generic_subclass): for each, the types X, ... that bind its TypeVars for the methods of
        # V's objects (tv_bound); "~T" where generic V passes its own TypeVar T on
        self.genargs: dict[str, dict[str, list[str]]] = {}
        self.implicitgen: dict[str, bool] = {}  # the classes generic only by their bases' subscripts (program.implicit_tparams)
        self.iterabc: dict[str, bool] = {}  # the classes whose base was collections.abc's Iterator or Iterable (program.iter_abc)
        self.pep695: dict[str, bool] = {}  # the generic classes of PEP 695's syntax, class C[T] (reflection: __type_params__)
        # the classes that derive from a builtin container (builtin_bases.py), class C(list): each
        # one's base as its class statement names it, and the builtin type its objects begin as,
        # once asked for (bbase: list[T], or list[?] where a bare base's items have no type yet,
        # until a first fill shows them: bfound). Program state, as classes and nts are, which no
        # frame saves: a nested compile (bearly's early one, a template's instance) and dry() may
        # find a bare base's type, which the function they interrupt then needs and keeps (the
        # items a fill stores have the type that dry() computes). A Rejoin's fresh Gen starts from
        # the hint bfound leaves in newhints, or without it where a declined attempt restored
        # newhints as it raised Rejoin (dynamic.py's optional cases, a declined narrowing)
        self.bsubn: dict[str, Node] = {}
        self.bsub: dict[str, str] = {}
        # the type aliases, by qualified name: the statement that binds each (Mod.taliases), and
        # those whose annotation alias_ann is making the type of
        self.taliases: dict[str, Node] = {}
        self.recursive: dict[str, str] = {}  # named finite recursive value graphs
        self.resolving: list[str] = []
        self.unaliased = 0  # (the nodes unalias has made of the annotation it expands)
        self.reflrecs: dict[str, Data] = {}  # the reflection records made (refl_record), by global name
        self.reflstores: dict[str, bool] = {}  # the attribute names the program's assignments assign (refl_stored)
        self.refllate: dict[str, bool] = {}  # those assigned other than by an __init__ through its object (refl_late)
        self.refltexts: list[RText] = []  # the deferred texts of reflective lookups (refl_defer)
        self.reflcopies = 1  # the copies of the code being compiled that unrolled loops make (refl_unroll_for)
        # dynamic values (dynamic.py): the runtime data the module declares (RTDATA), the DynTypes
        # of the classes whose objects are boxed (in the order they were made), the dispatchers
        # (by key, with the dunder each runs and the line of its first use) and what they were
        # last compiled for (dyn_dispatchers)
        self.rtdatas: dict[str, bool] = {}
        self.dyntypes: dict[str, str] = {}
        self.dynclasses: list[str] = []
        self.dynfns: dict[str, FnInfo] = {}
        self.dynkeys: dict[str, str] = {}
        self.dynlines: dict[str, int] = {}
        self.dynsig = ""
        # the generator types (gen[Y], "" while a generator's type is undecided) of generator
        # functions whose send type is None that use a yield's value or yield from another
        # (gen_yield_value, gen_yield_from): send() of another value through Any would lose it
        self.genreads: dict[str, bool] = {}
        # and the function value types boxed, with their DynTypes, and the constant boxes of defs
        self.dynfuncs: list[str] = []
        self.dynfnt: dict[str, str] = {}
        self.dynboxes: dict[str, bool] = {}
        # and, by function, the locals made dynamic from their first store and the return types
        # made dynamic (with the error a refusal reports, and its line), which compile it again
        # (dyn_widen), and the functions a call from another function used the return type of while
        # they were compiled (dyn_again)
        self.dynwide: dict[str, dict[str, bool]] = {}
        self.dynrets: dict[str, str] = {}
        self.dynrline: dict[str, int] = {}
        self.dynseen: dict[str, bool] = {}
        # and the items of displays whose dry-run types dyn_dry remembers for the statement being
        # compiled, with those types (each item's memo is its position)
        self.dmemo: list[DMemo] = []

    # ---- promoting ints (bigints.py)
    def int_policy(self, line: int) -> bool:
        return bigints_int_policy(self, line)

    def read_policy(self) -> bool:
        return bigints_read_policy(self)

    def big(self, lo: Val, hi: str = "null") -> Val:
        return bigints_big(self, lo, hi)

    def big_lo(self, v: Val) -> Val:
        return bigints_big_lo(self, v)

    def big_hi(self, v: Val) -> Val:
        return bigints_big_hi(self, v)

    def to_big(self, v: Val) -> Val:
        return bigints_to_big(self, v)

    def big_fits(self, vs: list[Val]) -> str:
        return bigints_big_fits(self, vs)

    def big_call(self, op: str, x: Val, y: Val) -> Val:
        return bigints_big_call(self, op, x, y)

    def big_arith(self, op: str, a: Val, b: Val) -> Val:
        return bigints_big_arith(self, op, a, b)

    def big_known(self, op: str, x: Val, y: Val) -> str:
        return bigints_big_known(self, op, x, y)

    def big_truediv(self, x: Val, y: Val) -> Val:
        return bigints_big_truediv(self, x, y)

    def big_unary(self, op: str, v: Val) -> Val:
        return bigints_big_unary(self, op, v)

    def big_abs(self, v: Val) -> Val:
        return bigints_big_abs(self, v)

    def big_cmp(self, op: str, a: Val, b: Val) -> Val:
        return bigints_big_cmp(self, op, a, b)

    def big_float_cmp(self, op: str, a: Val, b: Val) -> Val:
        return bigints_big_float_cmp(self, op, a, b)

    def big_truth(self, v: Val) -> str:
        return bigints_big_truth(self, v)

    def big_str(self, v: Val) -> Val:
        return bigints_big_str(self, v)

    def big_hash(self, v: Val) -> Val:
        return bigints_big_hash(self, v)

    def big_float(self, v: Val) -> Val:
        return bigints_big_float(self, v)

    def big_narrow(self, v: Val) -> Val:
        return bigints_big_narrow(self, v)

    def big_index(self, v: Val, of: Val) -> Val:
        return bigints_big_index(self, v, of)

    def big_byte(self, v: Val) -> Val:
        return bigints_big_byte(self, v)

    def big_parse(self, s: Val, base: Val) -> Val:
        return bigints_big_parse(self, s, base)

    def big_tuple_narrow(self, v: Val) -> Val:
        return bigints_big_tuple_narrow(self, v)

    def big_box(self, v: Val) -> Val:
        return bigints_big_box(self, v)

    def big_unbox(self, v: Val) -> Val:
        return bigints_big_unbox(self, v)

    def big_opt_narrow(self, v: Val) -> Val:
        return bigints_big_opt_narrow(self, v)

    def big_opt_str(self, v: Val) -> Val:
        return bigints_big_opt_str(self, v)

    def big_opt_hash(self, v: Val) -> Val:
        return bigints_big_opt_hash(self, v)

    def big_opt_or(self, v: Val, none: str) -> Val:
        return bigints_big_opt_or(self, v, none)

    def big_status(self, v: Val) -> Val:
        return bigints_big_status(self, v)

    def big_len(self, v: Val) -> Val:
        return bigints_big_len(self, v)

    def big_slot(self, raw: str, fn: str, args: list[str], two: bool = False) -> Val:
        return bigints_big_slot(self, raw, fn, args, two)

    def big_list_value(self, o: Val, i: str, raw: str, keep: bool = False) -> Val:
        return bigints_big_list_value(self, o, i, raw, keep)

    def item_type(self, t: str) -> str:
        return bigints_item_type(self, t)

    def big_list_store(self, o: Val, v: Val, method: str, index: str) -> None:
        bigints_big_list_store(self, o, v, method, index)

    def list_coerce(self, v: Val, et: str) -> Val:
        return bigints_list_coerce(self, v, et)

    def list_hold(self, v: Val, et: str) -> Val:
        return bigints_list_hold(self, v, et)

    def big_items(self, o: Val) -> Val:
        return bigints_big_items(self, o)

    def update_pairs(self, d: str, v: Val, kv: list[str]) -> None:
        bigints_update_pairs(self, d, v, kv)

    def held_value(self, v: Val, keep: bool = False) -> Val:
        return bigints_held_value(self, v, keep)

    def search_hold(self, v: Val, et: str, t: str) -> Val:
        return bigints_search_hold(self, v, et, t)

    def held_read(self, v: Val) -> Val:
        return bigints_held_read(self, v)

    def held_default(self, v: Val, et: str, vt: str) -> Val:
        return bigints_held_default(self, v, et, vt)

    def held_pair(self, v: Val) -> Val:
        return bigints_held_pair(self, v)

    def key_hold(self, k: Val, kt: str) -> Val:
        return bigints_key_hold(self, k, kt)

    def dict_int(self, t: str) -> bool:
        return bigints_dict_int(self, t)

    def big_dict_value(self, d: Val, e: str, keep: bool = False) -> Val:
        return bigints_big_dict_value(self, d, e, keep)

    def dict_bigkey(self, t: str) -> bool:
        return bigints_dict_bigkey(self, t)

    def key_coerce(self, k: Val, kt: str) -> Val:
        return bigints_key_coerce(self, k, kt)

    def key_slot(self, k: Val) -> str:
        return bigints_key_slot(self, k)

    def big_key_entry(self, d: Val, k: Val, fn: str) -> str:
        return bigints_big_key_entry(self, d, k, fn)

    def dict_key_args(self, kx: Val, k: str) -> list[str]:
        return bigints_dict_key_args(self, kx, k)

    def dict_key_fn(self, fn: str, kx: Val) -> str:
        return bigints_dict_key_fn(self, fn, kx)

    def big_key(self, k: Val) -> Val:
        return bigints_big_key(self, k)

    def dict_put(self, d: Val, k: Val, ks: str, v: Val, kv: list[str]) -> None:
        bigints_dict_put(self, d, k, ks, v, kv)

    def dict_value(self, d: Val, e: str, keep: bool = False) -> Val:
        return bigints_dict_value(self, d, e, keep)

    def dict_key(self, d: Val, e: str) -> Val:
        return bigints_dict_key(self, d, e)

    def big_dict_key(self, d: Val, e: str) -> Val:
        return bigints_big_dict_key(self, d, e)

    def dict_box(self, b: str) -> Val:
        return bigints_dict_box(self, b)

    def big_dict_method(self, o: Val, m: str, args: list[Node]) -> Val:
        return bigints_big_dict_method(self, o, m, args)

    def big_dict_call(self, o: Val, m: str, kx: Val, k: str, d: Val, has: bool, x: str) -> Val:
        return bigints_big_dict_call(self, o, m, kx, k, d, has, x)

    def big_popitem(self, o: Val) -> Val:
        return bigints_big_popitem(self, o)

    def dict_store(self, d: str, key: str, v: Val, kv: list[str], e: str = "") -> None:
        return bigints_dict_store(self, d, key, v, kv, e)

    def set_int(self, t: str) -> bool:
        return bigints_set_int(self, t)

    def big_set_value(self, s: Val, j: str) -> Val:
        return bigints_big_set_value(self, s, j)

    def set_value(self, s: Val, j: str) -> Val:
        return bigints_set_value(self, s, j)

    def set_coerce(self, v: Val, et: str) -> Val:
        return bigints_set_coerce(self, v, et)

    def set_store(self, s: str, v: Val, et: str) -> None:
        bigints_set_store(self, s, v, et)

    def big_set_method(self, o: Val, m: str, args: list[Node]) -> Val:
        return bigints_big_set_method(self, o, m, args)

    def big_list_minmax(self, o: Val, maximum: bool) -> Val:
        return bigints_big_list_minmax(self, o, maximum)

    def big_list_find(self, o: Val, x: Val, op: int, st: str, en: str) -> Val:
        return bigints_big_list_find(self, o, x, op, st, en)

    def big_list_method(self, o: Val, m: str, args: list[Node]) -> Val:
        return bigints_big_list_method(self, o, m, args)

    def big_hashed(self, v: Val) -> Val:
        return bigints_big_hashed(self, v)

    def bool_numeric(self, f: FnInfo, j: int) -> bool:
        return bigints_bool_numeric(self, f, j)

    def big_item(self, v: Val, lo: Val, k: int, j: str) -> Val:
        return bigints_big_item(self, v, lo, k, j)

    def big_view_test(self, v: Val, t: str) -> str:
        return bigints_big_view_test(self, v, t)

    def big_tuple_view(self, v: Val, t: str) -> Val:
        return bigints_big_tuple_view(self, v, t)

    def big_tuple_repr(self, v: Val) -> Val:
        return bigints_big_tuple_repr(self, v)

    def big_tuple_hash(self, v: Val) -> Val:
        return bigints_big_tuple_hash(self, v)

    def big_literal(self, text: str) -> Val:
        return bigints_big_literal(self, text)

    def big_binop(self, op: str, a: Val, b: Val, shown: str='') -> Val:
        return bigints_big_binop(self, op, a, b, shown)

    def big_compare(self, op: str, a: Val, b: Val) -> Val:
        return bigints_big_compare(self, op, a, b)

    def big_builtin(self, name: str, vals: list[Val]) -> Val:
        return bigints_big_builtin(self, name, vals)

    def big_method(self, v: Val, m: str) -> Val:
        return bigints_big_method(self, v, m)

    # ---- dynamic values (dynamic.py)
    def dyn_policy(self, line: int) -> bool:
        return dynamic_dyn_policy(self, line)

    def dyn_pairs(self) -> bool:
        return dynamic_dyn_pairs(self)

    def dyn_object_only(self, what: str, vals: list[Val]) -> None:
        return dynamic_dyn_object_only(self, what, vals)

    def fn_identity(self, f: FnInfo) -> bool:
        return dynamic_fn_identity(self, f)

    def idhere(self) -> bool:
        return dynamic_idhere(self)

    def class_identity(self, ci: ClassInfo) -> bool:
        return dynamic_class_identity(self, ci)

    def global_identity(self, name: str) -> bool:
        return dynamic_global_identity(self, name)

    def rtdata(self, sym: str) -> str:
        return dynamic_rtdata(self, sym)

    def dyn_percent(self, fmt: Val, args: Val) -> Val:
        return dynamic_dyn_percent(self, fmt, args)

    def dyn_boxable(self, t: str) -> str:
        return dynamic_dyn_boxable(self, t)

    def dyn_type(self, t: str) -> str:
        return dynamic_dyn_type(self, t)

    def dyn_class_type(self, c: str) -> str:
        return dynamic_dyn_class_type(self, c)

    def dyn_xmethod(self, c: str, m: str) -> bool:
        return dynamic_dyn_xmethod(self, c, m)

    def dyn_xhelper(self, c: str) -> None:
        return dynamic_dyn_xhelper(self, c)

    def xdecline(self, method: FnInfo, after: bool) -> None:
        return dynamic_xdecline(self, method, after)

    def dyn_xbody(self, c: str) -> None:
        return dynamic_dyn_xbody(self, c)

    def dyn_box(self, v: Val) -> Val:
        return dynamic_dyn_box(self, v)

    def dyn_id_box(self, v: Val) -> Val:
        b = dynamic_dyn_id_box(self, v)
        if v.t != "dyn" and b.v != v.v:
            # A box made here holds a value of a known type: no isinstance() test is needed for
            # its operations (dyn_object_only)
            self.dyntested[b.v] = True
        return b

    def json_any(self, name: str, args: list[Node], want: str, resultsoft: bool, policy: bool = True) -> Val | None:
        return dynamic_json_any(self, name, args, want, resultsoft, policy)

    def dyn_id_held(self, v: Val) -> Val:
        return dynamic_dyn_id_held(self, v)

    def lazy_field(self, o: str, f: str, line: int) -> str:
        return dynamic_lazy_field(self, o, f, line)

    def id_move(self, e: Node) -> bool:
        return dynamic_id_move(self, e)

    def id_live(self, f: FnInfo, body: list[Node], odd: dict[str, bool]) -> None:
        return dynamic_id_live(self, f, body, odd)

    def id_dead(self, n: Node, x: str, start: bool) -> bool:
        return dynamic_id_dead(self, n, x, start)

    def id_quiet_copy(self, n: Node) -> bool:
        return dynamic_id_quiet_copy(self, n)

    def id_stmt(self, n: Node) -> None:
        return dynamic_id_stmt(self, n)

    def lazy_fields(self, f: FnInfo, body: list[Node]) -> None:
        return dynamic_lazy_fields(self, f, body)

    def lazy_test(self, e: Node) -> bool:
        return dynamic_lazy_test(self, e)

    def lazy_value(self, e: Node) -> bool:
        return dynamic_lazy_value(self, e)

    def lazy_inert(self, n: Node) -> bool:
        return dynamic_lazy_inert(self, n)

    def lazy_barrier(self, n: Node) -> None:
        return dynamic_lazy_barrier(self, n)

    def lazy_resolve(self, x: str) -> None:
        return dynamic_lazy_resolve(self, x)

    def lazy_store(self, o: Val, box: str, name: str) -> bool:
        return dynamic_lazy_store(self, o, box, name)

    def lazy_assign(self, n: Node) -> bool:
        return dynamic_lazy_assign(self, n)

    def lazy_on(self, x: str) -> Val:
        return dynamic_lazy_on(self, x)

    def lazy_share(self, x: str) -> None:
        return dynamic_lazy_share(self, x)

    def lazy_while(self, n: Node) -> None:
        return dynamic_lazy_while(self, n)

    def dyn_id_read(self, v: Val, slot: str) -> None:
        return dynamic_dyn_id_read(self, v, slot)

    def dyn_id_fresh(self, v: Val) -> bool:
        return dynamic_dyn_id_fresh(self, v)

    def dyn_id_arg(self, v: Val) -> Val:
        return dynamic_dyn_id_arg(self, v)

    def dyn_id_store(self, slot: str, v: Val, t: str) -> None:
        return dynamic_dyn_id_store(self, slot, v, t)

    def dyn_union_box(self, v: Val) -> Val:
        return dynamic_dyn_union_box(self, v)

    def dyn_tagged_type(self, v: Val) -> str:
        return dynamic_dyn_tagged_type(self, v)

    def dyn_is_dataclass(self, o: Val) -> Val:
        return dynamic_dyn_is_dataclass(self, o)

    def dyn_typeof(self, v: Val) -> str:
        return dynamic_dyn_typeof(self, v)

    def dyn_raw(self, v: Val) -> Val:
        return dynamic_dyn_raw(self, v)

    def dyn_payload(self, v: Val, t: str) -> Val:
        return dynamic_dyn_payload(self, v, t)

    def dyn_unbox(self, v: Val, t: str, what: str = "") -> Val:
        return dynamic_dyn_unbox(self, v, t, what)

    def dyn_check(self, v: Val, ts: list[str], shown: str) -> None:
        return dynamic_dyn_check(self, v, ts, shown)

    def dyn_select(self, v: Val, ts: list[str], t: str) -> Val:
        return dynamic_dyn_select(self, v, ts, t)

    def dyn_test(self, v: Val, ts: list[str]) -> str:
        return dynamic_dyn_test(self, v, ts)

    def dyn_isa(self, v: Val, t: str) -> str:
        return dynamic_dyn_isa(self, v, t)

    def dyn_unboxable(self, t: str) -> bool:
        return dynamic_dyn_unboxable(self, t)

    def dyn_value_type(self, v: Val) -> str:
        return dynamic_dyn_value_type(self, v)

    def dyn_untyped_empty(self, e: Node) -> bool:
        return dynamic_dyn_untyped_empty(self, e)

    def dyn_untyped_items(self, ks: list[Node]) -> bool:
        return dynamic_dyn_untyped_items(self, ks)

    def empty_ctor(self, e: Node) -> str:
        return dynamic_empty_ctor(self, e)

    def dyn_types_of(self, t: str) -> list[str]:
        return dynamic_dyn_types_of(self, t)

    def dyn_isinst_types(self, c: Node) -> list[str]:
        return dynamic_dyn_isinst_types(self, c)

    def dyn_seq_types(self) -> list[str]:
        return dynamic_dyn_seq_types(self)

    def dyn_seq_regular(self, v: Val) -> str:
        return dynamic_dyn_seq_regular(self, v)

    def dyn_isinst(self, v: Val, c: Node) -> Val:
        return dynamic_dyn_isinst(self, v, c)

    def dyn_narrow_type(self, c: Node, truth: bool) -> str:
        return dynamic_dyn_narrow_type(self, c, truth)

    def dyn_narrowed(self, v: Val, nt: str) -> Val:
        return dynamic_dyn_narrowed(self, v, nt)

    def dyn_proven_int(self, v: Val) -> Val:
        return dynamic_dyn_proven_int(self, v)

    def dyn_widen(self, name: str, t: str) -> bool:
        return dynamic_dyn_widen(self, name, t)

    def dyn_fields(self, ci: ClassInfo) -> None:
        return dynamic_dyn_fields(self, ci)

    def dyn_field_stores(self, ci: ClassInfo, f: FnInfo, ns: list[Node]) -> None:
        return dynamic_dyn_field_stores(self, ci, f, ns)

    def dyn_guessed(self, e: Node, f: FnInfo) -> bool:
        return dynamic_dyn_guessed(self, e, f)

    def dyn_global_ahead(self, name: str, t: str) -> bool:
        return dynamic_dyn_global_ahead(self, name, t)

    def dyn_stores_ahead(self, ns: list[Node], name: str, env: dict[str, bool]) -> bool:
        return dynamic_dyn_stores_ahead(self, ns, name, env)

    def dyn_ahead(self, e: Node, env: dict[str, bool]) -> bool:
        return dynamic_dyn_ahead(self, e, env)

    def dyn_items_ahead(self, it: Node, env: dict[str, bool]) -> str:
        return dynamic_dyn_items_ahead(self, it, env)

    def dyn_widened(self, name: str) -> bool:
        return dynamic_dyn_widened(self, name)

    def dyn_none_first(self, name: str) -> None:
        return dynamic_dyn_none_first(self, name)

    def dyn_asked(self, f: FnInfo) -> int:
        return dynamic_dyn_asked(self, f)

    def dyn_again(self, f: FnInfo, asked: int) -> bool:
        return dynamic_dyn_again(self, f, asked)

    def dyn_arith(self, op: str, a: Val, b: Val, inplace: bool = False) -> Val:
        return dynamic_dyn_arith(self, op, a, b, inplace)

    def dyn_unary(self, op: str, v: Val) -> Val:
        return dynamic_dyn_unary(self, op, v)

    def dyn_compare(self, op: str, a: Val, b: Val) -> Val:
        return dynamic_dyn_compare(self, op, a, b)

    def dyn_cmp2(self, op: str, a: Val, b: Val) -> Val:
        return dynamic_dyn_cmp2(self, op, a, b)

    def dyn_identity(self, op: str, a: Val, b: Val) -> Val:
        return dynamic_dyn_identity(self, op, a, b)

    def dyn_search_same(self, item: Val, x: Val) -> Val:
        return dynamic_dyn_search_same(self, item, x)

    def dyn_truth(self, v: Val) -> str:
        return dynamic_dyn_truth(self, v)

    def dyn_str(self, v: Val) -> Val:
        return dynamic_dyn_str(self, v)

    def dyn_repr(self, v: Val) -> Val:
        return dynamic_dyn_repr(self, v)

    def dyn_len(self, v: Val) -> Val:
        return dynamic_dyn_len(self, v)

    def dyn_hash(self, v: Val) -> Val:
        return dynamic_dyn_hash(self, v)

    def dyn_getitem(self, o: Val, k: Val) -> Val:
        return dynamic_dyn_getitem(self, o, k)

    def dyn_setitem(self, o: Val, k: Val, v: Val) -> None:
        return dynamic_dyn_setitem(self, o, k, v)

    def dyn_delitem(self, o: Val, k: Val) -> None:
        return dynamic_dyn_delitem(self, o, k)

    def dyn_contains(self, o: Val, k: Val) -> Val:
        return dynamic_dyn_contains(self, o, k)

    def dyn_int(self, v: Val) -> Val:
        return dynamic_dyn_int(self, v)

    def dyn_float(self, v: Val) -> Val:
        return dynamic_dyn_float(self, v)

    def dyn_real(self, v: Val) -> Val:
        return dynamic_dyn_real(self, v)

    def dyn_type_name(self, v: Val) -> Val:
        return dynamic_dyn_type_name(self, v)

    def dyn_dispatcher(self, key: str, ptypes: list[str], ret: str, dunder: str) -> FnInfo:
        return dynamic_dyn_dispatcher(self, key, ptypes, ret, dunder)

    def dyn_call(self, f: FnInfo, args: list[Val]) -> Val:
        return dynamic_dyn_call(self, f, args)

    def dyn_body(self, key: str) -> None:
        return dynamic_dyn_body(self, key)

    def dyn_fn_arms(self, f: FnInfo, key: str, o: Val, args: list[Val]) -> None:
        return dynamic_dyn_fn_arms(self, f, key, o, args)

    def dyn_supports(self, c: str, key: str, dunder: str, nargs: int) -> bool:
        return dynamic_dyn_supports(self, c, key, dunder, nargs)

    def dyn_takes(self, fm: FnInfo, own: int, nargs: int) -> bool:
        return dynamic_dyn_takes(self, fm, own, nargs)

    def dyn_arity(self, fm: FnInfo, own: int, nargs: int) -> str:
        return dynamic_dyn_arity(self, fm, own, nargs)

    def dyn_bind(self, fm: FnInfo, own: int, key: str, an: list[Node]) -> str:
        return dynamic_dyn_bind(self, fm, own, key, an)

    def dyn_call_args(self, key: str, args: list[Val]) -> list[Node]:
        return dynamic_dyn_call_args(self, key, args)

    def dyn_lookup(self, o: Val, m: str, npos: int, names: list[str]) -> Val:
        return dynamic_dyn_lookup(self, o, m, npos, names)

    def dyn_reflected(self, f: FnInfo, c: str, r: str, a: Val, b: Val, ok: str) -> None:
        return dynamic_dyn_reflected(self, f, c, r, a, b, ok)

    def dyn_arm(self, f: FnInfo, key: str, dunder: str, x: Val, args: list[Val]) -> None:
        return dynamic_dyn_arm(self, f, key, dunder, x, args)

    def dyn_return(self, f: FnInfo, r: Val) -> None:
        return dynamic_dyn_return(self, f, r)

    def dyn_builtin_methods(self, f: FnInfo, key: str, o: Val, args: list[Val]) -> None:
        return dynamic_dyn_builtin_methods(self, f, key, o, args)

    def dyn_builtin_takes(self, bt: str, m: str, n: int) -> bool:
        return dynamic_dyn_builtin_takes(self, bt, m, n)

    def dyn_fresh(self, v: Val) -> Val:
        return dynamic_dyn_fresh(self, v)

    def tried(self) -> Tried:
        return dynamic_tried(self)

    def redeclined(self, t: Tried, retry: Rejoin) -> bool:
        return dynamic_redeclined(self, t, retry)

    def declined_at(self, t: Tried, attempt: str, retry: Rejoin) -> bool:
        return dynamic_declined_at(self, t, attempt, retry)

    def wanted_at(self, t: Tried, retry: Rejoin) -> bool:
        return dynamic_wanted_at(self, t, retry)

    def set_ftype(self, ci: ClassInfo, name: str, t: str) -> None:
        dynamic_set_ftype(self, ci, name, t)

    def set_lastikey(self, f: FnInfo, key: str) -> None:
        dynamic_set_lastikey(self, f, key)

    def set_refl(self, d: Data, ref: int, name: str, item: int, count: Val) -> None:
        dynamic_set_refl(self, d, ref, name, item, count)
    def joins_again(self, f: FnInfo, t: Tried, retry: Rejoin | None) -> list[str]:
        return dynamic_joins_again(self, f, t, retry)

    def join_reads(self, keys: list[str]) -> None:
        dynamic_join_reads(self, keys)

    def joins_settled(self, keys: list[str]) -> None:
        dynamic_joins_settled(self, keys)

    def set_param(self, f: FnInfo, field: str, j: int, t: str) -> None:
        dynamic_set_param(self, f, field, j, t)

    def set_fglob(self, ci: ClassInfo, fl: str, g: str) -> None:
        dynamic_set_fglob(self, ci, fl, g)

    def set_pending(self, key: str, on: bool) -> None:
        dynamic_set_pending(self, key, on)

    def refine_global(self, name: str, t: str) -> None:
        return dynamic_refine_global(self, name, t)

    def undo_hole(self, k: int) -> None:
        return dynamic_undo_hole(self, k)

    def dyn_packed_fixed(self, t: str) -> bool:
        return dynamic_dyn_packed_fixed(self, t)

    def dyn_packed_fixed_fn(self, fm: FnInfo) -> bool:
        return dynamic_dyn_packed_fixed_fn(self, fm)

    def dyn_attr_runtime(self, op: str, o: Val, name: Val, v: Val) -> Val:
        return dynamic_dyn_attr_runtime(self, op, o, name, v)
    def dyn_fresh_items(self, v: Val) -> Val:
        return dynamic_dyn_fresh_items(self, v)

    def dyn_dir(self, o: Val) -> Val:
        return dynamic_dyn_dir(self, o)

    def dyn_vars(self, o: Val, attr: bool) -> Val:
        return dynamic_dyn_vars(self, o, attr)

    def dyn_fallback(self, f: FnInfo, key: str, ps: list[Val]) -> None:
        return dynamic_dyn_fallback(self, f, key, ps)

    def dyn_dispatchers(self) -> bool:
        return dynamic_dyn_dispatchers(self)

    def dyn_builtin(self, name: str, vals: list[Val]) -> Val:
        return dynamic_dyn_builtin(self, name, vals)

    def dyn_builtin_arg(self, name: str, v: Val, none: str) -> Val:
        return dynamic_dyn_builtin_arg(self, name, v, none)

    def dyn_update(self, d: Val, x: Val) -> None:
        return dynamic_dyn_update(self, d, x)

    def dyn_tuple(self, v: Val) -> Val:
        return dynamic_dyn_tuple(self, v)

    def dyn_hasattr(self, v: Val, a: str) -> Val:
        return dynamic_dyn_hasattr(self, v, a)

    def dyn_getattr(self, o: Val, a: str) -> Val:
        return dynamic_dyn_getattr(self, o, a)

    def dyn_setattr(self, o: Val, a: str, v: Val) -> None:
        return dynamic_dyn_setattr(self, o, a, v)

    def dyn_method(self, o: Val, m: str, args: list[Node]) -> Val:
        return dynamic_dyn_method(self, o, m, args)

    def dyn_method_found(self, o: Val, m: str, args: list[Node], h: Val) -> Val:
        return dynamic_dyn_method_found(self, o, m, args, h)

    def dyn_format(self, v: Val, spec: Val) -> Val:
        return dynamic_dyn_format(self, v, spec)

    def dyn_type_module(self, v: Val) -> Val:
        return dynamic_dyn_type_module(self, v)

    def dyn_bound(self, v: Val, bound: bool) -> str:
        return dynamic_dyn_bound(self, v, bound)

    def dyn_index(self, v: Val, none: str, wide: bool = False, keep: bool = False) -> Val:
        return dynamic_dyn_index(self, v, none, wide, keep)

    def dyn_slice(self, o: Val, bs: list[Node]) -> Val:
        return dynamic_dyn_slice(self, o, bs)

    def dyn_mixed(self, es: list[Node], display: list[Node]) -> bool:
        return dynamic_dyn_mixed(self, es, display)

    def dyn_dry(self, e: Node) -> str:
        return dynamic_dyn_dry(self, e)

    def dyn_callables(self, ts: list[str]) -> bool:
        return dynamic_dyn_callables(self, ts)

    def dyn_fn_type(self, ft: str) -> str:
        return dynamic_dyn_fn_type(self, ft)

    def dyn_kind_type(self, name: str) -> str:
        return dynamic_dyn_kind_type(self, name)

    def dyn_fn_box(self, v: Val) -> Val:
        return dynamic_dyn_fn_box(self, v)

    def dyn_call_value(self, o: Val, args: list[Node]) -> Val:
        return dynamic_dyn_call_value(self, o, args)

    def dyn_star_call(self, o: Val, args: list[Node], method: str = "", found: Val | None = None) -> Val:
        return dynamic_dyn_star_call(self, o, args, method, found)

    def dyn_fn_takes(self, ft: str, key: str, an: list[Node]) -> str:
        return dynamic_dyn_fn_takes(self, ft, key, an)

    def dyn_sum(self, xs: Val, start: Val) -> Val:
        return dynamic_dyn_sum(self, xs, start)

    def dyn_sum_slots(self, r: Reduce) -> None:
        return dynamic_dyn_sum_slots(self, r)

    def dyn_sum_start(self, r: Reduce, start: Val) -> None:
        return dynamic_dyn_sum_start(self, r, start)

    def dyn_sum_item(self, r: Reduce, value: Val) -> None:
        return dynamic_dyn_sum_item(self, r, value)

    def dyn_sum_end(self, r: Reduce) -> Val:
        return dynamic_dyn_sum_end(self, r)

    # ---- end of dynamic values
    # ---- reflection (reflection.py)
    def refl_typeof(self, n: Node) -> Node | None:
        return reflection_refl_typeof(self, n)

    def refl_concrete(self, t: str) -> list[str]:
        return reflection_refl_concrete(self, t)

    def refl_may_none(self, v: Val) -> bool:
        return reflection_refl_may_none(self, v)

    def refl_split(self, v: Val, nonnull: bool = False, guarded: bool = False) -> list[RLeaf]:
        return reflection_refl_split(self, v, nonnull, guarded)

    def refl_split_class(self, v: Val) -> list[RLeaf]:
        return reflection_refl_split_class(self, v)

    def refl_type_name(self, c: str, what: str) -> str:
        return reflection_refl_type_name(self, c, what)

    def refl_record(self, c: str) -> str:
        return reflection_refl_record(self, c)

    def refl_builtin_class(self, t: str) -> str:
        return reflection_refl_builtin_class(self, t)

    def refl_class_problem(self, c: str) -> str:
        return reflection_refl_class_problem(self, c)

    def refl_class_value(self, c: str) -> Val:
        return reflection_refl_class_value(self, c)

    def refl_type_value(self, v: Val) -> Val:
        return reflection_refl_type_value(self, v)

    def refl_standin_pick(self, k: Val, what: str, default: Val) -> Val:
        return reflection_refl_standin_pick(self, k, what, default)

    def refl_standin_of(self, v: Val) -> Val:
        return reflection_refl_standin_of(self, v)

    def refl_dynamic_type(self, v: Val) -> None:
        return reflection_refl_dynamic_type(self, v)

    def refl_type_of(self, v: Val, what: str, nonnull: bool = False) -> list[RLeaf]:
        return reflection_refl_type_of(self, v, what, nonnull)

    def refl_class_of(self, v: Val, nonnull: bool = False, t: str = "%ptr") -> Val:
        return reflection_refl_class_of(self, v, nonnull, t)

    def refl_type_attr(self, x: Node, what: str) -> Val:
        return reflection_refl_type_attr(self, x, what)

    def refl_type_operand(self, n: Node) -> str:
        return reflection_refl_type_operand(self, n)

    def refl_dyn_type_cmp(self, n: Node, pre: list[Val]) -> Val:
        return reflection_refl_dyn_type_cmp(self, n, pre)

    def refl_callable_source(self, ft: str) -> int:
        return reflection_refl_callable_source(self, ft)

    def refl_callable_kinds(self) -> dict[str, int]:
        return reflection_refl_callable_kinds(self)

    def refl_callable_kind(self, c: Val) -> Val:
        return reflection_refl_callable_kind(self, c)

    def refl_callable_dyntype(self, v: Val) -> None:
        reflection_refl_callable_dyntype(self, v)

    def refl_callable_type(self, v: Val) -> str:
        return reflection_refl_callable_type(self, v)

    def refl_type_cmp(self, n: Node) -> Val | None:
        return reflection_refl_type_cmp(self, n)

    def refl_name(self, n: Node) -> str:
        return reflection_refl_name(self, n)

    def refl_args(self, name: str, args: list[Node], lo: int, hi: int) -> None:
        return reflection_refl_args(self, name, args, lo, hi)

    def refl_has(self, c: str, a: str) -> str:
        return reflection_refl_has(self, c, a)

    def refl_join(self, vals: list[Val], what: str) -> str:
        return reflection_refl_join(self, vals, what)

    def refl_phi(self, vals: list[Val], blocks: list[str], end: str, what: str) -> Val:
        return reflection_refl_phi(self, vals, blocks, end, what)

    def refl_catch_attr(self, x: Val, a: str, d: Val, vals: list[Val], blocks: list[str], end: str, truth: bool = False, body: Node | None = None, runtime: Val | None = None) -> None:
        return reflection_refl_catch_attr(self, x, a, d, vals, blocks, end, truth, body, runtime)

    def refl_getattr(self, args: list[Node], want: str, split: bool = False) -> Val:
        return reflection_refl_getattr(self, args, want, split)

    def refl_setattr(self, args: list[Node]) -> Val:
        return reflection_refl_setattr(self, args)

    def refl_bound_once(self, name: str) -> list[str] | None:
        return reflection_refl_bound_once(self, name)

    def refl_const_names(self, it: Node) -> list[str] | None:
        return reflection_refl_const_names(self, it)

    def refl_unroll_for(self, n: Node) -> bool:
        return reflection_refl_unroll_for(self, n)

    def refl_supported(self, c: str, what: str) -> None:
        return reflection_refl_supported(self, c, what)

    def refl_defines(self, c: str, m: str) -> bool:
        return reflection_refl_defines(self, c, m)

    def refl_names(self, c: str) -> list[list[str]]:
        return reflection_refl_names(self, c)

    def refl_listed(self, c: str, nk: list[str]) -> bool:
        return reflection_refl_listed(self, c, nk)

    def refl_init_order(self, c: str, f: FnInfo, out: list[str], maybe: dict[str, bool]) -> bool:
        return reflection_refl_init_order(self, c, f, out, maybe)

    def refl_dict_order(self, c: str) -> list[str]:
        return reflection_refl_dict_order(self, c)

    def refl_order(self, c: str) -> tuple[list[str], str]:
        return reflection_refl_order(self, c)

    def refl_stored(self, name: str) -> bool:
        return reflection_refl_stored(self, name)

    def refl_late(self, name: str) -> bool:
        return reflection_refl_late(self, name)

    def refl_fields_table(self, c: str) -> str:
        return reflection_refl_fields_table(self, c)

    def refl_layout_record(self, c: str) -> str:
        return reflection_refl_layout_record(self, c)

    def refl_dict_of(self, n: Node) -> Node | None:
        return reflection_refl_dict_of(self, n)

    def refl_vars_text(self, o: Val, known: bool) -> Val:
        return reflection_refl_vars_text(self, o, known)

    def refl_textual(self, n: Node) -> bool:
        return reflection_refl_textual(self, n)

    def refl_defer(self, n: Node) -> Val:
        return reflection_refl_defer(self, n)

    def refl_finish(self, v: Val, conv: str) -> Val:
        return reflection_refl_finish(self, v, conv)

    def refl_dict_operand(self, n: Node, x: Node) -> Val:
        return reflection_refl_dict_operand(self, n, x)

    def refl_unroll_dict(self, n: Node, d: Node, x: Node, m: str) -> None:
        return reflection_refl_unroll_dict(self, n, d, x, m)

    def refl_size_check(self, ov: Val, flagged: list[str], snap: list[str]) -> None:
        return reflection_refl_size_check(self, ov, flagged, snap)

    def refl_dir_names(self, c: str) -> list[list[str]]:
        return reflection_refl_dir_names(self, c)

    def refl_dir(self, x: Node) -> Val:
        return reflection_refl_dir(self, x)

    def refl_dir_of(self, it: Node) -> Node | None:
        return reflection_refl_dir_of(self, it)

    def refl_dict_copy(self, d: Node) -> Val:
        return reflection_refl_dict_copy(self, d)

    def refl_dict_format(self, d: Node, keys: list[str], fmt: str, what: str) -> Val:
        return reflection_refl_dict_format(self, d, keys, fmt, what)

    def refl_percent(self, fmt: str, d: Node) -> Val:
        return reflection_refl_percent(self, fmt, d)

    def refl_format_map(self, fmt: str, d: Node) -> Val:
        return reflection_refl_format_map(self, fmt, d)

    def refl_dc_class(self, x: Node, what: str) -> str:
        return reflection_refl_dc_class(self, x, what)

    def refl_dc_check(self, t: str, what: str) -> str:
        return reflection_refl_dc_check(self, t, what)

    def refl_dc_names(self, it: Node) -> list[str] | None:
        return reflection_refl_dc_names(self, it)

    def refl_unroll_fields(self, n: Node, names: list[str]) -> None:
        return reflection_refl_unroll_fields(self, n, names)

    def refl_dc_type(self, t: str, what: str, seen: list[str]) -> str:
        return reflection_refl_dc_type(self, t, what, seen)

    def refl_dc_copy(self, v: Val, what: str, seen: list[str], nonnull: bool = False) -> Val:
        return reflection_refl_dc_copy(self, v, what, seen, nonnull)

    def refl_dataclasses(self, name: str, args: list[Node]) -> Val:
        return reflection_refl_dataclasses(self, name, args)

    def copy_prim(self, name: str, args: list[Node]) -> Val:
        return reflection_copy_prim(self, name, args)

    def copy_check(self, ci: ClassInfo, what: str) -> None:
        return reflection_copy_check(self, ci, what)

    def copy_clone(self, o: Val) -> Val:
        return reflection_copy_clone(self, o)

    def copy_fields(self, y: Val, x: Val, memo: Val) -> None:
        return reflection_copy_fields(self, y, x, memo)

    def copy_share(self, o: Val, y: Val, fl: str) -> None:
        return reflection_copy_share(self, o, y, fl)

    def copy_hooks(self, t: str, seen: dict[str, bool]) -> bool:
        return reflection_copy_hooks(self, t, seen)

    def copy_own(self, t: str, deep: bool) -> int:
        return reflection_copy_own(self, t, deep)

    def copy_private(self, name: str) -> None:
        return reflection_copy_private(self, name)

    def enum_view(self, c: str, line: int) -> Node:
        return reflection_enum_view(self, c, line)

    def enum_view_class(self, t: str) -> str:
        return reflection_enum_view_class(self, t)

    def enum_viewed(self, t: str) -> bool:
        return reflection_enum_viewed(self, t)

    def enum_typed(self, t: str) -> bool:
        return reflection_enum_typed(self, t)

    def enum_member(self, n: Node, want: str) -> Val:
        return reflection_enum_member(self, n, want)

    def enum_alias(self, n: Node, want: str) -> Val:
        return reflection_enum_alias(self, n, want)

    def enum_is_static(self, t: str, ms: str) -> int:
        return reflection_enum_is_static(self, t, ms)

    def enum_is(self, args: list[Node]) -> Val:
        return reflection_enum_is(self, args)

    def enum_class_test(self, v: Val, c: str) -> str:
        return reflection_enum_class_test(self, v, c)

    def enum_own(self, v: Val, c: str) -> Val:
        return reflection_enum_own(self, v, c)

    def enum_own_call(self, args: list[Node]) -> Val:
        return reflection_enum_own_call(self, args)

    def enum_missing(self, args: list[Node]) -> Val:
        return reflection_enum_missing(self, args)

    def enum_new(self, args: list[Node]) -> Val:
        return reflection_enum_new(self, args)

    def refl_union_str(self, v: Val, m: str) -> Val:
        return reflection_refl_union_str(self, v, m)

    def refl_name_list(self, c: str) -> list[list[str]]:
        return reflection_refl_name_list(self, c)

    def refl_names_table(self, c: str) -> str:
        return reflection_refl_names_table(self, c)

    def refl_runtime_name(self, a: Node, what: str) -> Val:
        return reflection_refl_runtime_name(self, a, what)

    def refl_find(self, c: str, name: Val) -> str:
        return reflection_refl_find(self, c, name)

    def refl_hasattr(self, args: list[Node]) -> Val:
        return reflection_refl_hasattr(self, args)

    def refl_otext(self, c: str, name: str) -> str:
        return reflection_refl_otext(self, c, name)

    def refl_lookup(self, n: Node) -> RText:
        return reflection_refl_lookup(self, n)

    def refl_lookup_text(self, r: RText, conv: str) -> Val:
        return reflection_refl_lookup_text(self, r, conv)

    def refl_arm_text(self, r: RText, arm: RArm, conv: str) -> Val:
        return reflection_refl_arm_text(self, r, arm, conv)

    def refl_setattr_runtime(self, args: list[Node]) -> Val:
        return reflection_refl_setattr_runtime(self, args)

    def refl_replace_changes(self, obj: Node, d: Val) -> None:
        return reflection_refl_replace_changes(self, obj, d)

    def refl_hasattr_lit(self, o: Val, a: str, known: bool) -> Val:
        return reflection_refl_hasattr_lit(self, o, a, known)

    def refl_prop_in(self, t: str, a: str) -> bool:
        return reflection_refl_prop_in(self, t, a)

    def refl_derived_only(self, x: Node, a: str) -> bool:
        return reflection_refl_derived_only(self, x, a)

    # ---- emission helpers
    def err(self, msg: str, marks: dict[str, str] | None = None) -> None:
        return emission_err(self, msg, marks)

    def err_ends(self, msg: str) -> bool:
        return emission_err_ends(self, msg)

    def save(self) -> Frame:
        return emission_save(self)

    def restore(self, fr: Frame) -> None:
        return emission_restore(self, fr)

    def tmp(self) -> str:
        return emission_tmp(self)

    def label(self) -> str:
        return emission_label(self)


    def add(self, i: Ins) -> None:
        return emission_add(self, i)

    def put(self, i: Ins, k: int) -> None:
        return emission_put(self, i, k)


    def scalar(self, op: str, args: list[Val], flags: str = "") -> str:
        return scalar_ir_scalar(self, op, args, flags)

    def scalar_cast(self, op: str, a: Val, t: str) -> str:
        return scalar_ir_scalar_cast(self, op, a, t)

    def scalar_cmp(self, predicate: str, a: Val, b: Val) -> str:
        return scalar_ir_scalar_cmp(self, predicate, a, b)

    def verify_scalar(self, fn: IFn, b: Blk, i: Ins) -> None:
        return scalar_ir_verify_scalar(self, fn, b, i)

    def mload(self, t: str, p: str, metadata: str = "") -> str:
        return memory_ir_mload(self, t, p, metadata)

    def mstore(self, t: str, v: str, p: str, metadata: str = "") -> None:
        memory_ir_mstore(self, t, v, p, metadata)

    def maddr(self, t: str, p: str, index: str, inbounds: bool = False) -> str:
        return memory_ir_maddr(self, t, p, index, inbounds)

    def verify_memory(self, fn: IFn, b: Blk, i: Ins, slots: bool) -> None:
        return memory_ir_verify_memory(self, fn, b, i, slots)

    def mem_load(self, a: Val) -> Val:
        return emission_mem_load(self, a)

    def mem_store(self, a: Val, v: Val) -> None:
        return emission_mem_store(self, a, v)

    def place(self, l: str) -> None:
        return emission_place(self, l)

    def jump(self, l: str) -> None:
        return emission_jump(self, l)

    def slot(self, i: Ins) -> None:
        return emission_slot(self, i)

    def br(self, l: str) -> None:
        return emission_br(self, l)

    def cbr(self, c: str, a: str, b: str) -> None:
        return emission_cbr(self, c, a, b)

    def switch(self, v: Val, cases: list[str], to: list[str], other: str) -> None:
        return emission_switch(self, v, cases, to, other)

    def ret_(self, v: Val) -> None:
        return emission_ret_(self, v)

    def returned_none(self) -> bool:
        return emission_returned_none(self)

    def unreachable(self) -> None:
        return emission_unreachable(self)

    def incoming(self, ph: Ins, v: str, l: str) -> None:
        return emission_incoming(self, ph, v, l)

    def phi(self, ph: Ins) -> str:
        return emission_phi(self, ph)

    def select(self, c: str, x: Val, y: Val) -> str:
        return emission_select(self, c, x, y)

    def cast(self, v: Val, t: str, kind: str) -> Val:
        return emission_cast(self, v, t, kind)

    def number_casts(self) -> None:
        return emission_number_casts(self)

    def rt(self, name: str, ret: str, args: list[str], x: str = "", t: str = "") -> str:
        return emission_rt(self, name, ret, args, x, t)

    def instantiate(self, fn: IFn) -> None:
        emission_instantiate(self, fn)

    def settle(self, fn: IFn, late: bool) -> None:
        emission_settle(self, fn, late)

    def list_len(self, o: Val) -> str:
        return emission_list_len(self, o)

    def list_get(self, key: str, args: list[Val]) -> str:
        return emission_list_get(self, key, args)

    def list_write(self, key: str, args: list[Val]) -> None:
        emission_list_write(self, key, args)

    def alloc_fixed(self, t: str) -> Val:
        return emission_alloc_fixed(self, t)

    def runtime(self, name: str) -> str:
        return emission_runtime(self, name)

    def hole(self, kind: str) -> Ins:
        return emission_hole(self, kind)

    def decide_hole(self, k: int, t: str, read: bool = True) -> None:
        emission_decide_hole(self, k, t, read)

    def settle_program(self) -> None:
        emission_settle_program(self)

    def reopen(self, fn: IFn) -> None:
        emission_reopen(self, fn)

    def decide_global(self, name: str, t: str) -> None:
        emission_decide_global(self, name, t)

    def decide_value(self, v: Val, t: str) -> None:
        emission_decide_value(self, v, t)

    def checked(self, op: str, a: str, b: str) -> list[str]:
        return emission_checked(self, op, a, b)

    def guard(self, bad: str, msg: str) -> None:
        return emission_guard(self, bad, msg)

    def primitive(self, name: str, vals: list[Val]) -> Val:
        return emission_primitive(self, name, vals)

    def iop(self, op: str, a: str, b: str) -> str:
        return emission_iop(self, op, a, b)

    def notnone(self, v: Val, msg: str) -> None:
        return emission_notnone(self, v, msg)

    def unwrap(self, v: Val, msg: str) -> Val:
        return emission_unwrap(self, v, msg)

    def deref(self, v: Val) -> Val:
        return emission_deref(self, v)

    def reboxes(self, a: str, b: str) -> bool:
        return emission_reboxes(self, a, b)

    def convert_at(self, v: Val, t: str, label: str) -> Val:
        return emission_convert_at(self, v, t, label)

    def converts(self, a: str, b: str) -> bool:
        return emission_converts(self, a, b)

    def boxes(self, a: str, b: str) -> bool:
        return emission_boxes(self, a, b)

    def vtuple_fits(self, a: str, b: str) -> bool:
        return emission_vtuple_fits(self, a, b)

    def convert_in(self, v: Val, t: str, blk: Blk) -> Val:
        return emission_convert_in(self, v, t, blk)

    def sconst(self, s: str) -> str:
        return emission_sconst(self, s)

    def bconst(self, s: str) -> str:
        return emission_bconst(self, s)

    def alloca(self, t: str, name: str) -> str:
        return emission_alloca(self, t, name)

    def to_slot(self, v: Val, keep: bool = False, opaque: bool = False) -> str:
        return conversions_to_slot(self, v, keep, opaque)

    def from_slot(self, s: str, t: str) -> Val:
        return conversions_from_slot(self, s, t)

    def slot_word(self, v: Val) -> Val:
        return conversions_slot_word(self, v)

    def from_word(self, s: str, t: str) -> Val:
        return conversions_from_word(self, s, t)

    def rarg(self, v: Val) -> str:
        return conversions_rarg(self, v)

    def rres(self, r: str, t: str) -> Val:
        return conversions_rres(self, r, t)

    def as_int(self, v: Val) -> Val:
        return conversions_as_int(self, v)

    def index_of(self, v: Val, none: str) -> Val:
        return conversions_index_of(self, v, none)

    def method_index(self, v: Val, dflt: str, none: str) -> Val:
        return conversions_method_index(self, v, dflt, none)

    def as_float(self, v: Val) -> Val:
        return conversions_as_float(self, v)

    def num_cast(self, v: Val, t: str) -> Val:
        return conversions_num_cast(self, v, t)

    def num_cmp(self, op: str, a: Val, b: Val) -> Val:
        return conversions_num_cmp(self, op, a, b)

    def int_ucmp(self, op: str, a: Val, b: Val) -> Val:
        return conversions_int_ucmp(self, op, a, b)

    def ptr_cmp(self, op: str, a: Val, b: Val) -> Val:
        return conversions_ptr_cmp(self, op, a, b)

    def floats(self, v: Val) -> Val:
        return conversions_floats(self, v)

    def ufloats(self, v: Val) -> Val:
        return conversions_ufloats(self, v)

    def is_dc(self, t: str) -> bool:
        return conversions_is_dc(self, t)

    def isnum(self, t: str) -> bool:
        return conversions_isnum(self, t)

    def isref(self, t: str) -> bool:
        return conversions_isref(self, t)

    def coerce(self, v: Val, t: str, what: str='') -> Val:
        return conversions_coerce(self, v, t, what)

    def desc(self, t: str, use: str) -> str:
        return conversions_desc(self, t, use)

    def fset_unboxes(self, et: str) -> bool:
        return conversions_fset_unboxes(self, et)

    def ctype(self, base: str, ts: list[str], canon: bool = True) -> str:
        return declarations_ctype(self, base, ts, canon)

    def none_items(self, t: str) -> str:
        return declarations_none_items(self, t)

    def subst(self, t: str, T: str, K: str, V: str, S: str) -> str:
        return declarations_subst(self, t, T, K, V, S)

    def typeof(self, n: Node) -> str:
        return declarations_typeof(self, n)

    def ann(self, n: Node) -> str:
        return declarations_ann(self, n)

    def bound_annotation(self, n: Node, bindings: dict[str, str], cls: str, head: bool = False) -> Node:
        return declarations_bound_annotation(self, n, bindings, cls, head)

    def lexical_ann(self, n: Node, f: FnInfo) -> str:
        return declarations_lexical_ann(self, n, f)

    def ann_base(self, b: Node) -> str:
        return declarations_ann_base(self, b)

    def ann_none(self, n: Node, seen: list[str]) -> bool:
        return declarations_ann_none(self, n, seen)

    def ann_items(self, xs: list[Node]) -> list[str]:
        return declarations_ann_items(self, xs)

    def literal_ann(self, items: list[Node], line: int) -> str:
        return declarations_literal_ann(self, items, line)

    def unpack_ann(self, n: Node) -> str:
        return declarations_unpack_ann(self, n)

    def tvar(self, s: str) -> str:
        return declarations_tvar(self, s)

    def self_type(self) -> str:
        return declarations_self_type(self)

    def pathlike(self, n: Node) -> bool:
        return declarations_pathlike(self, n)

    def imported_ref(self, n: Node) -> str:
        return declarations_imported_ref(self, n)

    def union_members(self, n: Node, out: list[Node]) -> list[Node]:
        return declarations_union_members(self, n, out)

    def class_family(self, ts: list[str]) -> str:
        return declarations_class_family(self, ts)

    def has_path(self, n: Node) -> bool:
        return declarations_has_path(self, n)

    def path_union(self, ms: list[Node]) -> str:
        return declarations_path_union(self, ms)

    def typevar_def(self, st: Node) -> bool:
        return declarations_typevar_def(self, st)

    def bound_problem(self, x: Node) -> str:
        return program_bound_problem(self, x)

    def tv_names(self, e: Node) -> str:
        return program_tv_names(self, e)

    def tv_problem(self, e: Node, ctx: int) -> str:
        return program_tv_problem(self, e, ctx)

    def tv_items(self, xs: list[Node], ctx: int, tup: bool) -> str:
        return program_tv_items(self, xs, ctx, tup)

    def typevar_in(self, anns: list[Node], skip: list[str]) -> str:
        return declarations_typevar_in(self, anns, skip)

    def any_in(self, anns: list[Node]) -> bool:
        return declarations_any_in(self, anns)

    def any_variables(self, n: Node, classbody: bool, local: bool = False) -> None:
        declarations_any_variables(self, n, classbody, local)

    def class_tvars(self, cls: str) -> list[str]:
        return declarations_class_tvars(self, cls)

    def class_params(self, st: Node) -> str:
        return declarations_class_params(self, st)

    def alias_value(self, name: str) -> Node:
        return declarations_alias_value(self, name)

    def sentinel_param(self, p: Node) -> bool:
        return declarations_sentinel_param(self, p)

    def alias_params(self, name: str) -> list[str]:
        return declarations_alias_params(self, name)

    def alias_whole(self, name: str) -> Node:
        return declarations_alias_whole(self, name)

    def alias_problem(self, e: Node) -> str:
        return declarations_alias_problem(self, e)

    def alias_args(self, name: str, n: int) -> str:
        return declarations_alias_args(self, name, n)

    def alias_arity(self, name: str, tps: list[str], n: int) -> str:
        return declarations_alias_arity(self, name, tps, n)

    def alias_tvars(self, a: Node, out: list[str], seen: list[str]) -> None:
        return declarations_alias_tvars(self, a, out, seen)

    def alias_variadic(self, name: str) -> bool:
        return declarations_alias_variadic(self, name)

    def alias_kept(self, name: str) -> bool:
        return declarations_alias_kept(self, name)

    def newtype_name(self, name: str) -> bool:
        return declarations_newtype_name(self, name)

    def ann_reads(self, e: Node) -> None:
        return declarations_ann_reads(self, e)

    def def_ann_reads(self, d: Node) -> None:
        return declarations_def_ann_reads(self, d)

    def unalias(self, a: Node, seen: list[str]) -> Node:
        return declarations_unalias(self, a, seen)

    def rec_type(self, t: str) -> str:
        return declarations_rec_type(self, t)

    def rec_fold(self, t: str) -> str:
        return declarations_rec_fold(self, t)

    def recursive_aliases(self) -> None:
        return declarations_recursive_aliases(self)

    def rec_edge(self, n: Node, name: str, tps: list[str]) -> bool:
        return declarations_rec_edge(self, n, name, tps)

    def rec_generic(self, name: str) -> bool:
        return declarations_rec_generic(self, name)

    def rec_instance(self, name: str, xs: list[Node]) -> str:
        return declarations_rec_instance(self, name, xs)

    def rec_members(self, name: str, tps: list[str], args: list[str]) -> list[str]:
        return declarations_rec_members(self, name, tps, args)

    def rec_named(self, name: str, members: list[str]) -> str:
        return declarations_rec_named(self, name, members)

    def rec_names(self, n: Node, names: list[str]) -> bool:
        return declarations_rec_names(self, n, names)

    def subst_ann(self, n: Node, tps: list[str], args: list[Node]) -> Node:
        return declarations_subst_ann(self, n, tps, args)

    def alias_ann(self, n: Node) -> str:
        return declarations_alias_ann(self, n)

    def unalias_all(self, n: Node) -> None:
        return declarations_unalias_all(self, n)

    def ann_problem(self, n: Node, ret: bool) -> str:
        return declarations_ann_problem(self, n, ret)

    def vtype(self, n: Node) -> str:
        return declarations_vtype(self, n)

    def typing_attr(self, n: Node) -> str:
        return declarations_typing_attr(self, n)

    def typing_ref(self, n: Node) -> str:
        return declarations_typing_ref(self, n)

    def seq_ann(self, a: Node) -> bool:
        return declarations_seq_ann(self, a)

    def seq_default(self, p: Node, d: Node) -> bool:
        return declarations_seq_default(self, p, d)

    def typing_forms(self, m: Mod, body: list[Node], cls: bool, attrs: bool = False, top: bool = False, cname: str = "") -> list[Node]:
        return declarations_typing_forms(self, m, body, cls, attrs, top, cname)

    def stub(self, m: Mod, st: Node) -> bool:
        return declarations_stub(self, m, st)

    def typing_name(self, s: str) -> str:
        return declarations_typing_name(self, s)

    def opt(self, t: str, x: Node) -> str:
        return declarations_opt(self, t, x)

    def optional(self, t: str) -> str:
        return declarations_optional(self, t)

    def join(self, a: str, b: str) -> str:
        return declarations_join(self, a, b)

    def class_join(self, a: str, b: str, want: str) -> str:
        return declarations_class_join(self, a, b, want)

    def wider(self, a: str, b: str) -> str:
        return declarations_wider(self, a, b)

    def boxwider(self, a: str, b: str) -> str:
        return declarations_boxwider(self, a, b)

    def boxto(self, v: Val, t: str) -> Val:
        return declarations_boxto(self, v, t)

    def widens(self, a: str, b: str) -> bool:
        return declarations_widens(self, a, b)

    def widens_items(self, a: str, b: str) -> bool:
        return declarations_widens_items(self, a, b)

    def declare_fn(self, d: Node, cls: str, inherited: bool=False) -> FnInfo:
        return declarations_declare_fn(self, d, cls, inherited)

    def iter_ann(self, n: Node) -> str:
        return declarations_iter_ann(self, n)

    def tv_plan(self, f: FnInfo, ps: list[Node], ret: Node, tvs: list[str]) -> None:
        declarations_tv_plan(self, f, ps, ret, tvs)

    def tv_bound(self, f: FnInfo, ts: list[str]) -> str:
        return declarations_tv_bound(self, f, ts)

    def tv_self(self, f: FnInfo, ts: list[str]) -> str:
        return declarations_tv_self(self, f, ts)

    def tv_through(self, c: str, g: str, k: int) -> str:
        return declarations_tv_through(self, c, g, k)

    def iter_item(self, n: Node) -> Node | None:
        return declarations_iter_item(self, n)

    def exc_attr(self, ci: ClassInfo, name: str) -> None:
        return declarations_exc_attr(self, ci, name)

    def bad_class(self, ci: ClassInfo, why: str) -> None:
        return declarations_bad_class(self, ci, why)

    def shadowed(self, ci: ClassInfo, name: str) -> bool:
        return declarations_shadowed(self, ci, name)

    def init_after(self, ci: ClassInfo, name: str) -> bool:
        return declarations_init_after(self, ci, name)

    def add_field(self, ci: ClassInfo, name: str, t: str) -> None:
        return declarations_add_field(self, ci, name, t)

    def declare_fields(self, ci: ClassInfo) -> None:
        return declarations_declare_fields(self, ci)

    def class_fields(self, ci: ClassInfo) -> None:
        return declarations_class_fields(self, ci)

    def nt_class(self, ci: ClassInfo) -> None:
        return declarations_nt_class(self, ci)

    def generic_base(self, n: Node) -> list[str]:
        return declarations_generic_base(self, n)

    def nt_base(self, n: Node) -> bool:
        return declarations_nt_base(self, n)

    def nt_fields(self, c: str) -> list[str]:
        return declarations_nt_fields(self, c)

    def nt_defaults(self, c: str) -> Val:
        return declarations_nt_defaults(self, c)

    def nt_dflt_display(self, c: str) -> Node:
        return declarations_nt_dflt_display(self, c)

    def nt_dflt_type(self, c: str) -> str:
        return declarations_nt_dflt_type(self, c)

    def frozen(self, t: str, name: str) -> None:
        return declarations_frozen(self, t, name)

    def frozen_store(self, o: Val, name: str, delete: bool=False) -> bool:
        return declarations_frozen_store(self, o, name, delete)

    def dc_field(self, ci: ClassInfo, st: Node) -> None:
        return declarations_dc_field(self, ci, st)

    def dc_fields(self, ci: ClassInfo) -> list[str]:
        return declarations_dc_fields(self, ci)

    def dc_factory(self, ci: ClassInfo, fl: str) -> None:
        return declarations_dc_factory(self, ci, fl)

    def is_prop(self, t: str, name: str) -> bool:
        return declarations_is_prop(self, t, name)

    def prop_store(self, o: Val, name: str, v: Val | None) -> None:
        return declarations_prop_store(self, o, name, v)

    def synth(self, ci: ClassInfo, name: str, ret: str, body: list[Node]) -> None:
        return declarations_synth(self, ci, name, ret, body)

    def dc_methods(self, ci: ClassInfo) -> None:
        return declarations_dc_methods(self, ci)

    def guess_varargs(self, init: FnInfo, args: list[Node], f: FnInfo) -> list[str]:
        return declarations_guess_varargs(self, init, args, f)

    def scan_fields(self, ci: ClassInfo, f: FnInfo, body: list[Node], known: dict[str, bool]) -> None:
        return declarations_scan_fields(self, ci, f, body, known)

    def scan_target(self, ci: ClassInfo, f: FnInfo, x: Node, t: str) -> None:
        return declarations_scan_target(self, ci, f, x, t)

    def target_types(self, f: FnInfo, x: Node, v: Node | None, t: str, out: list[Node], types: list[str]) -> None:
        return declarations_target_types(self, f, x, v, t, out, types)

    def guess_args(self, init: FnInfo, args: list[Node], f: FnInfo) -> list[str]:
        return declarations_guess_args(self, init, args, f)

    def guess(self, e: Node, f: FnInfo) -> str:
        t = declarations_guess(self, e, f)
        return "" if FIELDVAR in t else t  # (a field whose type no store has decided yet: unknown here)

    def guess_iter(self, a: Node, f: FnInfo) -> str:
        return declarations_guess_iter(self, a, f)

    def class_reads(self, e: Node, f: FnInfo, t: str) -> bool:
        return declarations_class_reads(self, e, f, t)

    def field(self, o: Val, name: str, store: bool=False) -> Val:
        return declarations_field(self, o, name, store)

    def field_root(self, ci: ClassInfo, name: str) -> ClassInfo:
        return declarations_field_root(self, ci, name)

    def refine_field(self, ci: ClassInfo, name: str, t: str) -> None:
        return declarations_refine_field(self, ci, name, t)

    def holds_union(self, t: str, seen: list[str]) -> bool:
        return declarations_holds_union(self, t, seen)

    def none_field(self, cls: str, name: str, cmp: bool) -> str:
        return declarations_none_field(self, cls, name, cmp)

    def field_fill(self, root: ClassInfo, name: str) -> str:
        return declarations_field_fill(self, root, name)

    def field_guess(self, root: ClassInfo, name: str) -> str:
        return declarations_field_guess(self, root, name)

    def field_modfill(self, root: ClassInfo, name: str) -> str:
        return declarations_field_modfill(self, root, name)

    def field_early(self, root: ClassInfo, name: str) -> str:
        return declarations_field_early(self, root, name)

    def field_type(self, c: str, name: str) -> str:
        return declarations_field_type(self, c, name)

    def set_elsewhere(self, root: ClassInfo, name: str) -> bool:
        return declarations_set_elsewhere(self, root, name)

    def none_field_store(self, o: Val, name: str, v: Val) -> None:
        return declarations_none_field_store(self, o, name, v)

    def deferred_field_store(self, o: Val, name: str, v: Val) -> None:
        return declarations_deferred_field_store(self, o, name, v)

    def deferred_field(self, cls: str, name: str) -> None:
        return declarations_deferred_field(self, cls, name)

    def late_fields(self, ci: ClassInfo) -> None:
        return declarations_late_fields(self, ci)

    def late_absent(self, ci: ClassInfo, name: str) -> bool:
        return declarations_late_absent(self, ci, name)

    def late_store(self, ci: ClassInfo, name: str) -> None:
        return declarations_late_store(self, ci, name)

    def late_state(self, ci: ClassInfo, name: str, state: str) -> None:
        return declarations_late_state(self, ci, name, state)

    def hole_field(self, x: Node) -> str:
        return declarations_hole_field(self, x)

    def hole_early(self, cls: str, name: str) -> None:
        return declarations_hole_early(self, cls, name)

    def field_lookahead(self, cls: str, name: str) -> None:
        return declarations_field_lookahead(self, cls, name)

    def field_fills(self, body: list[Node], name: str, out: list[Node]) -> bool:
        return declarations_field_fills(self, body, name, out)

    def set_fkk(self, key: str, toks: str) -> None:
        return declarations_set_fkk(self, key, toks)

    def field_empty(self, x: Node, val: Node) -> Val:
        return declarations_field_empty(self, x, val)

    def refine_field_hole(self, c: str, name: str, t: str) -> None:
        return declarations_refine_field_hole(self, c, name, t)

    def field_hole_fill(self, x: Node, m: str, args: list[Node]) -> Val:
        return declarations_field_hole_fill(self, x, m, args)

    def field_hole_store(self, t: Node, v: Val) -> None:
        return declarations_field_hole_store(self, t, v)

    def fgep(self, o: Val, i: int) -> str:
        return declarations_fgep(self, o, i)

    def fn_attr_read(self, o: Val, name: str) -> None:
        return declarations_fn_attr_read(self, o, name)

    def callback_source(self, ci: ClassInfo, field: str) -> tuple[str, str]:
        return declarations_callback_source(self, ci, field)

    def class_override(self, ci: ClassInfo, name: str) -> bool:
        return declarations_class_override(self, ci, name)

    def glue_field(self, o: Val, name: str) -> None:
        return declarations_glue_field(self, o, name)

    def getfield(self, o: Val, p: Val, name: str, plain: bool = False) -> Val:
        return declarations_getfield(self, o, p, name, plain)

    def setfield(self, o: Val, p: Val, name: str, v: Val) -> None:
        return declarations_setfield(self, o, p, name, v)

    def setfield_store(self, o: Val, p: Val, name: str, v: Val) -> None:
        return declarations_setfield_store(self, o, p, name, v)

    def global_var(self, g: str, ty: str) -> None:
        return variables_global_var(self, g, ty)

    def is_global(self, name: str) -> bool:
        return variables_is_global(self, name)

    def unbound_local(self, name: str) -> bool:
        return variables_unbound_local(self, name)

    def read_ahead(self, name: str) -> None:
        return variables_read_ahead(self, name)

    def class_ahead(self, name: str) -> None:
        return variables_class_ahead(self, name)

    def no_type(self, name: str) -> None:
        return variables_no_type(self, name)

    def load_name(self, name: str, star: bool = False) -> Val:
        return variables_load_name(self, name, star)

    def applies(self, st: Node, top: bool, loc: dict[str, bool]) -> bool:
        return variables_applies(self, st, top, loc)

    def scope_names(self) -> dict[str, bool]:
        return variables_scope_names(self)

    def decorate(self, n: Node) -> Val:
        return variables_decorate(self, n)

    def fn_names(self, t: str) -> list[str]:
        return variables_fn_names(self, t)

    def lib_fn(self, e: Node, qual: str) -> bool:
        return variables_lib_fn(self, e, qual)

    def wrap_names(self, v: Val, args: list[Node], vals: list[Val], what: str) -> None:
        return variables_wrap_names(self, v, args, vals, what)

    def deco_callee(self, x: Node, mod: str) -> Node:
        return variables_deco_callee(self, x, mod)

    def cellvars(self, f: FnInfo, body: list[Node], late: bool = True) -> list[str]:
        return variables_cellvars(self, f, body, late)

    def genexp_cells(self, f: FnInfo, body: list[Node]) -> list[str]:
        return variables_genexp_cells(self, f, body)

    def genexp_late(self, f: FnInfo, body: list[Node]) -> list[str]:
        return variables_genexp_late(self, f, body)

    def qualname(self, f: FnInfo) -> str:
        return variables_qualname(self, f)

    def closure(self, n: Node) -> Val:
        return variables_closure(self, n)

    def new_closure(self, n: Node, key: str) -> Closure:
        return variables_new_closure(self, n, key)

    def fn_value(self, name: str) -> Val:
        return variables_fn_value(self, name)

    def none_read(self, name: str) -> str:
        return variables_none_read(self, name)

    def none_resolve(self, name: str, t: str) -> None:
        variables_none_resolve(self, name, t)

    def none_extend(self, name: str) -> None:
        return variables_none_extend(self, name)

    def none_container(self, e: Node) -> Val:
        return containers_none_container(self, e)

    def usplit(self, name: str, vals: list[Val], i: int, want: str) -> Val:
        return union_arithmetic_usplit(self, name, vals, i, want)

    def uorders(self, a: str, b: str) -> bool:
        return union_arithmetic_uorders(self, a, b)

    def unequal_types(self, a: str, b: str) -> bool:
        return union_arithmetic_unequal_types(self, a, b)

    def ucmp(self, op: str, a: Val, b: Val, nonnull: bool = False) -> Val:
        return union_arithmetic_ucmp(self, op, a, b, nonnull)

    def ucontains(self, op: str, a: Val, b: Val) -> Val:
        return union_arithmetic_ucontains(self, op, a, b)

    def uorder(self, op: str, a: Val, b: Val, top: bool = True) -> Val:
        return union_arithmetic_uorder(self, op, a, b, top)

    def uvalue_orders(self, a: str, b: str) -> bool:
        return union_arithmetic_uvalue_orders(self, a, b)

    def uidentity(self, a: str, b: str) -> bool:
        return union_arithmetic_uidentity(self, a, b)

    def join_hint(self, t: str, vt: str) -> bool:
        return unions_join_hint(self, t, vt)

    def join_spent(self, t: str, vt: str) -> str:
        return unions_join_spent(self, t, vt)

    def protocol_base(self, n: Node) -> bool:
        return interfaces_protocol_base(self, n)

    def protocol_class(self, name: str, c: Node, tvs: list[str], mod: str) -> None:
        interfaces_protocol_class(self, name, c, tvs, mod)

    def protocol_params(self, n: Node) -> list[str]:
        return interfaces_protocol_params(self, n)

    def protocol_problem(self, name: str, c: Node, tvs: list[str]) -> str:
        return interfaces_protocol_problem(self, name, c, tvs)

    def iface_spec(self, c: str, a: Node) -> str:
        return interfaces_iface_spec(self, c, a)

    def iface_ann(self, a: Node) -> Node:
        return interfaces_iface_ann(self, a)

    def iter_field_ann(self, a: Node) -> bool:
        return interfaces_iter_field_ann(self, a)

    def iter_field_class(self, st: Node) -> None:
        interfaces_iter_field_class(self, st)

    def iface_of(self, c: str, ts: list[str]) -> str:
        return interfaces_iface_of(self, c, ts)

    def iface_make(self, name: str, origin: str, node: Node) -> None:
        interfaces_iface_make(self, name, origin, node)

    def iface_respec(self) -> None:
        interfaces_iface_respec(self)

    def iface_use(self, f: FnInfo, args: list[Node]) -> None:
        interfaces_iface_use(self, f, args)

    def iface_early(self, t: str, name: str) -> None:
        interfaces_iface_early(self, t, name)

    def iface_inert(self, a: Node, glob: bool) -> bool:
        return interfaces_iface_inert(self, a, glob)

    def iface_widens(self, body: list[Node], name: str, t: str, vt: str) -> bool:
        return interfaces_iface_widens(self, body, name, t, vt)

    def iface_item(self, t: str) -> str:
        return interfaces_iface_item(self, t)

    def iter_join(self, a: str, b: str) -> str:
        return interfaces_iter_join(self, a, b)

    def is_iface(self, t: str) -> bool:
        return interfaces_is_iface(self, t)

    def iface_call(self, args: list[Node]) -> Val:
        return interfaces_iface_call(self, args)

    def iface_obj(self, v: Val) -> Val:
        return interfaces_iface_obj(self, v)

    def iface_reflect(self, t: str, what: str) -> None:
        interfaces_iface_reflect(self, t, what)

    def iface_impl(self, t: str) -> str:
        return interfaces_iface_impl(self, t)

    def iface_kwcall(self, f: FnInfo, args: list[Node]) -> None:
        interfaces_iface_kwcall(self, f, args)

    def iface_signature(self, tab: ITab, k: int, m: FnInfo) -> str:
        return interfaces_iface_signature(self, tab, k, m)

    def to_iface(self, v: Val, t: str) -> Val:
        return interfaces_to_iface(self, v, t)

    def iface_box(self, tab: str, obj: str, t: str) -> Val:
        return interfaces_iface_box(self, tab, obj, t)

    def iface_table(self, impl: str, t: str) -> str:
        return interfaces_iface_table(self, impl, t)

    def iface_finish(self) -> bool:
        return interfaces_iface_finish(self)

    def iface_tables(self) -> None:
        interfaces_iface_tables(self)

    def iface_adapter(self, tab: ITab, k: int) -> str:
        return interfaces_iface_adapter(self, tab, k)

    def iface_cmp(self, op: str, a: Val, b: Val) -> Val:
        return interfaces_iface_cmp(self, op, a, b)

    def iface_op(self, v: Val, key: str, args: list[str], ret: str, e: Node, show: str, vals: list[Val]) -> Val:
        return interfaces_iface_op(self, v, key, args, ret, e, show, vals)

    def iface_apply(self, v: Val, key: str, args: list[str], ret: str, e: Node, show: str, vals: list[Val], none: str, a: Val, b: Val) -> Val:
        return interfaces_iface_apply(self, v, key, args, ret, e, show, vals, none, a, b)

    def iface_none(self, none: str, a: Val, b: Val) -> Val:
        return interfaces_iface_none(self, none, a, b)

    def iface_eq(self, op: str, a: Val, b: Val) -> Val:
        return interfaces_iface_eq(self, op, a, b)

    def iface_hash(self, v: Val) -> Val:
        return interfaces_iface_hash(self, v)

    def iface_member(self, op: str, a: Val, b: Val) -> Val:
        return interfaces_iface_member(self, op, a, b)

    def iface_format(self, v: Val, sv: Val) -> Val:
        return interfaces_iface_format(self, v, sv)

    def iface_classes(self, c: Node) -> list[str]:
        return interfaces_iface_classes(self, c)

    def iface_held(self, t: str) -> bool:
        return interfaces_iface_held(self, t)

    def iface_isinst(self, v: Val, c: Node) -> Val:
        return interfaces_iface_isinst(self, v, c)

    def iface_narrow(self, c: Node) -> str:
        return interfaces_iface_narrow(self, c)

    def iface_narrowed(self, v: Val, nt: str) -> Val:
        return interfaces_iface_narrowed(self, v, nt)

    def joinable(self, t: str) -> bool:
        return unions_joinable(self, t)

    def join_type(self, a: str, b: str) -> str:
        return unions_join_type(self, a, b)

    def stable(self, s: str) -> str:
        return unions_stable(self, s)

    def fnkey(self, f: FnInfo) -> str:
        return unions_fnkey(self, f)

    def field_key(self, ci: ClassInfo, name: str) -> str:
        return unions_field_key(self, ci, name)

    def local_hint(self, name: str) -> str:
        return unions_local_hint(self, name)

    def hint(self, key: str, default: str = "") -> str:
        return unions_hint(self, key, default)

    def is_declined(self, attempt: str) -> bool:
        return unions_is_declined(self, attempt)

    def is_wanted(self, attempt: str) -> bool:
        return unions_is_wanted(self, attempt)

    def last_pass(self) -> bool:
        return unions_last_pass(self)

    def fact_read(self, fact: str) -> None:
        unions_fact_read(self, fact)

    def hint_has(self, key: str) -> bool:
        return unions_hint_has(self, key)

    def hint_scan(self, prefix: str) -> list[str]:
        return unions_hint_scan(self, prefix)

    def hint_mark(self, prefix: str) -> None:
        unions_hint_mark(self, prefix)

    def hint_first(self, key: str) -> int:
        return unions_hint_first(self, key)

    def hint_log(self, key: str) -> None:
        unions_hint_log(self, key)

    def join_span(self, f: FnInfo, start: Tried) -> None:
        unions_join_span(self, f, start)

    def join_at(self, kind: str, name: str, t: str) -> list[str]:
        return unions_join_at(self, kind, name, t)

    def none_global(self, name: str) -> str:
        return variables_none_global(self, name)

    def none_global_resolve(self, name: str, t: str) -> None:
        variables_none_global_resolve(self, name, t)

    def none_arms(self, name: str) -> str:
        return variables_none_arms(self, name)

    def global_setters(self, name: str) -> list[FnInfo]:
        return variables_global_setters(self, name)

    def none_global_store(self, name: str, v: Val) -> str:
        return variables_none_global_store(self, name, v)

    def none_type(self, name: str) -> str:
        return variables_none_type(self, name)

    def none_values(self, st: Node, name: str, out: list[Node]) -> None:
        return variables_none_values(self, st, name, out)

    def read(self, n: Node, want: str = "") -> Val:
        return variables_read(self, n, want)

    def modchk(self, n: Node) -> None:
        return variables_modchk(self, n)

    def imp_flag(self, x: str, glob: bool) -> str:
        return variables_imp_flag(self, x, glob)

    def ended_flag(self, mod: str) -> str:
        return variables_ended_flag(self, mod)

    def foreign(self, name: str) -> bool:
        return variables_foreign(self, name)

    def unbound(self, name: str, imp: bool=False) -> str:
        return variables_unbound(self, name, imp)

    def qtype(self, name: str) -> str:
        return variables_qtype(self, name)

    def rtype(self, name: str) -> str:
        return variables_rtype(self, name)

    def globread(self, name: str) -> bool:
        return variables_globread(self, name)

    def where_def(self, name: str) -> str:
        return variables_where_def(self, name)

    def gtype(self, name: str) -> str:
        return variables_gtype(self, name)

    def ahead(self, name: str) -> str:
        return variables_ahead(self, name)

    def unpacked(self, st: Node, name: str) -> str:
        return variables_unpacked(self, st, name)

    def twin(self, x: str, y: str) -> None:
        return variables_twin(self, x, y)

    def twins(self, x: str) -> list[str]:
        return variables_twins(self, x)

    def calls_open(self, n: Node, seen: dict[str, bool]) -> bool:
        return variables_calls_open(self, n, seen)

    def modframe(self, mod: str, line: int) -> Frame:
        return variables_modframe(self, mod, line)

    def modtype(self, e: Node, mod: str) -> str:
        return variables_modtype(self, e, mod)

    def early(self, name: str) -> str:
        return variables_early(self, name)

    def unready(self, n: Node, mod: str, seen: dict[str, bool]) -> bool:
        return variables_unready(self, n, mod, seen)

    def decides(self, f: FnInfo, names: list[str]) -> bool:
        return variables_decides(self, f, names)

    def sets(self, f: FnInfo, names: list[str]) -> bool:
        return variables_sets(self, f, names)

    def first_binding(self, body: list[Node], name: str) -> Node | None:
        return variables_first_binding(self, body, name)

    def only_empties(self, body: list[Node], name: str) -> bool:
        return variables_only_empties(self, body, name)

    def live_blocks(self, st: Node) -> list[Node]:
        return variables_live_blocks(self, st)

    def static_now(self, n: Node) -> int:
        return variables_static_now(self, n)

    def static_whole(self, n: Node, line: int) -> int:
        return variables_static_whole(self, n, line)

    def none_ends(self) -> None:
        return variables_none_ends(self)

    def type_reads(self, n: Node) -> None:
        return variables_type_reads(self, n)

    def empty_of(self, e: Node) -> str:
        return variables_empty_of(self, e)

    def empty(self, kind: str, name: str) -> Val:
        return variables_empty(self, kind, name)

    def refine(self, name: str, t: str, glob: bool=False) -> None:
        return variables_refine(self, name, t, glob)

    def lookahead(self, name: str, ahead: bool=False) -> str:
        return variables_lookahead(self, name, ahead)

    def unfilled(self, name: str) -> bool:
        return variables_unfilled(self, name)

    def never_filled(self, name: str, unfilled: bool) -> bool:
        return variables_never_filled(self, name, unfilled)

    def fill_receiver(self, r: Node, name: str) -> bool:
        return variables_fill_receiver(self, r, name)

    def retval(self, e: Node, want: str) -> Val:
        return variables_retval(self, e, want)

    def adopt(self, t: str) -> None:
        return variables_adopt(self, t)

    def typed_empty(self, v: Val, want: str, f: FnInfo) -> Val:
        return variables_typed_empty(self, v, want, f)

    def qchain(self, f: FnInfo) -> list[FnInfo]:
        return variables_qchain(self, f)

    def fills(self, body: list[Node], name: str, found: list[Node]) -> bool:
        return variables_fills(self, body, name, found)

    def fill_calls(self, n: Node, name: str, found: list[Node]) -> None:
        return variables_fill_calls(self, n, name, found)

    def item_fills(self, body: list[Node], name: str, kind: str, found: list[Node]) -> bool:
        return variables_item_fills(self, body, name, kind, found)

    def item_fill_calls(self, n: Node, name: str, kind: str, found: list[Node]) -> None:
        return variables_item_fill_calls(self, n, name, kind, found)

    def lookahead_items(self, body: list[Node], names: list[str], key: Node, kind: str, ahead: bool) -> str:
        return variables_lookahead_items(self, body, names, key, kind, ahead)

    def tuple_hole(self, t0: Node, i: int, e: Node) -> bool:
        return variables_tuple_hole(self, t0, i, e)

    def empty_default_typed(self, f: Node, args: list[Node], want: str) -> bool:
        return variables_empty_default_typed(self, f, args, want)

    def empty_fill_type(self, name: str, kind: str) -> str:
        return variables_empty_fill_type(self, name, kind)

    def none_field_empty(self, x: Node, kind: str) -> str:
        return variables_none_field_empty(self, x, kind)

    def items_remedy(self, target: Node, container: str, vt: str) -> bool:
        return variables_items_remedy(self, target, container, vt)

    def own_binding(self, name: str, extend: bool = False) -> bool:
        return variables_own_binding(self, name, extend)

    def items_kept(self, name: str) -> bool:
        return variables_items_kept(self, name)

    def items_join(self, n: Node) -> str:
        return variables_items_join(self, n)

    def own_field_stores(self, field: str) -> bool:
        return variables_own_field_stores(self, field)

    def field_default_typed(self, c: str, x: Node, args: list[Node]) -> bool:
        return declarations_field_default_typed(self, c, x, args)

    def typed_now(self, e: Node, own: str='') -> bool:
        return variables_typed_now(self, e, own)

    def dry(self, e: Node, want: str='') -> str:
        return variables_dry(self, e, want)

    def cell_recheck(self, v: Val, nt: str, name: str, attr: str) -> Val:
        return variables_cell_recheck(self, v, nt, name, attr)

    def cell_stale(self, n: Node, name: str) -> Val:
        return variables_cell_stale(self, n, name)

    def stale_testable(self, t: str, nt: str) -> bool:
        return variables_stale_testable(self, t, nt)

    def fill(self, n: Node, m: str, args: list[Node], want: str='') -> Val:
        return variables_fill(self, n, m, args, want)

    def default_want(self, r: Node, m: str, args: list[Node], vt: str) -> str:
        return variables_default_want(self, r, m, args, vt)

    def new_global(self, name: str, t: str) -> None:
        return variables_new_global(self, name, t)

    def declare(self, name: str, t: str) -> None:
        return variables_declare(self, name, t)

    def store_name(self, name: str, v: Val, retype: bool = False) -> None:
        return variables_store_name(self, name, v, retype)

    def assigned_to(self, v: Val, t: str, name: str) -> str:
        return variables_assigned_to(self, v, t, name)

    def target_type(self, n: Node, base: bool=False) -> str:
        return variables_target_type(self, n, base)

    def assign(self, t: Node, v: Val, more: bool = False) -> None:
        return variables_assign(self, t, v, more)

    def ustore(self, o: Val, t: Node, v: Val) -> None:
        return variables_ustore(self, o, t, v)

    def slice_target(self, t: Node, bnd: list[str], nosub: str, raw: list[str] | None = None, values: list[Val] | None = None, written: list[Val] | None = None) -> Val:
        return variables_slice_target(self, t, bnd, nosub, raw, values, written)

    def slice_check(self, step: str) -> None:
        return variables_slice_check(self, step)

    def slice_store(self, o: Val, bnd: list[str], v: Val) -> None:
        return variables_slice_store(self, o, bnd, v)

    def slice_change(self, o: Val, bnd: list[str], written: list[Val], v: Val | None) -> None:
        return variables_slice_change(self, o, bnd, written, v)

    def slice_assign(self, t: Node, g: Node) -> None:
        return variables_slice_assign(self, t, g)
    def star_assign(self, t: Node, v: Val) -> None:
        return variables_star_assign(self, t, v)

    def walrus(self, n: Node, want: str) -> Val:
        return variables_walrus(self, n, want)
    def unpack_next(self, t: Node, it: Val) -> None:
        return variables_unpack_next(self, t, it)

    def list_slot(self, o: Val, i: str) -> str:
        return variables_list_slot(self, o, i)

    def enter(self, f: FnInfo, body: list[Node]) -> None:
        return functions_enter(self, f, body)

    def materialize(self, f: FnInfo) -> None:
        return functions_materialize(self, f)

    def function(self, f: FnInfo, body: list[Node]) -> None:
        return functions_function(self, f, body)

    def numeric_proof(self, f: FnInfo, body: list[Node]) -> None:
        functions_numeric_proof(self, f, body)

    def function_body(self, f: FnInfo, body: list[Node]) -> None:
        return functions_function_body(self, f, body)

    def builtin_catch(self, b: str) -> str:
        return generators_builtin_catch(self, b)

    def gen_ann_ret(self, n: Node, infer: bool = False) -> list[str]:
        return generators_gen_ann_ret(self, n, infer)

    def gen_begin(self, f: FnInfo) -> None:
        return generators_gen_begin(self, f)

    def async_for(self, n: Node, hide: list[str] | None = None) -> None:
        return coroutines_async_for(self, n, hide)

    def agen_call(self, n: Node, v: Val) -> Val:
        return coroutines_agen_call(self, n, v)

    def agen_callee(self, c: Node) -> bool:
        return coroutines_agen_callee(self, c)

    def agen_declare(self, f: FnInfo, d: Node) -> str:
        return coroutines_agen_declare(self, f, d)

    def agen_for(self, n: Node, h: Val, hide: list[str] | None) -> None:
        return coroutines_agen_for(self, n, h, hide)

    def agen_genexp(self, n: Node) -> Val:
        return coroutines_agen_genexp(self, n)

    def agen_type(self, y: str) -> str:
        return coroutines_agen_type(self, y)

    def async_with(self, n: Node) -> None:
        return coroutines_async_with(self, n)

    def await_dead(self, want: str) -> Val:
        return coroutines_await_dead(self, want)

    def await_handle(self, h: Val, r: str, callee: FnInfo | None) -> Val:
        return coroutines_await_handle(self, h, r, callee)

    def await_object(self, v: Val, want: str, kind: str = "") -> Val:
        return coroutines_await_object(self, v, want, kind)

    def await_value(self, n: Node, want: str) -> Val:
        return coroutines_await_value(self, n, want)

    def coro_declare(self, f: FnInfo, d: Node) -> str:
        return coroutines_coro_declare(self, f, d)

    def coro_method(self, o: Val, m: str, args: list[Node]) -> Val:
        return coroutines_coro_method(self, o, m, args)

    def coro_prim(self, name: str, args: list[Node]) -> Val:
        return coroutines_coro_prim(self, name, args)

    def coro_returned(self, h: Val, r: str, keep: bool = False) -> Val:
        return coroutines_coro_returned(self, h, r, keep)

    def coro_settle(self, f: FnInfo) -> None:
        return coroutines_coro_settle(self, f)

    def coro_stop(self, o: Val, r: str) -> None:
        return coroutines_coro_stop(self, o, r)

    def coro_type(self, r: str) -> str:
        return coroutines_coro_type(self, r)

    def stop_keep(self, v: Val) -> None:
        return coroutines_stop_keep(self, v)

    def stop_pattern(self, n: Node, hs: list[Node], vals: list[bool]) -> str:
        return coroutines_stop_pattern(self, n, hs, vals)

    def stop_read(self, n: Node) -> Val:
        return coroutines_stop_read(self, n)

    def gen_cleanup(self) -> int:
        return generators_gen_cleanup(self)

    def gen_unpack(self, t: Node, g: Val) -> None:
        return generators_gen_unpack(self, t, g)

    def gen_contains(self, x: Val, g: Val) -> Val:
        return generators_gen_contains(self, x, g)

    def gen_declare(self, f: FnInfo, d: Node) -> str:
        return generators_gen_declare(self, f, d)

    def gen_drop(self, h: Val) -> None:
        return generators_gen_drop(self, h)

    def gen_end(self, f: FnInfo) -> None:
        return generators_gen_end(self, f)

    def gen_enter(self) -> None:
        return generators_gen_enter(self)

    def hidden_loop(self, loop: Node, own: list[str], names: list[str]) -> None:
        return generators_hidden_loop(self, loop, own, names)

    def gen_list(self, v: Val, want: str) -> Val:
        return generators_gen_list(self, v, want)

    def gen_name(self, f: FnInfo) -> str:
        return generators_gen_name(self, f)

    def gen_name_ref(self, f: FnInfo) -> str:
        return generators_gen_name_ref(self, f)

    def gen_standin(self, f: FnInfo) -> str:
        return generators_gen_standin(self, f)

    def gen_standin_index(self, h: Val) -> Val:
        return generators_gen_standin_index(self, h)

    def gen_standins(self) -> dict[str, str]:
        return generators_gen_standins(self)

    def gen_next(self, h: Val, done: str, returned: bool = False, fresh: str = "") -> str:
        return generators_gen_next(self, h, done, returned, fresh)

    def gen_finished(self, p: str, st: str, done: str, returned: bool) -> None:
        return generators_gen_finished(self, p, st, done, returned)

    def gen_resume_enter(self, st: str) -> str:
        return generators_gen_resume_enter(self, st)

    def gen_none_end(self) -> None:
        return generators_gen_none_end(self)

    def none_null(self, t: str) -> bool:
        return generators_none_null(self, t)

    def gen_promise(self, h: Val) -> str:
        return generators_gen_promise(self, h)

    def gen_unhandle(self) -> None:
        return generators_gen_unhandle(self)


    def genexp_value(self, n: Node, aio: bool = False) -> Val:
        return generators_genexp_value(self, n, aio)

    def gen_method(self, o: Val, m: str, args: list[Node]) -> Val:
        return generators_gen_method(self, o, m, args)

    def gen_next_value(self, g: Val, dflt: Val) -> Val:
        return generators_gen_next_value(self, g, dflt)

    def gen_ret(self, v: Val) -> None:
        return generators_gen_ret(self, v)

    def gen_return(self, n: Node) -> None:
        return generators_gen_return(self, n)

    def gen_stream(self, name: str, v: Val, args: list[Node], want: str, resultsoft: bool) -> Val:
        return generators_gen_stream(self, name, v, args, want, resultsoft)

    def gen_suspend(self, slot: str, k: int, sub: Val, thrown: str = "", hi: str = "", identity: str = "") -> None:
        return generators_gen_suspend(self, slot, k, sub, thrown, hi, identity)

    def yield_from_iter(self, what: str) -> None:
        return generators_yield_from_iter(self, what)

    def gen_type(self, y: str, s: str) -> str:
        return generators_gen_type(self, y, s)

    def yield_value(self, n: Node) -> Val:
        return generators_yield_value(self, n)

    def yield_from_proto(self, v: Val, t: str, y: str, callee: FnInfo | None) -> Val:
        return generators_yield_from_proto(self, v, t, y, callee)

    def gen_keep(self, w: list[str], ys: str, yh: str, yi: str) -> None:
        return generators_gen_keep(self, w, ys, yh, yi)

    def gen_slots(self, v: Val, y: str) -> list[str]:
        return generators_gen_slots(self, v, y)

    def gen_words(self, p: str, t: str, y: str, owned: Val | None = None) -> list[str]:
        return generators_gen_words(self, p, t, y, owned)

    def gen_value(self, p: str, t: str) -> Val:
        return generators_gen_value(self, p, t)

    def gen_value_type(self, t: str) -> str:
        return generators_gen_value_type(self, t)

    def gen_returned(self, h: Val, r: str, keep: bool = False) -> Val:
        return generators_gen_returned(self, h, r, keep)

    def gen_forget(self, p: str, identity: bool = False) -> None:
        return generators_gen_forget(self, p, identity)

    def gen_stop(self) -> None:
        return generators_gen_stop(self)

    def gen_raised(self, e: Val, what: str = "generator") -> None:
        return generators_gen_raised(self, e, what)

    def gen_close(self, h: Val, returned: bool = False) -> None:
        return generators_gen_close(self, h, returned)

    def exc_mark(self) -> str:
        return generators_exc_mark(self)

    def pep479(self, e: Val, what: str = "generator", stop: str = "StopIteration") -> None:
        return generators_pep479(self, e, what, stop)

    def exc_back(self, old: str) -> None:
        return generators_exc_back(self, old)

    def exc_operand(self, e: Node) -> Val:
        return generators_exc_operand(self, e)

    def gen_throw_into(self, h: Val, e: Val, done: str, returned: bool = False) -> str:
        return generators_gen_throw_into(self, h, e, done, returned)

    def gen_throw(self, g: Val, args: list[Node]) -> Val:
        return generators_gen_throw(self, g, args)

    def gen_send(self, g: Val, args: list[Node]) -> Val:
        return generators_gen_send(self, g, args)

    def owned_gen(self, v: Val, it: Node) -> int:
        return generators_owned_gen(self, v, it)

    def owned_node(self, v: Val) -> Node:
        return generators_owned_node(self, v)

    def owned_loop(self, owned: list[Val], close: bool, tgt: Node, seqs: list[Val], mode: str, body: list[Node], start: str, hide: list[str], arg: IterArg | None, made: SeqStart | None) -> None:
        return generators_owned_loop(self, owned, close, tgt, seqs, mode, body, start, hide, arg, made)

    def yield_from(self, x: Node) -> Val:
        return generators_yield_from(self, x)

    def yield_stmt(self, n: Node) -> None:
        return generators_yield_stmt(self, n)

    def extern_args(self, x: Node, more: bool) -> list[str]:
        return functions_extern_args(self, x, more)

    def externtype(self, a: Node, t: str, what: str, f: FnInfo) -> str:
        return functions_externtype(self, a, t, what, f)

    def cextern(self, f: FnInfo, at: bool = False) -> None:
        return lower_module_cextern(self, f, at)

    def validate_module(self) -> None:
        return lower_module_validate_module(self)

    def untold(self, f: FnInfo, ts: list[str], how: str) -> None:
        return functions_untold(self, f, ts, how)

    def extern_decl(self, f: FnInfo, provided: bool = False) -> None:
        return lower_module_extern_decl(self, f, provided)

    def tuple_rets(self, all: bool = True) -> None:
        return lowering_tuple_rets(self, all)

    def key_kinds(self) -> None:
        return lowering_key_kinds(self)

    def verify(self, fn: IFn, eh: bool) -> None:
        return ircheck_verify(self, fn, eh)

    def verify_gen(self, fn: IFn, b: Blk, i: Ins, j: int) -> None:
        return ircheck_verify_gen(self, fn, b, i, j)

    def nums(self, i: Ins) -> int:
        return ircheck_nums(self, i)

    def bad_ir(self, fn: IFn, b: Blk, what: str) -> None:
        return ircheck_bad_ir(self, fn, b, what)

    def effects(self) -> None:
        return ircheck_effects(self)

    def opfx(self, i: Ins, fa: dict[str, bool]) -> int:
        return ircheck_opfx(self, i, fa)

    def optimize(self, fn: IFn, on: dict[str, bool]) -> int:
        return optimizations_optimize(self, fn, on)

    def recursionscope(self) -> int:
        return optimizations_recursionscope(self)

    def preds(self, fn: IFn) -> dict[str, list[int]]:
        return optimizations_preds(self, fn)

    def listget(self, fn: IFn) -> int:
        return optimizations_listget(self, fn)

    def listguard(self, fn: IFn) -> int:
        return optimizations_listguard(self, fn)

    def dictfuse(self, fn: IFn) -> int:
        return optimizations_dictfuse(self, fn)

    def charslots(self, fn: IFn) -> int:
        return optimizations_charslots(self, fn)

    def unionslots(self, fn: IFn) -> int:
        return optimizations_unionslots(self, fn)

    def nullcheck(self, fn: IFn) -> int:
        return optimizations_nullcheck(self, fn)

    def nullslot(self, fn: IFn, lds: list[int], stride: int, slots: dict[str, int], q: Ins) -> str:
        return optimizations_nullslot(self, fn, lds, stride, slots, q)

    def usplits(self, fn: IFn, defs: dict[str, list[int]], uses: dict[str, list[list[int]]], v: str, seen: dict[str, bool], optional: bool = False) -> bool:
        return optimizations_usplits(self, fn, defs, uses, v, seen, optional)

    def uparts(self, fn: IFn, defs: dict[str, list[int]], v: str, t: str, parts: dict[str, list[str]], before: dict[str, list[Ins]], after: dict[str, list[Ins]], heads: dict[int, list[Ins]], words: dict[str, str]) -> list[str]:
        return optimizations_uparts(self, fn, defs, v, t, parts, before, after, heads, words)

    def uleaves(self, fn: IFn, uses: dict[str, list[list[int]]], i: Ins, split: dict[str, Ins]) -> bool:
        return optimizations_uleaves(self, fn, uses, i, split)

    def ufresh(self, fn: IFn, defs: dict[str, list[int]], uses: dict[str, list[list[int]]], v: str, seen: dict[str, bool]) -> bool:
        return optimizations_ufresh(self, fn, defs, uses, v, seen)

    def upaid(self, fn: IFn, defs: dict[str, list[int]], uses: dict[str, list[list[int]]], addr: str, split: dict[str, Ins]) -> bool:
        return optimizations_upaid(self, fn, defs, uses, addr, split)

    def tag_read(self, i: Ins) -> bool:
        return optimizations_tag_read(self, i)

    def canon(self, vs: Values, v: str) -> str:
        return optimizations_canon(self, vs, v)

    def same(self, vs: Values, v: str, t: str) -> str:
        return optimizations_same(self, vs, v, t)

    def addr(self, vs: Values, a: str) -> str:
        return optimizations_addr(self, vs, a)

    def reaching(self, vs: Values, a: str, j: int, x: int) -> str:
        return optimizations_reaching(self, vs, a, j, x)

    def disjoint(self, vs: Values, a: str, b: str) -> bool:
        return optimizations_disjoint(self, vs, a, b)

    def eh_ir(self, fn: IFn) -> None:
        return lowering_eh_ir(self, fn)

    def keep_bindings(self) -> list[IFn]:
        return lowering_keep_bindings(self)

    def subclass_problem(self, st: Node) -> str:
        return program_subclass_problem(self, st)

    def generic_subclass(self, st: Node) -> str:
        return program_generic_subclass(self, st)

    def generic_traits(self, st: Node) -> int:
        return program_generic_traits(self, st)

    def implicit_tparams(self, st: Node) -> list[str]:
        return program_implicit_tparams(self, st)

    def iter_abc(self, st: Node) -> str:
        return program_iter_abc(self, st)

    def iterabc_derived(self, c: str) -> bool:
        return program_iterabc_derived(self, c)

    def inert_subscript(self, n: Node) -> bool:
        return program_inert_subscript(self, n)

    def exc_base(self, b: Node) -> str:
        return program_exc_base(self, b)

    def inherit(self, ci: ClassInfo) -> None:
        return program_inherit(self, ci)

    def accessor(self, ci: ClassInfo, d: Node) -> str:
        return program_accessor(self, ci, d)

    def class_ref(self, m: Mod, s: str) -> str:
        return program_class_ref(self, m, s)

    def dc_options(self, ci: ClassInfo) -> None:
        return program_dc_options(self, ci)

    def derives(self, c: str, base: str) -> bool:
        return program_derives(self, c, base)

    def on_chain(self, c: str, a: str) -> bool:
        return program_on_chain(self, c, a)

    def ordered_class(self, ci: ClassInfo) -> None:
        return program_ordered_class(self, ci)

    def ordering_ops(self, c: str, seen: list[str]) -> list[str]:
        return program_ordering_ops(self, c, seen)

    def trait_root(self, primary: str, secondary: str) -> str:
        return program_trait_root(self, primary, secondary)

    def role_field(self, t: str, name: str) -> bool:
        return program_role_field(self, t, name)

    def role_chain(self, primary: str, secondary: str) -> list[str]:
        return program_role_chain(self, primary, secondary)

    def declarer(self, c: str, m: str) -> str:
        return program_declarer(self, c, m)

    def declares(self, c: str, m: str) -> bool:
        return program_declares(self, c, m)

    def mro(self, c: str) -> list[str]:
        return program_mro(self, c)

    def mro_first(self, order: list[str], m: str) -> str:
        return program_mro_first(self, order, m)

    def slotted_trait(self, cls: str, role: str) -> bool:
        return program_slotted_trait(self, cls, role)

    def init_template(self, st: Node, hier: bool = False) -> bool:
        return program_init_template(self, st, hier)

    def init_generic(self, st: Node, hier: bool = False) -> bool:
        return program_init_generic(self, st, hier)

    def fixed_ann(self, a: Node) -> bool:
        return program_fixed_ann(self, a)

    def fixed_stores(self, n: Node, receiver: str, fields: dict[str, str]) -> bool:
        return program_fixed_stores(self, n, receiver, fields)

    def fixed_init(self, st: Node) -> bool:
        return program_fixed_init(self, st)

    def fixed_layout(self, st: Node) -> bool:
        return program_fixed_layout(self, st)

    def fixed_layout_body(self, st: Node) -> bool:
        return program_fixed_layout_body(self, st)

    def fixed_base_properties(self, name: str, fields: dict[str, str], seen: list[str]) -> bool:
        return program_fixed_base_properties(self, name, fields, seen)

    def fixed_hierarchy(self, name: str) -> bool:
        return program_fixed_hierarchy(self, name)

    def hierarchy_chain(self, name: str, chain: list[str], seen: list[str]) -> bool:
        return program_hierarchy_chain(self, name, chain, seen)

    def request_fixed_params(self, name: str) -> None:
        program_request_fixed_params(self, name)

    def request_hierarchy(self, name: str) -> None:
        return program_request_hierarchy(self, name)

    def admit_named_hierarchies(self, mods: list[Mod]) -> None:
        program_admit_named_hierarchies(self, mods)

    def retry_hierarchy(self, msg: str) -> None:
        return program_retry_hierarchy(self, msg)

    def template_fix(self, cs: list[Node]) -> str:
        return program_template_fix(self, cs)

    def template_root(self, name: str) -> str:
        return program_template_root(self, name)

    def tmpl_derives(self, c: str, base: str) -> bool:
        return program_tmpl_derives(self, c, base)

    def super_init_problem(self, name: str, init: Node, base: str, root: str) -> str:
        return program_super_init_problem(self, name, init, base, root)

    def template_subclass(self, st: Node, base: str, root: str) -> str:
        return program_template_subclass(self, st, base, root)

    def tmpl_member(self, ci: ClassInfo) -> bool:
        return program_tmpl_member(self, ci)

    def tmpl_sub(self, ci: ClassInfo) -> bool:
        return program_tmpl_sub(self, ci)

    def plain_chain(self, name: str) -> bool:
        return program_plain_chain(self, name)

    def template_under(self, st: Node, base: str) -> bool:
        return program_template_under(self, st, base)

    def under_base(self, t: ClassInfo, base: str) -> None:
        program_under_base(self, t, base)

    def under_tbase(self, c: str) -> str:
        return program_under_tbase(self, c)

    def tmpl_hint(self, t: str, name: str) -> str:
        return program_tmpl_hint(self, t, name)

    def sub_base(self, t: ClassInfo, init: FnInfo, ts: list[str], base: str = "", factory: bool = False) -> str:
        return program_sub_base(self, t, init, ts, base, factory)

    def late_sub(self, c: str, ts: list[str], doing: str) -> None:
        program_late_sub(self, c, ts, doing)

    def template_hierarchy(self, ci: ClassInfo) -> str:
        return program_template_hierarchy(self, ci)

    def template_bases(self) -> None:
        program_template_bases(self)

    def super_arg_types(self, init: FnInfo, args: list[Node], f: FnInfo) -> list[str]:
        return program_super_arg_types(self, init, args, f)

    def makes_tmpl(self, n: Node) -> bool:
        return program_makes_tmpl(self, n)

    def fixed_template_field_ann(self, a: Node) -> bool:
        return program_fixed_template_field_ann(self, a)

    def init_param_classes(self, st: Node, out: dict[str, bool]) -> None:
        program_init_param_classes(self, st, out)

    def ann_classes(self, a: Node, out: dict[str, bool]) -> None:
        program_ann_classes(self, a, out)

    def init_makes_tmpl(self, n: Node, me: str, fixed: dict[str, bool]) -> bool:
        return program_init_makes_tmpl(self, n, me, fixed)

    def tmpl_ann(self, a: Node) -> bool:
        return program_tmpl_ann(self, a)

    def tmpl_of(self, c: str) -> str:
        return program_tmpl_of(self, c)

    def class_problem(self, m: Mod, st: Node, exc: bool) -> str:
        return program_class_problem(self, m, st, exc)

    def abstract_defs(self, body: list[Node]) -> list[Node]:
        return program_abstract_defs(self, body)

    def generic_aliases(self, body: list[Node]) -> None:
        return program_generic_aliases(self, body)

    def abstract_of(self, c: str) -> list[str]:
        return program_abstract_of(self, c)

    def abc_class(self, c: str) -> bool:
        return program_abc_class(self, c)

    def eager(self, e: str, why: str, does: str) -> None:
        return program_eager(self, e, why, does)

    def decorators(self, d: Node, decos: list[Node], local: dict[str, str]) -> str:
        return program_decorators(self, d, decos, local)

    def left_out(self, st: Node, why: str) -> None:
        return program_left_out(self, st, why)

    def class_effect(self, st: Node, why: str, runs: bool=True) -> bool:
        return program_class_effect(self, st, why, runs)

    def body_effect(self, body: list[Node], local: dict[str, str], why: str, does: str, runs: bool=True) -> bool:
        return program_body_effect(self, body, local, why, does, runs)

    def raisers(self, e: Node, local: dict[str, str], run: bool) -> bool:
        return program_raisers(self, e, local, run)

    def plain(self, e: Node, local: dict[str, str]) -> str:
        return program_plain(self, e, local)

    def galias_class(self, c: str) -> bool:
        return declarations_galias_class(self, c)

    def body_names(self, c: Node) -> dict[str, bool]:
        return program_body_names(self, c)

    def nested_class(self, c: str, m: str) -> str:
        return program_nested_class(self, c, m)

    def multirun_of(self, t: str) -> str:
        return program_multirun_of(self, t)

    def default_late(self, f: FnInfo, j: int, t: str) -> bool:
        return calls_default_late(self, f, j, t)

    def multirun_keep(self, a: str, b: str) -> None:
        return program_multirun_keep(self, a, b)

    def multirun_frame(self, f: FnInfo) -> None:
        return program_multirun_frame(self, f)

    def multirun_escapes(self) -> None:
        return program_multirun_escapes(self)

    def hook(self, st: Node) -> None:
        return program_hook(self, st)

    def path_of(self, n: Node) -> str:
        return program_path_of(self, n)

    def objects(self, t: str, use: int) -> bool:
        return program_objects(self, t, use)

    def pure(self, q: str) -> bool:
        return program_pure(self, q)

    def effect(self, e: Node, local: dict[str, str], use: int) -> str:
        return program_effect(self, e, local, use)

    def partly(self, e: Node, use: int) -> str:
        return program_partly(self, e, use)

    def prepare_program(self, mods: list[Mod]) -> PreparedProgram:
        return program_prepare_program(self, mods)

    def discover_program(self, prepared: PreparedProgram) -> None:
        return program_discover_program(self, prepared)

    def discover_code(self, prepared: PreparedProgram) -> None:
        program_discover_code(self, prepared)

    def analyze_program(self) -> None:
        return pipeline_analyze_program(self)

    def optimize_program(self) -> None:
        return pipeline_optimize_program(self)

    def finalize_program(self) -> None:
        return pipeline_finalize_program(self)

    def typed_program(self, mods: list[Mod]) -> None:
        return pipeline_typed_program(self, mods)

    def lower_program(self) -> str:
        return pipeline_lower_program(self)

    def ir_module(self) -> IRModule:
        return ir_module_ir_module(self)

    def program(self, mods: list[Mod]) -> str:
        return pipeline_program(self, mods)

    def flow_program(self, top: list[Node], mod: str, mfns: list[FnInfo], mcls: list[ClassInfo], first: bool) -> None:
        return flow_flow_program(self, top, mod, mfns, mcls, first)

    def flow_function(self, f: FnInfo, gl: dict[str, bool], safe: dict[str, bool], dels: dict[str, bool]) -> None:
        return flow_flow_function(self, f, gl, safe, dels)

    def fl_nested(self, fl: Flow, n: Node) -> None:
        return flow_fl_nested(self, fl, n)

    def fl_super(self, fl: Flow, m: str) -> bool:
        return flow_fl_super(self, fl, m)

    def flow_body(self, d: Node, caps: dict[str, bool]) -> None:
        return flow_flow_body(self, d, caps)

    def fl_fields(self, ci: ClassInfo) -> None:
        return flow_fl_fields(self, ci)

    def default_home(self, ci: ClassInfo, fl: str) -> ClassInfo:
        return flow_default_home(self, ci, fl)

    def exc_shadows(self, ci: ClassInfo, fl: str) -> list[ClassInfo]:
        return flow_exc_shadows(self, ci, fl)

    def fl_defaults(self, n: Node) -> list[Node]:
        return flow_fl_defaults(self, n)

    def scc(self, root: str, num: dict[str, int], low: dict[str, int], stack: list[str]) -> None:
        return flow_scc(self, root, num, low, stack)

    def user_call(self, n: Node) -> bool:
        return flow_user_call(self, n)

    def fl_stmts(self, fl: Flow, body: list[Node]) -> None:
        return flow_fl_stmts(self, fl, body)

    def fl_stmt(self, fl: Flow, n: Node) -> None:
        return flow_fl_stmt(self, fl, n)

    def fl_target(self, fl: Flow, t: Node) -> None:
        return flow_fl_target(self, fl, t)

    def fl_expr(self, fl: Flow, e: Node) -> None:
        return flow_fl_expr(self, fl, e)

    def stmts(self, body: list[Node]) -> None:
        return statements_stmts(self, body)

    def obj_helpers(self, c: str, which: list[int]) -> None:
        return statements_obj_helpers(self, c, which)

    def hash_helper(self, c: str) -> None:
        return statements_hash_helper(self, c)

    def check_special(self, f: FnInfo, name: str) -> None:
        return statements_check_special(self, f, name)

    def scan_imports(self, body: list[Node]) -> None:
        return statements_scan_imports(self, body)

    def imported(self, name: str) -> str:
        return statements_imported(self, name)

    def check_import(self, a: Node) -> None:
        return statements_check_import(self, a)

    def hidden(self, name: str, v: Val) -> str:
        return statements_hidden(self, name, v)

    def dflt_fn(self, f: FnInfo) -> FnInfo:
        return statements_dflt_fn(self, f)

    def early_default(self, f: FnInfo, j: int) -> None:
        return statements_early_default(self, f, j)

    def class_default(self, ci: ClassInfo, fl: str) -> None:
        return statements_class_default(self, ci, fl)

    def hoist(self, f: FnInfo) -> None:
        return statements_hoist(self, f)

    def default_problem(self, e: Node, t: str) -> str:
        return statements_default_problem(self, e, t)

    def hoist_class(self, ci: ClassInfo) -> None:
        return statements_hoist_class(self, ci)

    def no_class_names(self, e: Node, bound: dict[str, bool], ci: ClassInfo) -> None:
        return statements_no_class_names(self, e, bound, ci)

    def unhashable(self, t: str) -> bool:
        return statements_unhashable(self, t)

    def while_(self, n: Node) -> None:
        return statements_while_(self, n)

    def loop(self, body: list[Node], lp: Loop) -> list[dict[str, str]]:
        return statements_loop(self, body, lp)

    def decline(self, n: Node) -> Node:
        return statements_decline(self, n)

    def leave(self, depth: int) -> bool:
        return statements_leave(self, depth)

    def with_cm(self, m: Val, it: Node, body: list[Node]) -> None:
        return statements_with_cm(self, m, it, body)

    def cm_exits(self) -> bool:
        return statements_cm_exits(self)

    def suppress_item(self, e: Node) -> bool:
        return statements_suppress_item(self, e)

    def try_(self, n: Node) -> None:
        return exceptions_try_(self, n)

    def assert_fails(self, n: Node) -> None:
        return exceptions_assert_fails(self, n)

    def unnarrowed(self, bodies: list[list[Node]]) -> dict[str, str]:
        return exceptions_unnarrowed(self, bodies)

    def clause_or(self, t: Node) -> Node:
        return exceptions_clause_or(self, t)

    def catches(self, h: Node) -> str:
        return exceptions_catches(self, h)

    def exc_classes(self, t: Node) -> bool:
        return exceptions_exc_classes(self, t)

    def exc_isinst(self, v: Val, t: Node) -> Val:
        return exceptions_exc_isinst(self, v, t)

    def exc_overlap(self, a: str, b: str) -> bool:
        return exceptions_exc_overlap(self, a, b)

    def exc_join_key(self, cls: str, d: Node, param: str) -> str:
        return exceptions_exc_join_key(self, cls, d, param)

    def join_param(self, a: str, b: str) -> str:
        return exceptions_join_param(self, a, b)

    def exc_join_call(self, f: FnInfo, vals: list[Val]) -> bool:
        return exceptions_exc_join_call(self, f, vals)

    def exc_unjoined(self) -> None:
        exceptions_exc_unjoined(self)

    def exc_pending(self) -> str:
        return exceptions_exc_pending(self)

    def exc_join_early(self, m: FnInfo) -> None:
        exceptions_exc_join_early(self, m)

    def catch_set(self, t: Node) -> str:
        return exceptions_catch_set(self, t)

    def catch_item(self, c: Node) -> Node:
        return exceptions_catch_item(self, c)

    def catch_named(self, c: Node) -> bool:
        return exceptions_catch_named(self, c)

    def catch_values(self, t: Node) -> bool:
        return exceptions_catch_values(self, t)

    def catch_test(self, e: Val, t: Node) -> Val:
        return exceptions_catch_test(self, e, t)

    def exc_strict(self, t: str) -> bool:
        return exceptions_exc_strict(self, t)

    def as_type(self, h: Node) -> str:
        return exceptions_as_type(self, h)

    def bind_as(self, name: str, e: Val, t: str, h: Node | None = None) -> None:
        return exceptions_bind_as(self, name, e, t, h)

    def global_reader(self, name: str) -> str:
        return exceptions_global_reader(self, name)

    def unbinds(self, name: str) -> bool:
        return exceptions_unbinds(self, name)

    def unshadow(self) -> None:
        return exceptions_unshadow(self)

    def landing(self, l: str, slot: str, mark: Val) -> Val:
        return exceptions_landing(self, l, slot, mark)

    def exc_match(self, e: Val, names: str) -> str:
        return exceptions_exc_match(self, e, names)

    def unbind(self, x: Exit) -> None:
        return exceptions_unbind(self, x)

    def unkept(self, name: str) -> None:
        return exceptions_unkept(self, name)

    def exc_args(self, e: Node) -> list[Node]:
        return exceptions_exc_args(self, e)

    def exc_kw(self, c: str, args: list[Node], what: str) -> None:
        return exceptions_exc_kw(self, c, args, what)

    def exc_vals(self, args: list[Node], name: str='') -> list[Val]:
        return exceptions_exc_vals(self, args, name)

    def exc_class(self, e: Node) -> str:
        return exceptions_exc_class(self, e)

    def cause_value(self, c: Node) -> Val:
        return exceptions_cause_value(self, c)

    def cause(self, c: Node, v: Val) -> Val:
        return exceptions_cause(self, c, v)

    def exc_value_of(self, e: Node, k: str, make: bool = True) -> Val:
        return exceptions_exc_value_of(self, e, k, make)

    def raise_stmt(self, n: Node) -> None:
        return exceptions_raise_stmt(self, n)

    def os_error(self, name: str, vals: list[Val]) -> list[str]:
        return exceptions_os_error(self, name, vals)

    def unicode_error(self, name: str, vals: list[Val]) -> list[str]:
        return exceptions_unicode_error(self, name, vals)

    def exc_value(self, name: str, vals: list[Val]) -> Val:
        return exceptions_exc_value(self, name, vals)

    def exc_str_args(self, msg: str) -> str:
        return exceptions_exc_str_args(self, msg)

    def exit_(self, vals: list[Val], sysx: bool) -> None:
        return exceptions_exit_(self, vals, sysx)

    def no_code(self) -> Val:
        return exceptions_no_code(self)

    def exit_ints(self, t: str) -> list[str]:
        return exceptions_exit_ints(self, t)

    def exit_member(self, v: Val) -> list[Val]:
        return exceptions_exit_member(self, v)

    def exit_value(self, vals: list[Val]) -> Val:
        return exceptions_exit_value(self, vals)

    def exc_object(self, c: str, args: list[Node]) -> Val:
        return exceptions_exc_object(self, c, args)

    def class_defaults(self, o: Val) -> None:
        return exceptions_class_defaults(self, o)

    def exc_keep(self, o: Val, vals: list[Val], coded: bool=True) -> None:
        return exceptions_exc_keep(self, o, vals, coded)

    def exc_argv(self, c: str, vals: list[Val]) -> Val:
        return exceptions_exc_argv(self, c, vals)

    def exc_args_read(self, o: Val) -> bool:
        return exceptions_exc_args_read(self, o)

    def exc_args_of(self, o: Val, n: Node) -> Val:
        return exceptions_exc_args_of(self, o, n)

    def exc_stop_value(self, o: Val, n: Node) -> Val:
        return exceptions_exc_stop_value(self, o, n)

    def key_error(self, k: Val) -> None:
        return exceptions_key_error(self, k)

    def bytes_lookup(self, k: Val, kt: str, has: str, av: list[str], x: str) -> None:
        return exceptions_bytes_lookup(self, k, kt, has, av, x)

    def exc_init_keeps(self, c: str, init: FnInfo) -> bool:
        return exceptions_exc_init_keeps(self, c, init)

    def exc_of(self, v: Val, caught: bool = False) -> Val:
        return exceptions_exc_of(self, v, caught)

    def exc_brepr(self, o: Val) -> Val:
        return exceptions_exc_brepr(self, o)

    def super_call(self, sc: Node, m: str, args: list[Node], based: bool=False, read: bool=False, own_bound: bool=False, captured: Val | None=None) -> Val:
        return exceptions_super_call(self, sc, m, args, based, read, own_bound, captured)

    def super_own_init(self, args: list[Node]) -> Val:
        return exceptions_super_own_init(self, args)

    def exc_helpers(self, c: str) -> None:
        return exceptions_exc_helpers(self, c)

    def exc_disp(self, c: str) -> str:
        return exceptions_exc_disp(self, c)

    def exc_set_module(self, cn: Node, v: Val) -> None:
        return exceptions_exc_set_module(self, cn, v)

    def exc_class_value(self, c: str) -> Val:
        return exceptions_exc_class_value(self, c)

    def exc_tree(self) -> str:
        return exceptions_exc_tree(self)

    def exc_type_of(self, v: Val) -> Val:
        return exceptions_exc_type_of(self, v)

    def exc_sub(self, a: Val, b: Val) -> Val:
        return exceptions_exc_sub(self, a, b)

    def exc_dynamic(self, t: Node) -> bool:
        return exceptions_exc_dynamic(self, t)

    def exc_test(self, v: Val, t: Node, what: str) -> Val:
        return exceptions_exc_test(self, v, t, what)

    def exc_flat(self, t: str, what: str) -> None:
        return exceptions_exc_flat(self, t, what)

    def exc_held(self, t: Node) -> bool:
        return exceptions_exc_held(self, t)

    def exc_holds(self, t: str) -> bool:
        return exceptions_exc_holds(self, t)

    def exc_any(self, v: Val, bs: list[Val], what: str) -> Val:
        return exceptions_exc_any(self, v, bs, what)

    def exc_each(self, v: Val, bs: list[Val], what: str, done: str, ph: Ins) -> Val:
        return exceptions_exc_each(self, v, bs, what, done, ph)

    def exc_none_class(self) -> Val:
        return exceptions_exc_none_class(self)

    def exc_call(self, c: Val, args: list[Node], how: int = 0) -> Val:
        return exceptions_exc_call(self, c, args, how)

    def exc_make(self, c: Val, vals: list[Val], how: int = 0) -> Val:
        return exceptions_exc_make(self, c, vals, how)

    def exc_ctors(self) -> int:
        return exceptions_exc_ctors(self)

    def exc_ctor_arity(self, c: str, n: int) -> str:
        return exceptions_exc_ctor_arity(self, c, n)

    def exc_ctor_takes(self, t: str, p: str) -> bool:
        return exceptions_exc_ctor_takes(self, t, p)

    def exc_ctor_classes(self) -> list[str]:
        return exceptions_exc_ctor_classes(self)

    def exc_tables(self) -> None:
        return exceptions_exc_tables(self)

    def throw(self, e: Val) -> None:
        return exceptions_throw(self, e)

    def raise_(self, name: str, msg: str, kind: str='') -> None:
        return exceptions_raise_(self, name, msg, kind)

    def stmt(self, n: Node) -> None:
        return statements_stmt(self, n)

    def stmt_main(self, n: Node) -> None:
        return statements_stmt_main(self, n)

    def nonemix(self, f: FnInfo, t: str) -> str:
        return statements_nonemix(self, f, t)

    def recursed(self, v: Val, t: str, used: str) -> Val:
        return statements_recursed(self, v, t, used)

    def reopt(self, t: str) -> None:
        return statements_reopt(self, t)

    def del_name(self, n: Node) -> None:
        return statements_del_name(self, n)

    def augassign(self, n: Node) -> None:
        return statements_augassign(self, n)

    def owns(self, name: str) -> bool:
        return statements_owns(self, name)

    def str_append(self, t: Node, rhs: Node, shown: str) -> None:
        return statements_str_append(self, t, rhs, shown)

    def may_change(self, b0: Blk, x0: int, n0: int) -> bool:
        return statements_may_change(self, b0, x0, n0)

    def inplace(self, op: str, cur: Val, rhs: Node) -> Val:
        return statements_inplace(self, op, cur, rhs)

    def inplace_subclasses(self, op: str, cur: Val, b: Val) -> Val | None:
        return statements_inplace_subclasses(self, op, cur, b)

    def objlen(self, v: Val) -> Val:
        return statements_objlen(self, v)

    def none_operand(self, op: str, a: Val, b: Val) -> None:
        return statements_none_operand(self, op, a, b)

    def none_operands(self, op: str, a: Val, b: Val, shown: str, right: bool = True) -> None:
        return statements_none_operands(self, op, a, b, shown, right)

    def hide(self, names: list[str]) -> None:
        return statements_hide(self, names)

    def iterarg(self, arg: IterArg | None) -> None:
        return statements_iterarg(self, arg)

    def for_(self, n: Node, hide: list[str], arg: IterArg | None=None) -> None:
        return statements_for_(self, n, hide, arg)

    def iterable(self, v: Val, msg: str="TypeError: 'NoneType' object is not iterable") -> Val:
        return statements_iterable(self, v, msg)

    def mixed_items(self, t: str) -> bool:
        return statements_mixed_items(self, t)

    def ival(self, n: Node, none: str='', index: bool=True, recv: Val | None=None, recvnone: str='', sub: bool=False) -> Val:
        return statements_ival(self, n, none, index, recv, recvnone, sub)

    def range_args(self, args: list[Node]) -> list[str]:
        return statements_range_args(self, args)

    def range_vals(self, args: list[Node]) -> list[Val]:
        return statements_range_vals(self, args)

    def for_range(self, tgt: Node, start: str, stop: str, step: str, body: list[Node], hide: list[str], arg: IterArg | None=None, check: bool=True) -> None:
        return statements_for_range(self, tgt, start, stop, step, body, hide, arg, check)

    def for_rrange(self, tgt: Node, vs: list[str], body: list[Node], hide: list[str], arg: IterArg | None=None) -> None:
        return statements_for_rrange(self, tgt, vs, body, hide, arg)

    def for_seq(self, tgt: Node, seqs: list[Val], mode: str, body: list[Node], start: str, hide: list[str], arg: IterArg | None=None, made: SeqStart | None=None) -> None:
        return statements_for_seq(self, tgt, seqs, mode, body, start, hide, arg, made)

    def seq_start(self, s: Val, mode: str, made: SeqStart) -> None:
        return statements_seq_start(self, s, mode, made)

    def seq_item(self, s: Val, j: str, mode: str) -> list[Val]:
        return statements_seq_item(self, s, j, mode)

    def stop_catch(self) -> StopCatch:
        return statements_stop_catch(self)

    def next_in(self, it: Val, c: StopCatch) -> Val:
        return statements_next_in(self, it, c)

    def stop_landing(self, c: StopCatch, stop: str) -> None:
        return statements_stop_landing(self, c, stop)

    def stop_classes(self) -> str:
        return statements_stop_classes(self)

    def drain(self, it: Val) -> Val:
        return statements_drain(self, it)

    def drain_into(self, it: Val, o: Val, kind: str) -> None:
        return statements_drain_into(self, it, o, kind)

    def narrows(self, n: Node, truth: bool, out: dict[str, str]) -> None:
        return expressions_narrows(self, n, truth, out)

    def callable_narrow(self, t: str, truth: bool) -> str:
        return expressions_callable_narrow(self, t, truth)

    def narrowable(self, name: str) -> bool:
        return expressions_narrowable(self, name)

    def narrow_by(self, test: Node, truth: bool) -> dict[str, str]:
        return expressions_narrow_by(self, test, truth)

    def forget_walrus(self, pre: dict[str, str], es: list[Node], guarded: bool = False) -> dict[str, str]:
        return expressions_forget_walrus(self, pre, es, guarded)

    def forget(self, body: list[Node], tgt: Node) -> dict[str, str]:
        return expressions_forget(self, body, tgt)

    def static(self, n: Node) -> int:
        return expressions_static(self, n)

    def static_len(self, n: Node) -> int:
        return expressions_static_len(self, n)

    def static_reads(self, n: Node) -> None:
        return expressions_static_reads(self, n)

    def knownobj(self, n: Node) -> bool:
        return expressions_knownobj(self, n)

    def nested_hint(self, t: str, a: str) -> str:
        return expressions_nested_hint(self, t, a)

    def has(self, t: str, a: str) -> int:
        return expressions_has(self, t, a)

    def static_type(self, n: Node, typed: bool=False) -> str:
        return expressions_static_type(self, n, typed)

    def isinst(self, t: str, c: Node) -> int:
        return expressions_isinst(self, t, c)

    def cabc_ref(self, c: Node) -> str:
        return expressions_cabc_ref(self, c)

    def cabc_isinst(self, t: str, k: str) -> int:
        return expressions_cabc_isinst(self, t, k)

    def cabc_exact(self, c: str, k: str) -> int:
        return expressions_cabc_exact(self, c, k)

    def cabc_methods(self, c: str, names: list[str]) -> int:
        return expressions_cabc_methods(self, c, names)

    def cabc_issub(self, a: Node, k: str, kn: Node) -> Val:
        return expressions_cabc_issub(self, a, k, kn)

    def class_matches(self, c: str, t: Node) -> bool:
        return expressions_class_matches(self, c, t)

    def obj_isinst(self, v: Val, t: Node) -> Val:
        return expressions_obj_isinst(self, v, t)

    def isnone(self, t: str) -> int:
        return expressions_isnone(self, t)

    def dict_class(self, t: str) -> bool:
        return expressions_dict_class(self, t)

    def dict_object(self, t: str) -> bool:
        return expressions_dict_object(self, t)

    def isinst_reads(self, c: Node) -> None:
        return expressions_isinst_reads(self, c)

    def puretype(self, c: Node, u: bool) -> bool:
        return expressions_puretype(self, c, u)

    def cond(self, n: Node) -> str:
        return expressions_cond(self, n)

    def truth(self, v: Val) -> str:
        return expressions_truth(self, v)

    def expr(self, n: Node, want: str, returnctx: bool = False, resultsoft: bool = False) -> Val:
        if len(STATICFILES) > 0:
            return dynamic_static_value(self, expressions_expr(self, n, want, returnctx, resultsoft))  # (a static module's: dynamic.py)
        return expressions_expr(self, n, want, returnctx, resultsoft)

    def scalar_read_index(self, n: Node) -> bool:
        return expressions_scalar_read_index(self, n)

    def scalar_read_value(self, n: Node) -> bool:
        return expressions_scalar_read_value(self, n)

    def plain_field(self, n: Node) -> str:
        return expressions_plain_field(self, n)

    def class_field(self, c: str, f: str) -> str:
        return expressions_class_field(self, c, f)

    def receiver_fields(self, c: str, me: str, body: list[Node], names: dict[str, bool]) -> dict[str, str]:
        return functions_receiver_fields(self, c, me, body, names)

    def proven_call(self, e: Node) -> bool:
        return dynamic_proven_call(self, e)

    def scalar_receiver(self, n: Node) -> str:
        return expressions_scalar_receiver(self, n)

    def sized_receiver(self, n: Node) -> bool:
        return expressions_sized_receiver(self, n)

    def seq_index(self, n: Node, msg: str, recv: Val | None=None, recvnone: str='') -> Val:
        return expressions_seq_index(self, n, msg, recv, recvnone)

    def list_hint_type(self, a: str, b: str) -> str:
        return expressions_list_hint_type(self, a, b)

    def class_shadow(self, ci: ClassInfo, a: str) -> str:
        return expressions_class_shadow(self, ci, a)

    def class_slot(self, ci: ClassInfo, a: str, box: bool = False, binding: bool = False) -> Val:
        return expressions_class_slot(self, ci, a, box, binding)

    def template_class_call(self, o: Val, m: str) -> bool:
        return expressions_template_class_call(self, o, m)

    def cls_dispatch(self, o: Val, m: str, args: list[Node], want: str, resultsoft: bool = False) -> Val:
        return expressions_cls_dispatch(self, o, m, args, want, resultsoft)

    def class_attr(self, cn: Node, a: str) -> Val:
        return expressions_class_attr(self, cn, a)

    def cvar_stores(self, ns: list[Node]) -> None:
        return expressions_cvar_stores(self, ns)

    def cvar_home(self, x: ClassInfo, a: str) -> ClassInfo:
        return expressions_cvar_home(self, x, a)

    def class_stores(self, ns: list[Node], cls: str, c: str) -> None:
        return expressions_class_stores(self, ns, cls, c)

    def cvar(self, cn: Node, a: str) -> ClassInfo:
        return expressions_cvar(self, cn, a)

    def class_store(self, ci: ClassInfo, a: str, v: Val, initial: bool = False) -> None:
        return expressions_class_store(self, ci, a, v, initial)

    def no_class_attr(self, c: str, a: str) -> None:
        return expressions_no_class_attr(self, c, a)

    def class_ready(self, cn: Node) -> ClassInfo:
        return expressions_class_ready(self, cn)

    def class_call(self, cn: Node, m: str, args: list[Node], want: str, resultsoft: bool = False) -> Val:
        return expressions_class_call(self, cn, m, args, want, resultsoft)

    def cls_bound(self, f: FnInfo, c: str, obj: bool) -> None:
        return expressions_cls_bound(self, f, c, obj)

    def percent_map(self, fmt: str, v: Val) -> Val:
        return expressions_percent_map(self, fmt, v)

    def percent(self, fmt: str, rhs: Node, lit: bool) -> Val:
        return expressions_percent(self, fmt, rhs, lit)

    def percent_opt(self, fmt: str, v: Val) -> Val:
        return expressions_percent_opt(self, fmt, v)

    def pformat(self, fmt: str, items: list[Val], rtnone: bool, lazy: list[Node], vt: Val | None = None) -> Val:
        return expressions_pformat(self, fmt, items, rtnone, lazy, vt)

    def nonefmt(self, t: str) -> str:
        return expressions_nonefmt(self, t)

    def fmt_error(self, msg: str) -> Val:
        return expressions_fmt_error(self, msg)

    def str_format(self, fmt: str, m: str, args: list[Node]) -> Val:
        return expressions_str_format(self, fmt, m, args)

    def format_of(self, f: Node) -> Node:
        return expressions_format_of(self, f)

    def const_str(self, o: Node) -> Node:
        return expressions_const_str(self, o)

    def format_args(self, fa: FmtArgs, args: list[Node]) -> bool:
        return expressions_format_args(self, fa, args)

    def format_kw(self, fa: FmtArgs, name: str, v: Val) -> bool:
        return expressions_format_kw(self, fa, name, v)

    def format_dup(self, fa: FmtArgs, name: str) -> None:
        return expressions_format_dup(self, fa, name)

    def format_merge(self, fa: FmtArgs) -> None:
        return expressions_format_merge(self, fa)

    def fmt_raise(self, kind: str, msg: str) -> Val:
        return expressions_fmt_raise(self, kind, msg)

    def str_fields(self, s: str, depth: int, fa: FmtArgs) -> Val:
        return expressions_str_fields(self, s, depth, fa)

    def str_field(self, name: str, conv: str, spec: str, expand: bool, depth: int, fa: FmtArgs) -> Val:
        return expressions_str_field(self, name, conv, spec, expand, depth, fa)

    def format_arg(self, first: str, idx: int, fa: FmtArgs) -> Val:
        return expressions_format_arg(self, first, idx, fa)

    def cat(self, a: Val, b: Val) -> Val:
        return expressions_cat(self, a, b)

    def concat(self, parts: list[Val]) -> Val:
        return expressions_concat(self, parts)

    def conversion(self, v: Val, flags: str, width: str, prec: str, t: str) -> Val:
        return expressions_conversion(self, v, flags, width, prec, t)

    def format_(self, v: Val, spec: Node) -> Val:
        return expressions_format_(self, v, spec)

    def optbound(self, v: Val) -> str:
        return expressions_optbound(self, v)

    def slice_bound(self, x: Node, dvs: list[Val], fold: bool=False) -> str:
        return expressions_slice_bound(self, x, dvs, fold)

    def slice_step(self, x: Node, dvs: list[Val], fold: bool=False) -> str:
        return expressions_slice_step(self, x, dvs, fold)

    def slice_dyn(self, ss: list[str], dvs: list[Val]) -> None:
        return expressions_slice_dyn(self, ss, dvs)

    def slice_late(self, v: Val, bound: bool) -> str:
        return expressions_slice_late(self, v, bound)

    def slice_tuple(self, o: Val, bnd: list[str], step: str) -> Val:
        return expressions_slice_tuple(self, o, bnd, step)

    def optint(self, v: Val, none: str) -> str:
        return expressions_optint(self, v, none)

    def numkey(self, v: Val, t: str) -> list[str]:
        return expressions_numkey(self, v, t)

    def tuple_(self, vals: list[Val]) -> Val:
        return expressions_tuple_(self, vals)

    def vtuple_item(self, o: Val, index: Val) -> Val:
        return expressions_vtuple_item(self, o, index)

    def vtuple_make(self, vals: list[Val], t: str) -> Val:
        return expressions_vtuple_make(self, vals, t)

    def tuple_const(self, n: Node, vals: list[Val]) -> Val:
        return expressions_tuple_const(self, n, vals)

    def list_const(self, n: Node, vals: list[Val], t: str) -> Val:
        return expressions_list_const(self, n, vals, t)

    def dict_merge(self, n: Node, want: str) -> Val:
        return expressions_dict_merge(self, n, want)

    def unroll(self, g: Node, every: bool = False) -> list[Node] | None:
        return expressions_unroll(self, g, every)

    def pick(self, o: Val, tests: list[Val], exc: str, msg: str, what: str, want: str, dflt: Val | None = None) -> Val:
        return expressions_pick(self, o, tests, exc, msg, what, want, dflt)

    def iter_static(self, n: Node) -> str:
        return expressions_iter_static(self, n)

    def stack_tuple(self, vals: list[Val]) -> Val:
        return expressions_stack_tuple(self, vals)

    def stack_ok(self, f: FnInfo) -> bool:
        return expressions_stack_ok(self, f)

    def stack_key(self, t: str, ms: list[str]) -> bool:
        return expressions_stack_key(self, t, ms)

    def key_read(self, f: FnInfo) -> bool:
        return expressions_key_read(self, f)

    def keep_stack(self, n: Node) -> None:
        return expressions_keep_stack(self, n)

    def stack_target(self, t: Node, out: dict[str, bool]) -> None:
        return expressions_stack_target(self, t, out)

    def stack_uses(self, n: Node, out: dict[str, bool]) -> None:
        return expressions_stack_uses(self, n, out)

    def lookup_key(self, n: Node) -> bool:
        return expressions_lookup_key(self, n)

    def probe_type(self, n: Node) -> str:
        return expressions_probe_type(self, n)

    def tget(self, v: Val, i: int) -> Val:
        return expressions_tget(self, v, i)

    def tstore(self, v: Val, index: int, slot: str, ts: list[str]) -> None:
        expressions_tstore(self, v, index, slot, ts)

    def tput(self, v: Val, index: int, x: Val, ts: list[str]) -> None:
        expressions_tput(self, v, index, x, ts)

    def tslot(self, v: Val, k: int) -> Val:
        return expressions_tslot(self, v, k)

    def indexed_ord(self, n: Node) -> Val | None:
        return expressions_indexed_ord(self, n)

    def index(self, n: Node, want: str = "") -> Val:
        return expressions_index(self, n, want)

    def subscript(self, n: Node, o: Val, want: str = "") -> Val:
        return expressions_subscript(self, n, o, want)

    def unone(self, o: Val, msg: str, kind: str = "TypeError") -> Val:
        return expressions_unone(self, o, msg, kind)

    def usub_items(self, t: str) -> list[str]:
        return expressions_usub_items(self, t)

    def usubscript(self, n: Node, o: Val) -> Val:
        return expressions_usubscript(self, n, o)

    def list_find(self, o: Val, v: Val, method: str, start: str = "", stop: str = "") -> Val:
        return containers_list_find(self, o, v, method, start, stop)

    def list_scan(self, o: Val, x: Val, span: list[Val], m: str) -> Val:
        return containers_list_scan(self, o, x, span, m)

    def list_object_method(self, o: Val, m: str, args: list[Node]) -> Val:
        return containers_list_object_method(self, o, m, args)

    def list_object_search(self, o: Val, x: Val, m: str, rest: list[Node]) -> Val:
        return containers_list_object_search(self, o, x, m, rest)

    def list_object_searchable(self, t: str) -> bool:
        return containers_list_object_searchable(self, t)

    def search_check(self, o: Val, x: Val) -> None:
        containers_search_check(self, o, x)

    def list_id_kind(self, t: str) -> int:
        return containers_list_id_kind(self, t)

    def list_identity(self, v: Val) -> Val:
        return containers_list_identity(self, v)

    def list_item(self, o: Val, i: Val, keep: bool = False) -> Val:
        return containers_list_item(self, o, i, keep)

    def list_value(self, o: Val, i: str, raw: str, keep: bool = False) -> Val:
        return containers_list_value(self, o, i, raw, keep)

    def list_store(self, o: Val, v: Val, method: str, index: str = "") -> None:
        containers_list_store(self, o, v, method, index)

    def list_minmax(self, o: Val, desc: str, maximum: bool) -> Val:
        return containers_list_minmax(self, o, desc, maximum)

    def list_read(self, o: Val, i: Val) -> Val:
        return expressions_list_read(self, o, i)

    def bytes_read(self, o: Val, i: Val) -> Val:
        return expressions_bytes_read(self, o, i)

    def argtype(self, t: str, m: str, j: int, missing: str) -> str:
        return expressions_argtype(self, t, m, j, missing)

    def protocol(self, o: Val, m: str, args: list[Val]) -> Val:
        return expressions_protocol(self, o, m, args)

    def slice_written(self, bounds: list[Node]) -> list[Val]:
        return expressions_slice_written(self, bounds)

    def obj_iter(self, v: Val, none: str, missing: str, name: str = "__iter__") -> Val:
        return expressions_obj_iter(self, v, none, missing, name)

    def obj_iterator(self, v: Val, none: str, missing: str, name: str = "__iter__") -> Val:
        return expressions_obj_iterator(self, v, none, missing, name)

    def is_iterator(self, t: str) -> bool:
        return expressions_is_iterator(self, t)

    def next_type(self, t: str) -> str:
        return expressions_next_type(self, t)

    def iter_ret(self, e: Node) -> Val:
        return expressions_iter_ret(self, e)

    def listcomp(self, n: Node, want: str, mode: str='', into: str='', arg: IterArg | None=None, kind: str='list', resultsoft: bool = False) -> Val:
        return expressions_listcomp(self, n, want, mode, into, arg, kind, resultsoft)

    def ifexp(self, n: Node, want: str, resultsoft: bool = False, kept: list[str] | None = None) -> Val:
        return expressions_ifexp(self, n, want, resultsoft, kept)

    def numeric_phi(self, result: Val, values: list[Val], edges: list[str]) -> Val:
        return expressions_numeric_phi(self, result, values, edges)

    def boolop(self, n: Node, ascond: bool, want: str, resultsoft: bool = False, kept: list[str] | None = None) -> Val:
        return expressions_boolop(self, n, ascond, want, resultsoft, kept)

    def unary(self, n: Node) -> Val:
        return expressions_unary(self, n)

    def dunder(self, op: str, a: Val, b: Val, shown: str='') -> Val:
        return expressions_dunder(self, op, a, b, shown)

    def ntop(self, op: str, a: Val, b: Val, shown: str) -> Val:
        return expressions_ntop(self, op, a, b, shown)

    def ntup(self, v: Val, known: bool=False) -> Val:
        return expressions_ntup(self, v, known)

    def nt_wide(self, v: Val) -> bool:
        return expressions_nt_wide(self, v)

    def nt_eq(self, op: str, a: Val, b: Val) -> Val:
        return expressions_nt_eq(self, op, a, b)

    def cmp_method(self, t: str, m: str, other: str) -> str:
        return expressions_cmp_method(self, t, m, other)

    def exc_kinds(self, t: str) -> list[str]:
        return expressions_exc_kinds(self, t)

    def cmp_kinds(self, t: str) -> list[str]:
        return expressions_cmp_kinds(self, t)

    def enum_intlike(self, c: str) -> bool:
        return expressions_enum_intlike(self, c)

    def enum_scalar(self, at: str, bt: str) -> bool:
        return expressions_enum_scalar(self, at, bt)

    def enum_builtin(self, c: str) -> str:
        return expressions_enum_builtin(self, c)

    def enum_compare(self, op: str, a: Val, b: Val, lenient: bool = False) -> Val:
        return expressions_enum_compare(self, op, a, b, lenient)

    def cmp_pick(self, op: str, at: str, bt: str) -> list[str]:
        return expressions_cmp_pick(self, op, at, bt)

    def object_eq(self, at: str, bt: str) -> bool:
        return expressions_object_eq(self, at, bt)

    def may_decline(self, f: FnInfo) -> bool:
        return expressions_may_decline(self, f)

    def decl_flag(self) -> str:
        return expressions_decl_flag(self)

    def declining_call(self, f: FnInfo, me: Val, arg: Val, direct: bool, decl: list[bool]) -> Val:
        return expressions_declining_call(self, f, me, arg, direct, decl)

    def ordering(self, args: list[Node]) -> Val:
        return expressions_ordering(self, args)

    def cmp_cands(self, op: str, at: str, bt: str) -> list[list[str]]:
        return expressions_cmp_cands(self, op, at, bt)

    def cmp_declining(self, op: str, at: str, bt: str) -> bool:
        return expressions_cmp_declining(self, op, at, bt)

    def cmp_stage(self, op: str, at: str, bt: str, stage: int) -> list[str]:
        return expressions_cmp_stage(self, op, at, bt, stage)

    def inherit_cmp(self, op: str, a: Val, b: Val, lenient: bool = False, stage: int = 0) -> Val:
        return expressions_inherit_cmp(self, op, a, b, lenient, stage)

    def cmp_alts(self, v: Val) -> list[Val]:
        return expressions_cmp_alts(self, v)

    def class_members(self, t: str) -> list[str]:
        return expressions_class_members(self, t)

    def cmp_object(self, v: Val) -> Val:
        return expressions_cmp_object(self, v)

    def cmp_widen(self, op: str, x: Val, y: Val, at: str, bt: str, stage: int = 0) -> list[Val]:
        return expressions_cmp_widen(self, op, x, y, at, bt, stage)

    def cmp_key(self, op: str, a: Val, b: Val, stage: int = 0) -> str:
        return expressions_cmp_key(self, op, a, b, stage)

    def cmp_arm(self, op: str, a: Val, b: Val, k: str, p: list[Val], l: str, ph: Ins, end: str, lenient: bool, stage: int, nxt: list[str]) -> None:
        return expressions_cmp_arm(self, op, a, b, k, p, l, ph, end, lenient, stage, nxt)

    def cmp_try(self, op: str, k: str, x: Val, y: Val, stage: int = 0, decl: list[bool] | None = None) -> Val:
        return expressions_cmp_try(self, op, k, x, y, stage, decl)

    def cmp_rest(self, v: Val, alts: list[Val], to: list[str]) -> str:
        return expressions_cmp_rest(self, v, alts, to)

    def cmp_null(self, v: Val, alts: list[Val], to: list[str]) -> str:
        return expressions_cmp_null(self, v, alts, to)

    def cmp_tags(self, v: Val, alts: list[Val], to: list[str]) -> None:
        return expressions_cmp_tags(self, v, alts, to)

    def inherit_contains(self, op: str, a: Val, b: Val) -> Val:
        return expressions_inherit_contains(self, op, a, b)

    def member_item(self, item: Val, a: Val, found: str, ph: Ins) -> None:
        return expressions_member_item(self, item, a, found, ph)

    def iter_in(self, op: str, a: Val, it: Val) -> Val:
        return expressions_iter_in(self, op, a, it)

    def concrete_cmp(self, op: str, a: Val, b: Val, stage: int = 0, decl: list[bool] | None = None) -> Val:
        return expressions_concrete_cmp(self, op, a, b, stage, decl)

    def isnull(self, v: Val) -> str:
        return expressions_isnull(self, v)

    def richcmp(self, op: str, a: Val, b: Val) -> Val:
        return expressions_richcmp(self, op, a, b)

    def eqcall(self, f: FnInfo, iseq: bool, a: Val, b: Val) -> Val:
        return expressions_eqcall(self, f, iseq, a, b)

    def arith(self, op: str, a: Val, b: Val, shown: str='') -> Val:
        return expressions_arith(self, op, a, b, shown)

    def masked(self, n: Node, want: str, resultsoft: bool) -> Val:
        return expressions_masked(self, n, want, resultsoft)

    def low32(self, e: Node) -> Val:
        return expressions_low32(self, e)

    def low32_const(self, e: Node) -> str:
        return expressions_low32_const(self, e)

    def low32_tree(self, e: Node, room: list[int]) -> bool:
        return expressions_low32_tree(self, e, room)

    def wexpr(self, e: Node, want: str, resultsoft: bool, op: str = "", kept: list[str] | None = None) -> list[Val]:
        return expressions_wexpr(self, e, want, resultsoft, op, kept)

    def wflag(self, op: str, a: Val, b: Val) -> Val:
        return expressions_wflag(self, op, a, b)

    def compare(self, n: Node) -> Val:
        return expressions_compare(self, n)

    def complex_value(self, re: Val, im: Val) -> Val:
        return expressions_complex_value(self, re, im)

    def complex_parts(self, v: Val) -> list[Val]:
        return expressions_complex_parts(self, v)

    def complex_arith(self, op: str, a: Val, b: Val, shown: str) -> Val:
        return expressions_complex_arith(self, op, a, b, shown)

    def complex_cmp(self, op: str, a: Val, b: Val, checked: bool = False) -> Val:
        return expressions_complex_cmp(self, op, a, b, checked)

    def complex_ueq(self, op: str, a: Val, b: Val) -> Val:
        return expressions_complex_ueq(self, op, a, b)

    def exc_id(self, v: Val) -> Val:
        return expressions_exc_id(self, v)

    def exc_eq(self, t: str, what: str='') -> None:
        return expressions_exc_eq(self, t, what)

    def cmp2(self, op: str, a: Val, b: Val, scan: bool = True) -> Val:
        return expressions_cmp2(self, op, a, b, scan)

    def cmp3(self, op: str, a: Val, b: Val, scan: bool = True) -> Val:
        return expressions_cmp3(self, op, a, b, scan)

    def titem_eq(self, item: Val, a: Val, hit: str, ph: Ins | None, value: str, lenient: bool = False) -> bool:
        return expressions_titem_eq(self, item, a, hit, ph, value, lenient)

    def titem_union(self, item: Val, a: Val, hit: str, ph: Ins | None, value: str) -> bool:
        return expressions_titem_union(self, item, a, hit, ph, value)

    def titem_nt(self, item: Val, a: Val, left: bool, hit: str, ph: Ins | None, value: str, lenient: bool = False) -> bool:
        return expressions_titem_nt(self, item, a, left, hit, ph, value, lenient)

    def big_union(self, v: Val) -> bool:
        return expressions_big_union(self, v)

    def titem_big(self, item: Val, a: Val, left: bool, hit: str, ph: Ins | None, value: str, lenient: bool = False) -> bool:
        return expressions_titem_big(self, item, a, left, hit, ph, value, lenient)

    def union_same(self, item: Val, a: Val, hit: str, ph: Ins | None, value: str) -> bool:
        return expressions_union_same(self, item, a, hit, ph, value)

    def list_pair_eq(self, op: str, a: Val, b: Val) -> Val:
        return expressions_list_pair_eq(self, op, a, b)

    def container_pair_type(self, a: str, b: str) -> bool:
        return expressions_container_pair_type(self, a, b)

    def pair_item_eq(self, a: Val, b: Val, hit: str) -> None:
        return expressions_pair_item_eq(self, a, b, hit)

    def container_pair_eq(self, op: str, a: Val, b: Val) -> Val:
        return expressions_container_pair_eq(self, op, a, b)

    def tuple_pair_eq(self, op: str, a: Val, b: Val) -> Val:
        return expressions_tuple_pair_eq(self, op, a, b)

    def dict_pair_eq(self, op: str, a: Val, b: Val) -> Val:
        return expressions_dict_pair_eq(self, op, a, b)

    def dict_view(self, n: Node) -> str:
        return expressions_dict_view(self, n)

    def dict_view_has(self, op: str, view: str, a: Val, n: Node) -> Val:
        return expressions_dict_view_has(self, op, view, a, n)

    def dict_view_cmp(self, op: str, items: bool, a: Val, b: Val) -> Val:
        return expressions_dict_view_cmp(self, op, items, a, b)

    def tuple_order(self, op: str, a: Val, b: Val) -> Val:
        return expressions_tuple_order(self, op, a, b)

    def optcmp(self, op: str, a: Val, b: Val) -> Val:
        return expressions_optcmp(self, op, a, b)

    def comparable(self, t: str, u: str) -> bool:
        return expressions_comparable(self, t, u)

    def numeric_comparable(self, t: str, u: str) -> bool:
        return expressions_numeric_comparable(self, t, u)

    def foreign_eq(self, a: Val, b: Val) -> Val:
        return expressions_foreign_eq(self, a, b)

    def call(self, n: Node, want: str, resultsoft: bool = False, typeargs: str = "") -> Val:
        return calls_call(self, n, want, resultsoft, typeargs)

    def star_call(self, n: Node, want: str, resultsoft: bool = False, typeargs: str = "") -> Val:
        return calls_star_call(self, n, want, resultsoft, typeargs)

    def static_callee(self, f: Node) -> bool:
        return calls_static_callee(self, f)

    def star_who(self, f: Node) -> str:
        return calls_star_who(self, f)

    def zip_pack(self, n: Node) -> Node | None:
        return calls_zip_pack(self, n)

    def zip_unzip(self, t0: Node, val: Node) -> None:
        return calls_zip_unzip(self, t0, val)

    def runtime_str_format(self, fmt: Val, args: list[Node], want: str) -> Val:
        return calls_runtime_str_format(self, fmt, args, want)

    def print_star(self, n: Node, args: list[Node]) -> Val:
        return calls_print_star(self, n, args)

    def not_callable(self, name: str, t: str) -> None:
        return calls_not_callable(self, name, t)

    def obj_call(self, o: Val, args: list[Node], want: str, resultsoft: bool = False) -> Val:
        return calls_obj_call(self, o, args, want, resultsoft)

    def cached_wrapper(self, t: str) -> bool:
        return calls_cached_wrapper(self, t)

    def call_cache(self, o: Val, args: list[Node], want: str, resultsoft: bool = False) -> Val:
        return calls_call_cache(self, o, args, want, resultsoft)

    def to_callable(self, v: Val, t: str) -> Val:
        return calls_to_callable(self, v, t)

    def adapter(self, ft: str, t: str) -> str:
        return calls_adapter(self, ft, t)

    def instance_callback(self, o: Val, name: str, v: Val) -> Val:
        return calls_instance_callback(self, o, name, v)

    def instance_bound(self, ci: ClassInfo, name: str) -> bool:
        return calls_instance_bound(self, ci, name)

    def callback_dispatch(self, o: Val, v: Val, equality: bool = False) -> Val:
        return calls_callback_dispatch(self, o, v, equality)

    def callback_body(self, o: Val, v: Val, equality: bool) -> None:
        return calls_callback_body(self, o, v, equality)

    def bound_callback_code(self, cls: str, t: str, ft: str, prefix: str, captured: bool = False) -> str:
        return calls_bound_callback_code(self, cls, t, ft, prefix, captured)

    def unbound_callback_code(self, cls: str, t: str, ft: str, captured: bool = False) -> str:
        return calls_unbound_callback_code(self, cls, t, ft, captured)

    def class_function_value(self, ci: ClassInfo, fl: str, e: Node, t: str) -> Val:
        return calls_class_function_value(self, ci, fl, e, t)

    def bind_callback(self, o: Val, t: str, own: str, code: str, raw: str) -> str:
        return calls_bind_callback(self, o, t, own, code, raw)

    def method_family(self, cls: str, method: str) -> str:
        return calls_method_family(self, cls, method)

    def callable_pat(self, a: Node) -> str:
        return calls_callable_pat(self, a)

    def pat_arg(self, v: Val, a: Node) -> Val:
        return calls_pat_arg(self, v, a)

    def adapter_ret(self, ft: str, ps: list[str]) -> str:
        return calls_adapter_ret(self, ft, ps)

    def class_value_named(self, c: str) -> bool:
        return class_values_class_value_named(self, c)

    def class_value_problem(self, c: str) -> str:
        return class_values_class_value_problem(self, c)

    def class_value(self, c: str) -> Val:
        return class_values_class_value(self, c)

    def class_value_static(self, c: str, mod: str, line: int) -> bool:
        return class_values_class_value_static(self, c, mod, line)

    def class_value_annotated(self, file: int) -> bool:
        return class_values_class_value_annotated(self, file)

    def class_value_box(self, v: Val) -> Val:
        return class_values_class_value_box(self, v)

    def class_value_isa(self, v: Val, t: str) -> str:
        return class_values_class_value_isa(self, v, t)

    def class_value_unbox(self, v: Val, t: str) -> Val:
        return class_values_class_value_unbox(self, v, t)

    def class_value_typed(self, v: Val, known: bool) -> bool:
        return class_values_class_value_typed(self, v, known)

    def class_value_kinds(self, c: str) -> list[str]:
        return class_values_class_value_kinds(self, c)

    def class_value_templates(self, top: str) -> list[str]:
        return class_values_class_value_templates(self, top)

    def class_value_bases(self, c: str, top: str) -> list[str]:
        return class_values_class_value_bases(self, c, top)

    def class_value_builtin(self, v: Val) -> Val:
        return class_values_class_value_builtin(self, v)

    def class_value_having(self, name: str, method: bool) -> list[str]:
        return class_values_class_value_having(self, name, method)

    def class_value_lacks(self, k: Val, name: str) -> None:
        class_values_class_value_lacks(self, k, name)

    def class_value_type(self, v: Val, known: bool) -> Val:
        return class_values_class_value_type(self, v, known)

    def class_value_builtin_record(self, name: str) -> str:
        return class_values_class_value_builtin_record(self, name)

    def class_value_chain(self, c: str, top: str) -> list[str]:
        return class_values_class_value_chain(self, c, top)

    def class_value_holds(self, t: str) -> bool:
        return class_values_class_value_holds(self, t)

    def class_value_objects(self, t: str) -> bool:
        return class_values_class_value_objects(self, t)

    def class_value_of(self, v: Val, known: bool) -> Val:
        return class_values_class_value_of(self, v, known)

    def class_value_name(self, v: Val, what: str) -> Val:
        return class_values_class_value_name(self, v, what)

    def class_value_asks(self, op: str, a: Val, b: Val) -> bool:
        return class_values_class_value_asks(self, op, a, b)

    def class_value_cmp(self, op: str, a: Val, b: Val) -> Val:
        return class_values_class_value_cmp(self, op, a, b)

    def class_value_is(self, k: Val, c: str) -> Val:
        return class_values_class_value_is(self, k, c)

    def class_value_sub(self, c: str, k: Val) -> Val:
        return class_values_class_value_sub(self, c, k)

    def class_value_isinst(self, v: Val, k: Val, known: bool) -> Val:
        return class_values_class_value_isinst(self, v, k, known)

    def class_value_issub(self, k: Val, t: Node) -> Val:
        return class_values_class_value_issub(self, k, t)

    def dyn_class_issub(self, klass: Val, t: Node) -> Val:
        return class_values_dyn_class_issub(self, klass, t)

    def dyn_class_object(self, v: Val) -> Val:
        return class_values_dyn_class_object(self, v)

    def class_value_held(self, v: Val) -> Val:
        return class_values_class_value_held(self, v)

    def class_value_union_typeof(self, t: Node) -> bool:
        return class_values_class_value_union_typeof(self, t)

    def class_value_dynamic(self, t: Node) -> bool:
        return class_values_class_value_dynamic(self, t)

    def class_value_call(self, c: Val, args: list[Node]) -> Val:
        return class_values_class_value_call(self, c, args)

    def class_value_attr(self, k: Val, name: str) -> Val:
        return class_values_class_value_attr(self, k, name)

    def class_value_method(self, k: Val, name: str, args: list[Node], want: str, resultsoft: bool) -> Val:
        return class_values_class_value_method(self, k, name, args, want, resultsoft)

    def call_callable(self, o: Val, args: list[Node]) -> Val:
        return calls_call_callable(self, o, args)

    def icall(self, code: str, env: str, vals: list[Val], rt: str) -> Val:
        return calls_icall(self, code, env, vals, rt)

    def call_value(self, v: Val, args: list[Node], want: str, resultsoft: bool = False) -> Val:
        return calls_call_value(self, v, args, want, resultsoft)

    def class_new(self, c: str, args: list[Node], want: str, resultsoft: bool = False, typeargs: str = "") -> Val:
        return calls_class_new(self, c, args, want, resultsoft, typeargs)

    def bound(self, s: str) -> bool:
        return calls_bound(self, s)

    def open_call(self, n: Node) -> bool:
        return calls_open_call(self, n)

    def ffi_at(self, n: Node) -> bool:
        return calls_ffi_at(self, n)

    def at_arg(self, n: Node, f: FnInfo, j: int, offs: dict[int, Val]) -> Val:
        return calls_at_arg(self, n, f, j, offs)

    def close_temp(self, n: Node, v: Val) -> None:
        return calls_close_temp(self, n, v)

    def open_(self, args: list[Node]) -> Val:
        return calls_open_(self, args)

    def method(self, o: Val, m: str, args: list[Node], want: str='', resultsoft: bool = False, quiet: bool = False, special: bool = False) -> Val:
        return calls_method(self, o, m, args, want, resultsoft, quiet, special)

    def unbound_call(self, tn: str, m: str, args: list[Node], want: str = "") -> Val:
        return calls_unbound_call(self, tn, m, args, want)

    def kw_record(self, names: list[str], vals: list[Val]) -> Val:
        return calls_kw_record(self, names, vals)

    def kw_method(self, o: Val, m: str, args: list[Node]) -> Val:
        return calls_kw_method(self, o, m, args)

    def kw_repr(self, v: Val) -> Val:
        return calls_kw_repr(self, v)

    def kw_list(self, v: Val) -> Val:
        return calls_kw_list(self, v)

    def kw_tuple(self, v: Val) -> Val:
        return calls_kw_tuple(self, v)

    def kw_dict(self, v: Val) -> Val:
        return calls_kw_dict(self, v)

    def method_value(self, o: Val, name: str, dropped: bool = False) -> Val:
        return calls_method_value(self, o, name, dropped)

    def replace(self, o: Val, args: list[Node]) -> Val:
        return calls_replace(self, o, args)

    def nt_new(self, c: str, vals: list[Val], want: str) -> Val:
        return calls_nt_new(self, c, vals, want)

    def nt_make(self, c: str, args: list[Node], want: str) -> Val:
        return calls_nt_make(self, c, args, want)

    def asdict(self, o: Val, args: list[Node]) -> Val:
        return calls_asdict(self, o, args)

    def dc_replace(self, args: list[Node]) -> Val:
        return calls_dc_replace(self, args)

    def new_obj(self, c: str) -> Val:
        return calls_new_obj(self, c)

    def init_result(self, v: Val) -> None:
        calls_init_result(self, v)

    def pcoerce(self, v: Val, t: str, f: FnInfo, j: int) -> Val:
        return calls_pcoerce(self, v, t, f, j)

    def scalar_call_types(self, f: FnInfo, args: list[Node]) -> list[str]:
        return calls_scalar_call_types(self, f, args)

    def call_fn(self, f: FnInfo, pre: list[Val], args: list[Node], want: str='', none: str='', cache: Val | None=None, direct: bool=False, resultsoft: bool = False, typeargs: str = "", unbound: bool = False, got: list[FnInfo] | None = None, quietret: bool = False, attribute: bool = False) -> Val:
        return calls_call_fn(self, f, pre, args, want, none, cache, direct, resultsoft, typeargs, unbound, got, quietret, attribute)

    def virtual_call(self, f: FnInfo, pre: list[Val], args: list[Node], want: str, none: str, resultsoft: bool = False, got: list[FnInfo] | None = None) -> Val:
        return calls_virtual_call(self, f, pre, args, want, none, resultsoft, got)

    def shared_dispatch(self, f: FnInfo, cs: list[ClassInfo], pre: list[Val], args: list[Node]) -> str:
        return calls_shared_dispatch(self, f, cs, pre, args)

    def dispatch_call(self, f: FnInfo, o: Val, values: list[Val], names: list[str], ret: str) -> Val:
        return calls_dispatch_call(self, f, o, values, names, ret)

    def fname(self, f: FnInfo) -> str:
        return calls_fname(self, f)

    def arity(self, f: FnInfo, npre: int, args: list[Node]) -> None:
        return calls_arity(self, f, npre, args)

    def arity_error(self, f: FnInfo, npre: int, args: list[Node]) -> str:
        return calls_arity_error(self, f, npre, args)

    def kw_type(self, f: FnInfo, name: str) -> str:
        return calls_kw_type(self, f, name)

    def dispatches(self, f: FnInfo, p: str) -> bool:
        return calls_dispatches(self, f, p)

    def tests(self, ns: list[Node], p: str) -> bool:
        return calls_tests(self, ns, p)

    def specialize(self, c: str, ts: list[str], given: dict[str, str], named: bool, lits: dict[str, Node], factory: bool = False, fresh: dict[str, str] | None = None) -> str:
        return templates_specialize(self, c, ts, given, named, lits, factory, fresh)

    def fresh_param(self, f: FnInfo, j: int, e: Node) -> str:
        return templates_fresh_param(self, f, j, e)

    def fresh_again(self, c: str) -> None:
        templates_fresh_again(self, c)

    def factory_types(self, ts: list[str]) -> list[str]:
        return templates_factory_types(self, ts)

    def factory_resolve(self, ts: list[str]) -> list[str]:
        return templates_factory_resolve(self, ts)

    def new_tag(self, s: ClassInfo) -> None:
        templates_new_tag(self, s)

    def member_spec(self, p: str, m: str) -> str:
        return templates_member_spec(self, p, m)

    def getattr_name(self, n: Node) -> str:
        return calls_getattr_name(self, n)

    def literal_class(self, c: str) -> bool:
        return templates_literal_class(self, c)

    def literal_args(self, f: FnInfo, args: list[Node]) -> dict[str, Node]:
        return templates_literal_args(self, f, args)

    def lit_context(self) -> bool:
        return templates_lit_context(self)

    def const_of(self, n: Node, env: dict[str, Node], live: bool) -> Node | None:
        return templates_const_of(self, n, env, live)

    def selector_key(self, f: FnInfo) -> str:
        return templates_selector_key(self, f)

    def selector_args(self, f: FnInfo, npre: int, args: list[Node], lits: dict[str, Node], fwd: dict[str, str]) -> str:
        return templates_selector_args(self, f, npre, args, lits, fwd)

    def selector_type(self, t: str, n: Node) -> str:
        return templates_selector_type(self, t, n)

    def selector_fail(self, a: str, b: str, marks: dict[str, str]) -> str:
        return templates_selector_fail(self, a, b, marks)

    def selector_const(self, n: Node) -> Node | None:
        return templates_selector_const(self, n)

    def const_fields(self, s: ClassInfo, init: FnInfo) -> None:
        return templates_const_fields(self, s, init)

    def names_tv(self, a: Node, tvs: list[str]) -> bool:
        return templates_names_tv(self, a, tvs)

    def bind(self, c: str, ts: list[str], given: dict[str, str]) -> dict[str, str]:
        return templates_bind(self, c, ts, given)

    def want_tvars(self, c: str, want: str) -> dict[str, str]:
        return templates_want_tvars(self, c, want)

    def constructor_unions(self, c: str, ts: list[str]) -> list[str]:
        return templates_constructor_unions(self, c, ts)

    def want_params(self, c: str, want: str) -> list[str]:
        return templates_want_params(self, c, want)

    def generic_hint(self, e: Node, t: str) -> str:
        return templates_generic_hint(self, e, t)

    def generic_ann(self, c: str, a: Node) -> str:
        return templates_generic_ann(self, c, a)

    def mapping_ann(self, t: str, v: Node) -> str:
        return templates_mapping_ann(self, t, v)

    def named_params(self, c: str, init: Node) -> list[str]:
        return templates_named_params(self, c, init)

    def named_param(self, a: Node) -> str:
        return templates_named_param(self, a)

    def match(self, a: Node, t: str, tv: dict[str, str], tvs: list[str], lexical: bool = False) -> str:
        return templates_match(self, a, t, tv, tvs, lexical)

    def match_key(self, a: Node, t: str, tv: dict[str, str], tvs: list[str], lexical: bool = False) -> str:
        return templates_match_key(self, a, t, tv, tvs, lexical)

    def match_items(self, xs: list[Node], ts: list[str], tv: dict[str, str], tvs: list[str], lexical: bool = False) -> str:
        return templates_match_items(self, xs, ts, tv, tvs, lexical)

    def fn_sig(self, t: str, lexical: bool = False) -> list[str]:
        return templates_fn_sig(self, t, lexical)

    def fn_typevar(self, f: FnInfo, name: str) -> str:
        return templates_fn_typevar(self, f, name)

    def instance(self, f: FnInfo, ts: list[str], nnp: list[str], want: str = "", resultsoft: bool = False, cmpfields: str = "", nullable_self: bool = False, lits: dict[str, Node] | None = None, fwd: dict[str, str] | None = None, frm: str = "", dflt: list[int] | None = None) -> FnInfo:
        return templates_instance(self, f, ts, nnp, want, resultsoft, cmpfields, nullable_self, lits, fwd, frm, dflt)

    def recursion_seed(self, f: FnInfo, g: FnInfo) -> str:
        return templates_recursion_seed(self, f, g)

    def recursion_hint(self, f: FnInfo, g: FnInfo) -> str:
        return templates_recursion_hint(self, f, g)

    def recursion_candidate(self, f: FnInfo, g: FnInfo) -> str:
        return templates_recursion_candidate(self, f, g)

    def dotted(self, n: Node) -> str:
        return builtins_dotted(self, n)

    def modattr(self, path: str) -> Val:
        return builtins_modattr(self, path)

    def builtin(self, name: str, args: list[Node], want: str, resultsoft: bool = False) -> Val:
        return builtins_builtin(self, name, args, want, resultsoft)

    def minmax_default(self, name: str, args: list[Node]) -> Val:
        return builtins_minmax_default(self, name, args)

    def vnode(self, v: Val) -> Node:
        return builtins_vnode(self, v)

    def key_check(self, key: Val, of: str) -> None:
        return builtins_key_check(self, key, of)

    def key_none(self, key: Val, et: str, use: str, of: str) -> str:
        return builtins_key_none(self, key, et, use, of)

    def key_free(self, t: str, use: str) -> bool:
        return builtins_key_free(self, t, use)

    def key_none_join(self, r: Val, lnone: str, xs: Val, vals: list[Val], name: str) -> Val:
        return builtins_key_none_join(self, r, lnone, xs, vals, name)

    def call_key(self, key: Val, x: Val) -> Val:
        return builtins_call_key(self, key, x)

    def callable_type(self, t: str) -> int:
        return builtins_callable_type(self, t)

    def callable_guard(self, st: Node, f: FnInfo) -> str:
        return statements_callable_guard(self, st, f)

    def keys_of(self, xs: Val, key: Val) -> Val:
        return builtins_keys_of(self, xs, key)

    def key_sort(self, xs: Val, key: Val, rev: str, taken: bool) -> None:
        return builtins_key_sort(self, xs, key, rev, taken)

    def key_minmax(self, xs: Val, key: Val, name: str) -> Val:
        return builtins_key_minmax(self, xs, key, name)

    def key_minmax2(self, vals: list[Val], key: Val, name: str) -> Val:
        return builtins_key_minmax2(self, vals, key, name)

    def key_minmax_next(self, o: Val, key: Val, name: str) -> Val:
        return builtins_key_minmax_next(self, o, key, name)

    def iter_object(self, t: str) -> bool:
        return builtins_iter_object(self, t)

    def anyall(self, v: Val, name: str) -> Val:
        return builtins_anyall(self, v, name)

    def stream_start(self, name: str, args: list[Node]) -> str:
        return builtins_stream_start(self, name, args)

    def reduce(self, name: str, args: list[Node], stt: str) -> Val:
        return builtins_reduce(self, name, args, stt)

    def comp_end(self, acc: str, comp: str) -> str:
        return builtins_comp_end(self, acc, comp)

    def neumaier(self, acc: str, comp: str, x: str) -> None:
        return builtins_neumaier(self, acc, comp, x)

    def sum_union_item(self, r: Reduce, v: Val) -> None:
        return builtins_sum_union_item(self, r, v)

    def sum_objects(self, t: str, stt: str) -> bool:
        return builtins_sum_objects(self, t, stt)

    def sum_object_item(self, r: Reduce, v: Val) -> None:
        return builtins_sum_object_item(self, r, v)

    def sum_object_end(self, r: Reduce) -> Val:
        return builtins_sum_object_end(self, r)

    def sum_union_end(self, r: Reduce) -> Val:
        return builtins_sum_union_end(self, r)

    def reduce_item(self, r: Reduce, e: Node) -> None:
        return builtins_reduce_item(self, r, e)

    def iterator_call(self, n: Node) -> bool:
        return builtins_iterator_call(self, n)

    def is_mapcall(self, n: Node) -> bool:
        return builtins_is_mapcall(self, n)

    def mapgen(self, n: Node) -> Node:
        return builtins_mapgen(self, n)

    def consume(self, n: Node, want: str, arg: IterArg | None=None, resultsoft: bool = False) -> Val:
        return builtins_consume(self, n, want, arg, resultsoft)

    def as_list(self, v: Val, name: str, into: Val | None = None, kind: str = "", fill: str = "") -> Val:
        return self.list_identity(builtins_as_list(self, v, name, into, kind, fill))

    def len_hint(self, v: Val) -> None:
        return builtins_len_hint(self, v)

    def obj_len_hint(self, v: Val, show: str) -> None:
        return builtins_obj_len_hint(self, v, show)

    def obj_into(self, items: Val, o: Val, kind: str, fill: str, node: Node | None = None) -> bool:
        return builtins_obj_into(self, items, o, kind, fill, node)

    def typed_list(self, v: Val, want: str) -> Val:
        return self.list_identity(builtins_typed_list(self, v, want))

    def reverse_arg(self, n: Node, name: str) -> str:
        return builtins_reverse_arg(self, n, name)

    def bytes_method(self, o: Val, m: str, args: list[Node]) -> Val:
        return builtins_bytes_method(self, o, m, args)

    def int_bytes(self, o: Val, m: str, args: list[Node]) -> Val:
        return builtins_int_bytes(self, o, m, args)

    def bkind(self, t: str) -> str:
        return builtin_bases_bkind(self, t)

    def bbase(self, t: str) -> str:
        return builtin_bases_bbase(self, t)

    def bdecays(self, t: str, own: list[str]) -> bool:
        return builtin_bases_bdecays(self, t, own)

    def bview(self, v: Val, sized: bool = False) -> Val:
        return builtin_bases_bview(self, v, sized)

    def bdecay(self, v: Val, own: list[str], sized: bool = False) -> Val:
        return builtin_bases_bdecay(self, v, own, sized)

    def bbuiltin(self, name: str, v: Val, n: int) -> Val:
        return builtin_bases_bbuiltin(self, name, v, n)

    def bcompared(self, op: str, a: Val, b: Val) -> list[Val]:
        return builtin_bases_bcompared(self, op, a, b)

    def bsearched(self, item: Val, a: Val) -> list[Val]:
        return builtin_bases_bsearched(self, item, a)

    def bcalled(self, op: str, t: str, side: int) -> bool:
        return builtin_bases_bcalled(self, op, t, side)

    def bkeeps(self, op: str, a: Val, b: Val) -> bool:
        return builtin_bases_bkeeps(self, op, a, b)

    def bkept(self, op: str, a: Val, b: Val) -> Val:
        return builtin_bases_bkept(self, op, a, b)

    def bstored(self, t: str, key: Node, vt: str) -> None:
        builtin_bases_bstored(self, t, key, vt)

    def bsuper(self, me: Val, m: str, args: list[Node]) -> Val:
        return builtin_bases_bsuper(self, me, m, args)

    def bearly(self, t: str) -> None:
        builtin_bases_bearly(self, t)

    def bfound(self, t: str, b: str) -> None:
        builtin_bases_bfound(self, t, b)

    def bfill(self, t: str, m: str, args: list[Node]) -> None:
        builtin_bases_bfill(self, t, m, args)

    def bitems(self, a: Node) -> str:
        return builtin_bases_bitems(self, a)

    def binit(self, o: Val) -> None:
        builtin_bases_binit(self, o)

    def bmake(self, c: str, args: list[Node]) -> Val:
        return builtin_bases_bmake(self, c, args)

    def bfrozen(self, c: str, args: list[Node]) -> Val:
        return builtin_bases_bfrozen(self, c, args)

    def bmissing(self, me: Val, key: Node) -> Val:
        return builtin_bases_bmissing(self, me, key)

    def bmissable(self, kt: str, dkt: str) -> bool:
        return builtin_bases_bmissable(self, kt, dkt)

    def struct_call(self, name: str, args: list[Node], want: str) -> Val | None:
        return structs_struct_call(self, name, args, want)

    def struct_format(self, a: Node) -> Node | None:
        return structs_struct_format(self, a)

    def struct_helper(self, f: str, args: list[Node]) -> Node:
        return structs_struct_helper(self, f, args)

    def struct_nodes(self, sf: StructFmt, bn: Node, base: Node | None) -> list[Node]:
        return structs_struct_nodes(self, sf, bn, base)

    def struct_pack(self, sf: StructFmt, args: list[Node]) -> Val:
        return structs_struct_pack(self, sf, args)

    def bytes_(self, args: list[Node]) -> Val:
        return builtins_bytes_(self, args)

    def reverse_val(self, r: Val, name: str) -> str:
        return builtins_reverse_val(self, r, name)

    def parse_expr(self, text: str) -> Node:
        return builtins_parse_expr(self, text)

    def print_(self, args: list[Node]) -> Val:
        return builtins_print_(self, args)

    def next_(self, args: list[Node], want: str) -> Val:
        return builtins_next_(self, args, want)

    def iter_(self, args: list[Node]) -> Val:
        return builtins_iter_(self, args)

    def iter_obj(self, name: str, vals: list[Val]) -> Val:
        return builtins_iter_obj(self, name, vals)

    def walk(self, name: str, args: list[Node]) -> Val:
        return builtins_walk(self, name, args)

    def ba_prim(self, name: str, args: list[Node]) -> Val:
        return builtins_ba_prim(self, name, args)

    def range_prim(self, name: str, args: list[Node]) -> Val:
        return builtins_range_prim(self, name, args)

    def range_fields(self, v: Val) -> list[str]:
        return builtins_range_fields(self, v)

    def complex_new(self, args: list[Node]) -> Val:
        return builtins_complex_new(self, args)

    def pwrite(self, fd: str, fv: str, s: str, fo: Val) -> None:
        return builtins_pwrite(self, fd, fv, s, fo)

    def bmethod(self, o: Val, m: str, args: list[Node], first: bool=False) -> Val:
        return builtins_bmethod(self, o, m, args, first)

    def none_special(self, o: Val, m: str, args: list[Node], want: str, resultsoft: bool, quiet: bool, special: bool) -> Val:
        return builtins_none_special(self, o, m, args, want, resultsoft, quiet, special)

    def update(self, o: Val, args: list[Node]) -> Val:
        return builtins_update(self, o, args)

    def tmethod(self, o: Val, m: str, args: list[Node]) -> Val:
        return builtins_tmethod(self, o, m, args)

    def vtuple_scan(self, o: Val, x: Val, span: list[Val], m: str) -> Val:
        return builtins_vtuple_scan(self, o, x, span, m)

    def dict_pairs(self, v: Val, want: str, found: str = "") -> Val:
        return builtins_dict_pairs(self, v, want, found)

    def isclose(self, args: list[Node]) -> Val:
        return builtins_isclose(self, args)

    def dyn_stream(self, name: str, it: Node, start: Node | None) -> Val:
        return builtins_dyn_stream(self, name, it, start)

    def dist_any(self, p: Val, q: Val) -> Val:
        return builtins_dist_any(self, p, q)

    def prod_item(self, s: Val, item: Val) -> Val:
        return builtins_prod_item(self, s, item)

    def prod_seq(self, xs: Val, s: Val) -> Val:
        return builtins_prod_seq(self, xs, s)

    def set_display(self, n: Node, want: str, folded: bool, returnctx: bool = False, resultsoft: bool = False) -> Val:
        return containers_set_display(self, n, want, folded, returnctx, resultsoft)

    def star_items(self, x: Node) -> Val:
        return containers_star_items(self, x)

    def star_display(self, n: Node, want: str) -> Val:
        return containers_star_display(self, n, want)

    def iter_elem(self, t: str) -> str:
        return containers_iter_elem(self, t)

    def vtuple_holds(self, t: str) -> bool:
        return containers_vtuple_holds(self, t)

    def siter(self, n: Node, et: str, what: str, resultsoft: bool = False, mode: str = "") -> Val:
        return containers_siter(self, n, et, what, resultsoft, mode)

    def sitems(self, v: Val, et: str, what: str, mode: str = "") -> Val:
        return containers_sitems(self, v, et, what, mode)

    def set_kind(self, et: str) -> str:
        return containers_set_kind(self, et)

    def emptyfs_pair(self, a: Val, b: Val) -> list[Val]:
        return containers_emptyfs_pair(self, a, b)

    def set_rekind(self, v: Val, et: str) -> Val:
        return containers_set_rekind(self, v, et)

    def set_some(self, v: Val) -> Val:
        return containers_set_some(self, v)

    def set_pair(self, a: Val, b: Val, w: str) -> list[Val]:
        return containers_set_pair(self, a, b, w)


    def supdate(self, s: str, v: Val, et: str) -> None:
        return containers_supdate(self, s, v, et)

    def sdiscard(self, ov: str, v: Val, et: str) -> None:
        return containers_sdiscard(self, ov, v, et)

    def sargs(self, o: Val, m: str, args: list[Node]) -> list[SetArg]:
        return containers_sargs(self, o, m, args)

    def stake(self, o: Val, m: str, x: SetArg) -> Val:
        return containers_stake(self, o, m, x)

    def sgen(self, o: Val, m: str, g: Node, arg: IterArg | None) -> Val:
        return containers_sgen(self, o, m, g, arg)

    def keys_list(self, v: Val) -> Val:
        return containers_keys_list(self, v)

    def set_new(self, name: str, args: list[Node], want: str, resultsoft: bool = False) -> Val:
        return containers_set_new(self, name, args, want, resultsoft)

    def setop(self, op: str, a: Val, b: Val) -> Val:
        return containers_setop(self, op, a, b)

    def smethod(self, o: Val, m: str, args: list[Node]) -> Val:
        return containers_smethod(self, o, m, args)

    def fromkeys(self, args: list[Node], want: str, resultsoft: bool = False) -> Val:
        return containers_fromkeys(self, args, want, resultsoft)

    def affix_any(self, tup: Val, m: str, av: list[str], base: str = "str") -> Val:
        return containers_affix_any(self, tup, m, av, base)

    def optdefault(self, d: Val, t: str) -> str:
        return containers_optdefault(self, d, t)

    def key_kind(self, kt: str, dictionary: bool = False, built: bool = False) -> str:
        return containers_key_kind(self, kt, dictionary, built)

    def key_class(self, t: str) -> bool:
        return containers_key_class(self, t)

    def key_items(self, t: str) -> bool:
        return containers_key_items(self, t)

    def key_problem(self, t: str) -> str:
        return containers_key_problem(self, t)

    def key_union(self, t: str) -> bool:
        return containers_key_union(self, t)

    def elem_problem(self, t: str) -> str:
        return containers_elem_problem(self, t)

    def hash_kind(self, c: str) -> str:
        return containers_hash_kind(self, c)

    def hash_classes(self, t: str) -> list[ClassInfo]:
        return containers_hash_classes(self, t)

    def hash_desc(self, t: str) -> str:
        return containers_hash_desc(self, t)

    def key_fx(self, kt: str) -> str:
        return containers_key_fx(self, kt)

    def key_repr(self, t: str) -> bool:
        return containers_key_repr(self, t)

    def obj_hash(self, v: Val) -> Val:
        return containers_obj_hash(self, v)

    def hash_value(self, v: Val) -> Val:
        return containers_hash_value(self, v)

    def hashable(self, t: str) -> bool:
        return containers_hashable(self, t)

    def hash_union(self, t: str) -> bool:
        return containers_hash_union(self, t)

    def hash_items(self, t: str) -> bool:
        return containers_hash_items(self, t)

    def union_hash(self, v: Val) -> Val:
        return containers_union_hash(self, v)

    def dkey(self, k: Val, kt: str) -> Val:
        return containers_dkey(self, k, kt)

    def bool_find(self, d: str, k: Val, key: str) -> str:
        return containers_bool_find(self, d, k, key)

    def int_any_lookup(self, d: Val, k: Val, get: bool) -> str:
        return containers_int_any_lookup(self, d, k, get)

    def int_key_entry(self, o: Val, k: Val, required: bool = False) -> str:
        return containers_int_key_entry(self, o, k, required)

    def dict_any_method(self, o: Val, m: str, args: list[Node]) -> Val:
        return containers_dict_any_method(self, o, m, args)

    def store_key(self, k: Val, kt: str) -> Val:
        return containers_store_key(self, k, kt)

    def store_elem(self, k: Val, et: str) -> Val:
        return containers_store_elem(self, k, et)

    def nonekey(self, k: Val, none: str, fn: str, av: list[str], x: str, kt: str, dt: str = "", t: str = "") -> str:
        return containers_nonekey(self, k, none, fn, av, x, kt, dt, t)

    def none_dkey(self, k: Val, kt: str) -> Val:
        return containers_none_dkey(self, k, kt)

    def keyed(self, k: Val, av: list[str]) -> list[str]:
        return containers_keyed(self, k, av)

    def none_arg(self, m: str, k: int) -> str:
        return containers_none_arg(self, m, k)

    def to_str(self, v: Val) -> Val:
        return containers_to_str(self, v)

    def obj_str(self, v: Val, m: str) -> Val:
        return containers_obj_str(self, v, m)

    def repr(self, v: Val) -> Val:
        return containers_repr(self, v)

    def ueq_type(self, t: str) -> bool:
        return unions_ueq_type(self, t)

    def object_union(self, t: str) -> bool:
        return unions_object_union(self, t)

    def scalar_union(self, t: str) -> bool:
        return unions_scalar_union(self, t)

    def cx_union(self, t: str) -> bool:
        return unions_cx_union(self, t)

    def num_union(self, t: str) -> bool:
        return unions_num_union(self, t)

    def value_union(self, t: str) -> bool:
        return unions_value_union(self, t)

    def tuple_union(self, t: str) -> bool:
        return unions_tuple_union(self, t)

    def uop(self, v: Val, op: str) -> Val:
        return unions_uop(self, v, op)

    def scalar_view(self, v: Val) -> Val:
        return unions_scalar_view(self, v)

    def uequal(self, op: str, a: Val, b: Val) -> Val:
        return unions_uequal(self, op, a, b)

    def unumeric(self, op: str, a: Val, b: Val, shown: str, unary: bool) -> Val:
        return union_arithmetic_unumeric(self, op, a, b, shown, unary)

    def unumeric_case(self, op: str, a: Val, b: Val, shown: str, unary: bool) -> Val:
        return union_arithmetic_unumeric_case(self, op, a, b, shown, unary)

    def reference_union(self, t: str) -> bool:
        return unions_reference_union(self, t)

    def umethod(self, o: Val, m: str, args: list[Node]) -> Val:
        return unions_umethod(self, o, m, args)

    def ureject(self, o: Val, keep: list[str], kind: str, text: str, none: str = "") -> Val:
        return unions_ureject(self, o, keep, kind, text, none)

    def uonly(self, o: Val, m: str, kind: str, text: str) -> Val:
        return unions_uonly(self, o, m, kind, text)

    def uiter_items(self, t: str) -> list[str]:
        return unions_uiter_items(self, t)

    def uiterable(self, v: Val, msg: str) -> Val:
        return unions_uiterable(self, v, msg)

    def useq_used(self, s: Val) -> str:
        return unions_useq_used(self, s)

    def useq_next(self, s: Val, pos: str, used: str, i: str, le: str) -> Val:
        return unions_useq_next(self, s, pos, used, i, le)

    def uvalue_method(self, o: Val, m: str, args: list[Node], want: str, resultsoft: bool) -> Val:
        return unions_uvalue_method(self, o, m, args, want, resultsoft)

    def uboxes(self, a: str, b: str) -> bool:
        return unions_uboxes(self, a, b)

    def umember_problem(self, t: str) -> str:
        return unions_umember_problem(self, t)

    def union_type(self, ts: list[str]) -> str:
        return unions_union_type(self, ts)

    def utag(self, t: str) -> int:
        return unions_utag(self, t)

    def ubox(self, v: Val, m: str, u: str) -> str:
        return unions_ubox(self, v, m, u)

    def uget(self, u: Val, m: str) -> Val:
        return unions_uget(self, u, m)

    def utest(self, u: Val, ms: list[str], may_none: bool) -> str:
        return unions_utest(self, u, ms, may_none)

    def to_union(self, v: Val, t: str, what: str) -> Val:
        return unions_to_union(self, v, t, what)

    def class_union(self, v: Val, nt: str) -> Val:
        return unions_class_union(self, v, nt)

    def union_base(self, v: Val, t: str) -> Val:
        return unions_union_base(self, v, t)

    def narrow_val(self, v: Val, nt: str) -> Val:
        return unions_narrow_val(self, v, nt)

    def unarrowed(self, v: Val) -> str:
        return unions_unarrowed(self, v)

    def path_key(self, n: Node) -> str:
        return unions_path_key(self, n)

    def path_void(self) -> None:
        return unions_path_void(self)

    def cell_void(self, names: dict[str, bool]) -> None:
        return unions_cell_void(self, names)

    def path_stamp(self, key: str) -> None:
        return unions_path_stamp(self, key)

    def path_event(self, i: Ins, kind: int) -> None:
        return unions_path_event(self, i, kind)

    def path_live(self, key: str, born: int, session: int) -> bool:
        return unions_path_live(self, key, born, session)

    def path_mark(self) -> int:
        return unions_path_mark(self)

    def path_undo(self, mark: int, keys: list[str], vals: list[int]) -> None:
        return unions_path_undo(self, mark, keys, vals)

    def path_redo(self, keys: list[str], vals: list[int]) -> None:
        return unions_path_redo(self, keys, vals)

    def path_read(self, n: Node, v: Val, born: int, block: str) -> None:
        return unions_path_read(self, n, v, born, block)

    def path_dominates(self, block: str) -> bool:
        return unions_path_dominates(self, block)

    def path_again(self, n: Node, key: str, v: Val) -> Val:
        return unions_path_again(self, n, key, v)

    def path_seen(self, n: Node) -> int:
        return unions_path_seen(self, n)

    def path_type(self, key: str, out: dict[str, str], t: str) -> str:
        return unions_path_type(self, key, out, t)

    def path_value(self, n: Node, key: str) -> Val:
        return unions_path_value(self, n, key)

    def narrows_path(self, n: Node, test: str, c: Node, truth: bool, out: dict[str, str]) -> None:
        return unions_narrows_path(self, n, test, c, truth, out)

    def narrows_paths(self, n: Node, truth: bool, out: dict[str, str]) -> None:
        return unions_narrows_paths(self, n, truth, out)

    def narrows_leaf(self, n: Node, truth: bool, out: dict[str, str]) -> None:
        return unions_narrows_leaf(self, n, truth, out)

    def uisinst(self, v: Val, c: Node) -> str:
        return unions_uisinst(self, v, c)

    def now_type(self, name: str) -> str:
        return unions_now_type(self, name)

    def isinst_narrow(self, t: str, c: Node, truth: bool) -> str:
        return unions_isinst_narrow(self, t, c, truth)

    def holds(self, t: str, vt: str) -> str:
        return unions_holds(self, t, vt)
