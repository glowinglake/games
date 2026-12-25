"""Engine singletons: Engine, OS, Input, InputMap, ProjectSettings, ResourceLoader, ResourceSaver, Performance, DisplayServer,
AudioServer, RenderingServer, ClassDB, Time, Marshalls. `get(name)` returns the (cached) instance.

Scripting helpers for tests (not Godot API): `Input.sim_key(keycode, pressed, physical=True)`, `Input.sim_mouse_button`,
`Input.sim_mouse_motion`, `Input.sim_joy_axis`, `Input.sim_reset()`.
"""
import os
import sys

from . import config
from .errors import GDError
from . import obj as _obj
from .obj import GDObject, Signal, Callable, pyname
from . import engine as E
from .engine import cls, register, API

tick_hooks = []           # callables fn(dt) -> bool (keep); the tree calls them at the end of each step (audio playback...)
_instances = {}


def pending_ticks():
    out = []
    for f in list(tick_hooks):
        def wrap(dt, f=f):
            if f(dt) is False:
                try:
                    tick_hooks.remove(f)
                except ValueError:
                    pass
        out.append(wrap)
    return out


def _M():
    from . import vec
    return vec


def get(name):
    s = _instances.get(name)
    if s is None:
        if name == "Time":
            from . import misc
            s = misc.Time
        elif name == "Marshalls":
            from . import misc
            s = misc.Marshalls
        else:
            c = cls(name)
            s = c()
        _instances[name] = s
    return s


def reset():
    for n in list(_instances):
        if n not in ("Time", "Marshalls"):
            del _instances[n]
    del tick_hooks[:]
    _PS_CACHE.clear()


def err(msg):
    """An ERR_FAIL_* style engine error: raised in strict mode, recorded otherwise."""
    if config.strict:
        raise GDError(msg)
    E.warnings.append(msg)


# ----------------------------------------------------------------------------------------------------------------
# ProjectSettings
# ----------------------------------------------------------------------------------------------------------------
_PS_CACHE = {}

_PS_DEFAULTS = {
    "display/window/size/viewport_width": 1152,
    "display/window/size/viewport_height": 648,
    "physics/common/physics_ticks_per_second": 60,
    "physics/common/max_physics_steps_per_frame": 8,
    "application/config/name": "",
    "rendering/scaling_3d/scale": 1.0,
    "rendering/scaling_3d/mode": 0,
    "audio/driver/mix_rate": 44100,
    "input_devices/pointing/emulate_touch_from_mouse": False,
}


def _parse_ini_value(s):
    from . import core
    s = s.strip()
    try:
        return core.str_to_var(s)
    except Exception:
        return s


def _load_project_settings():
    if _PS_CACHE:
        return _PS_CACHE
    root = config.res_root
    path = os.path.join(root, "project.godot")
    data = dict(_PS_DEFAULTS)
    if os.path.exists(path):
        sect = ""
        key = None
        buf = ""
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().split("\n")
        i = 0
        while i < len(lines):
            line = lines[i]
            i += 1
            st = line.strip()
            if not st or st.startswith(";"):
                continue
            if st.startswith("[") and st.endswith("]"):
                sect = st[1:-1]
                continue
            if "=" in st:
                k, v = st.split("=", 1)
                # multi-line values (braces/brackets/parentheses not closed)
                while (v.count("{") > v.count("}") or v.count("[") > v.count("]") or v.count("(") > v.count(")")) and i < len(lines):
                    v += "\n" + lines[i]
                    i += 1
                name = (sect + "/" + k.strip()) if sect and sect not in ("", ) else k.strip()
                data[name] = _parse_ini_value(v)
    _PS_CACHE.update(data)
    return _PS_CACHE


def window_size():
    ps = _load_project_settings()
    return _M().Vector2i(int(ps.get("display/window/size/viewport_width", 1152)), int(ps.get("display/window/size/viewport_height", 648)))


_Object = cls("Object")


class ProjectSettings(_Object):
    _gd_native = "ProjectSettings"

    def get_setting(self, name, default_value=None):
        ps = _load_project_settings()
        n = str(name)
        if n in ps:
            return ps[n]
        if default_value is None:
            err("Request for nonexistent project setting: '%s'." % n)
        return default_value

    def get_setting_with_override(self, name):
        return self.get_setting(name)

    def has_setting(self, name):
        return str(name) in _load_project_settings()

    def set_setting(self, name, value):
        ps = _load_project_settings()
        if value is None:
            ps.pop(str(name), None)
        else:
            ps[str(name)] = value

    def set_initial_value(self, name, value):
        pass

    def set_as_basic(self, name, basic):
        pass

    def set_restart_if_changed(self, name, restart):
        pass

    def add_property_info(self, hint):
        pass

    def get_order(self, name):
        return 0

    def set_order(self, name, position):
        pass

    def clear(self, name):
        _load_project_settings().pop(str(name), None)

    def globalize_path(self, path):
        p = str(path)
        if p.startswith("res://"):
            return os.path.join(config.res_root, p[6:])
        if p.startswith("user://"):
            from . import misc
            return os.path.join(misc._user_root(), p[7:]) if hasattr(misc, "_user_root") else os.path.join(config.user_root or "/tmp", p[7:])
        return p

    def localize_path(self, path):
        p = str(path)
        root = config.res_root.rstrip("/") + "/"
        if p.startswith(root):
            return "res://" + p[len(root):]
        return p

    def save(self):
        return 0

    def save_custom(self, file):
        return 0

    def load_resource_pack(self, pack, replace_files=True, offset=0):
        return False

    def get_global_class_list(self):
        from .containers import Array
        return Array()


register("ProjectSettings", ProjectSettings)


# ----------------------------------------------------------------------------------------------------------------
# Engine
# ----------------------------------------------------------------------------------------------------------------
class Engine(_Object):
    _gd_native = "Engine"

    def _gd_construct(self):
        _Object._gd_construct(self)
        d = self.__dict__
        d["time_scale"] = 1.0
        d["physics_ticks_per_second"] = int(_load_project_settings().get("physics/common/physics_ticks_per_second", 60))
        d["max_physics_steps_per_frame"] = int(_load_project_settings().get("physics/common/max_physics_steps_per_frame", 8))
        d["max_fps"] = 0
        d["physics_jitter_fix"] = 0.5
        d["print_error_messages"] = True
        d["print_to_stdout"] = True
        d["_singletons"] = {}

    def get_frames_per_second(self):
        t = E.tree
        if t is None:
            return 0.0
        dt = t.__dict__["_dt"]
        return 1.0 / dt if dt > 0 else 0.0

    def get_frames_drawn(self):
        t = E.tree
        return t.__dict__["_frame"] if t is not None else 0

    def get_process_frames(self):
        return self.get_frames_drawn()

    def get_physics_frames(self):
        t = E.tree
        return t.__dict__["_pframe"] if t is not None else 0

    def get_physics_interpolation_fraction(self):
        return 0.0

    def is_editor_hint(self):
        return False

    def is_in_physics_frame(self):
        t = E.tree
        return bool(t is not None and t.__dict__["_in_physics"])

    def get_main_loop(self):
        return E.tree

    def get_version_info(self):
        from .containers import Dictionary
        return Dictionary({"major": 4, "minor": 8, "patch": 0, "hex": 0x040800, "status": "stable", "build": "official",
                           "hash": "6b1d9928daae3867beddb1110a99468b4b09cf34", "timestamp": 0, "string": "4.8-stable (official)"})

    def get_architecture_name(self):
        return "arm64"

    def get_license_text(self):
        return ""

    def get_license_info(self):
        from .containers import Dictionary
        return Dictionary()

    def get_author_info(self):
        from .containers import Dictionary
        return Dictionary()

    def get_copyright_info(self):
        from .containers import Array
        return Array()

    def get_donor_info(self):
        from .containers import Dictionary
        return Dictionary()

    def get_script_language_count(self):
        return 1

    def get_script_language(self, index):
        return None

    def has_singleton(self, name):
        return str(name) in API.globals.singletons or str(name) in self.__dict__["_singletons"]

    def get_singleton(self, name):
        n = str(name)
        if n in self.__dict__["_singletons"]:
            return self.__dict__["_singletons"][n]
        if n in API.globals.singletons:
            return E.singleton(n)
        err("Failed to retrieve non-existent singleton '%s'." % n)
        return None

    def register_singleton(self, name, instance):
        self.__dict__["_singletons"][str(name)] = instance

    def unregister_singleton(self, name):
        self.__dict__["_singletons"].pop(str(name), None)

    def get_singleton_list(self):
        from .containers import PackedStringArray
        return PackedStringArray(list(API.globals.singletons))

    def register_script_language(self, language):
        return 0

    def unregister_script_language(self, language):
        return 0

    def is_printing_error_messages(self):
        return self.__dict__["print_error_messages"]


register("Engine", Engine)


# ----------------------------------------------------------------------------------------------------------------
# OS
# ----------------------------------------------------------------------------------------------------------------
class OS(_Object):
    _gd_native = "OS"

    def _gd_construct(self):
        _Object._gd_construct(self)
        self.__dict__["_loggers"] = []
        self.__dict__["_env"] = {}

    def get_name(self):
        return "macOS"

    def get_distribution_name(self):
        return "macOS"

    def get_version(self):
        return "26.0"

    def get_version_alias(self):
        return "macOS 26"

    def get_model_name(self):
        return "Mac"

    def is_debug_build(self):
        return True

    def has_feature(self, tag_name):
        return str(tag_name) in ("macos", "mac", "debug", "template_debug", "editor", "pc", "64", "arm64", "forward_plus", "standalone", "movie")

    def get_cmdline_args(self):
        from .containers import PackedStringArray
        return PackedStringArray(list(getattr(config, "cmdline_args", [])))

    def get_cmdline_user_args(self):
        from .containers import PackedStringArray
        return PackedStringArray(list(getattr(config, "cmdline_user_args", [])))

    def get_cmdline_raw_args(self):
        return self.get_cmdline_args()

    def get_environment(self, variable):
        return os.environ.get(str(variable), "") if str(variable) not in self.__dict__["_env"] else self.__dict__["_env"][str(variable)]

    def set_environment(self, variable, value):
        self.__dict__["_env"][str(variable)] = str(value)

    def unset_environment(self, variable):
        self.__dict__["_env"][str(variable)] = ""

    def has_environment(self, variable):
        return str(variable) in os.environ or str(variable) in self.__dict__["_env"]

    def get_processor_count(self):
        return 16

    def get_processor_name(self):
        return "Apple M3 Max"

    def get_executable_path(self):
        return "/Applications/Godot.app/Contents/MacOS/Godot"

    def get_user_data_dir(self):
        from . import misc
        return config.user_root or "/tmp/gdrt_user"

    def get_config_dir(self):
        return "/tmp/gdrt_config"

    def get_data_dir(self):
        return "/tmp/gdrt_data"

    def get_cache_dir(self):
        return "/tmp/gdrt_cache"

    def get_locale(self):
        return "en_US"

    def get_locale_language(self):
        return "en"

    def get_unique_id(self):
        return "gdsim"

    def get_static_memory_usage(self):
        return 100 << 20

    def get_static_memory_peak_usage(self):
        return 100 << 20

    def get_thread_caller_id(self):
        return 1

    def get_main_thread_id(self):
        return 1

    def is_userfs_persistent(self):
        return True

    def is_stdout_verbose(self):
        return False

    def is_sandboxed(self):
        return False

    def is_ok_left_and_cancel_right(self):
        return False

    def delay_msec(self, msec):
        if config.sim_time is not None:
            config.sim_time += msec / 1000.0

    def delay_usec(self, usec):
        if config.sim_time is not None:
            config.sim_time += usec / 1e6

    def shell_open(self, uri):
        return 0

    def shell_show_in_file_manager(self, file_or_dir_path, open_folder=True):
        return 0

    def execute(self, path, arguments, output=None, read_stderr=False, open_console=False):
        return -1

    def create_process(self, path, arguments, open_console=False):
        return -1

    def kill(self, pid):
        return 31

    def alert(self, text, title="Alert!"):
        pass

    def crash(self, message):
        raise GDError("OS.crash(): %s" % message)

    def request_permission(self, name):
        return True

    def request_permissions(self):
        return True

    def get_granted_permissions(self):
        from .containers import PackedStringArray
        return PackedStringArray()

    def get_keycode_string(self, code):
        from . import _generated_consts as C
        code = int(code)
        mods = ""
        base = code & 0x7FFFFF            # KeyModifierMask::CODE_MASK
        if code & (1 << 28):
            mods += "Ctrl+"
        if code & (1 << 26):
            mods += "Alt+"
        if code & (1 << 25):
            mods += "Shift+"
        if code & (1 << 27):
            mods += "Cmd+"
        names = _key_names()
        return mods + names.get(base, "(Unset)" if base == 0 else chr(base) if 32 <= base < 0x110000 else "(Unknown)")

    def find_keycode_from_string(self, string):
        names = _key_names()
        s = str(string)
        for k, v in names.items():
            if v.lower() == s.lower():
                return k
        return 0

    def get_connected_midi_inputs(self):
        from .containers import PackedStringArray
        return PackedStringArray()

    def add_logger(self, logger):
        self.__dict__["_loggers"].append(logger)

    def remove_logger(self, logger):
        if logger in self.__dict__["_loggers"]:
            self.__dict__["_loggers"].remove(logger)

    def move_to_trash(self, path):
        return 0

    def read_string_from_stdin(self, buffer_size=1024):
        return ""

    def get_video_adapter_driver_info(self):
        from .containers import PackedStringArray
        return PackedStringArray()

    def set_use_file_access_save_and_swap(self, enabled):
        pass

    def set_thread_name(self, name):
        return 0

    def get_system_dir(self, dir, shared_storage=True):
        return "/tmp"

    def get_restart_on_exit_arguments(self):
        from .containers import PackedStringArray
        return PackedStringArray()

    def set_restart_on_exit(self, restart, arguments=None):
        pass

    def is_restart_on_exit_set(self):
        return False

    def open_with_program(self, program_path, paths):
        return 0

    def get_entropy(self, size):
        from .containers import PackedByteArray
        return PackedByteArray([0] * int(size))

    def get_process_exit_code(self, pid):
        return -1

    def is_process_running(self, pid):
        return False

    def get_process_id(self):
        return os.getpid()


register("OS", OS)

_KEYS = {}


def _key_names():
    if _KEYS:
        return _KEYS
    from . import _generated_consts as C
    special = {"KEY_ESCAPE": "Escape", "KEY_TAB": "Tab", "KEY_BACKSPACE": "BackSpace", "KEY_ENTER": "Enter", "KEY_KP_ENTER": "Kp Enter",
               "KEY_INSERT": "Insert", "KEY_DELETE": "Delete", "KEY_PAUSE": "Pause", "KEY_PRINT": "Print", "KEY_HOME": "Home", "KEY_END": "End",
               "KEY_LEFT": "Left", "KEY_UP": "Up", "KEY_RIGHT": "Right", "KEY_DOWN": "Down", "KEY_PAGEUP": "PageUp", "KEY_PAGEDOWN": "PageDown",
               "KEY_SHIFT": "Shift", "KEY_CTRL": "Ctrl", "KEY_META": "Meta", "KEY_ALT": "Alt", "KEY_CAPSLOCK": "CapsLock", "KEY_SPACE": "Space"}
    for n, v in C.CONSTANTS.items():
        if n.startswith("KEY_") and n not in ("KEY_NONE", "KEY_SPECIAL", "KEY_CODE_MASK", "KEY_MODIFIER_MASK", "KEY_UNKNOWN"):
            if not isinstance(v, int):
                continue
            if n in special:
                _KEYS[v] = special[n]
            else:
                base = n[4:]
                if base.startswith("F") and base[1:].isdigit():
                    _KEYS[v] = base
                elif len(base) == 1:
                    _KEYS[v] = base
                elif base.startswith("KP_"):
                    _KEYS[v] = "Kp " + base[3:].title()
                else:
                    _KEYS[v] = base.replace("_", "").title() if len(base) > 1 else base
    return _KEYS


# ----------------------------------------------------------------------------------------------------------------
# Performance, ClassDB, ResourceLoader, ResourceSaver
# ----------------------------------------------------------------------------------------------------------------
class Performance(_Object):
    _gd_native = "Performance"

    def get_monitor(self, monitor):
        m = int(monitor)
        if m == 0:      # TIME_FPS
            return E.singleton("Engine").get_frames_per_second()
        if m in (1, 2, 3):
            return 0.0 if m != 1 else 0.0
        if m == 4:      # MEMORY_STATIC
            return float(100 << 20)
        if m == 8:      # OBJECT_COUNT
            return float(len(_obj._instances))
        if m == 10:     # OBJECT_NODE_COUNT
            t = E.tree
            return float(t.get_node_count()) if t is not None else 0.0
        return 0.0

    def add_custom_monitor(self, id, callable, arguments=None):
        self.__dict__.setdefault("_custom", {})[str(id)] = callable

    def remove_custom_monitor(self, id):
        self.__dict__.setdefault("_custom", {}).pop(str(id), None)

    def has_custom_monitor(self, id):
        return str(id) in self.__dict__.get("_custom", {})

    def get_custom_monitor(self, id):
        c = self.__dict__.get("_custom", {}).get(str(id))
        return c.call() if c is not None else 0.0

    def get_monitor_modification_time(self):
        return 0

    def get_custom_monitor_names(self):
        from .containers import Array
        return Array(self.__dict__.get("_custom", {}).keys())


register("Performance", Performance)


class ClassDB(_Object):
    _gd_native = "ClassDB"

    def class_exists(self, cls_name):
        return API.classes.get(str(cls_name)) is not None

    def get_class_list(self):
        from .containers import PackedStringArray
        return PackedStringArray(sorted(API.classes))

    def get_inheriters_from_class(self, cls_name):
        from .containers import PackedStringArray
        return PackedStringArray(sorted(n for n in API.classes if n != str(cls_name) and API.is_subclass(n, str(cls_name))))

    def get_parent_class(self, cls_name):
        from .string import StringName
        p = API.parent(str(cls_name))
        return StringName(p or "")

    def is_parent_class(self, cls_name, inherits):
        c = str(cls_name)
        return API.cls(c) is not None and API.is_subclass(c, str(inherits))

    def can_instantiate(self, cls_name):
        c = API.cls(str(cls_name))
        return c is not None and c.instantiable is not False

    def instantiate(self, cls_name):
        c = str(cls_name)
        if not self.can_instantiate(c):
            return None
        return cls(c)()

    def class_has_method(self, cls_name, method, no_inheritance=False):
        c = API.cls(str(cls_name))
        if c is None:
            return False
        if no_inheritance:
            return str(method) in c.methods
        r = API.find_member(str(cls_name), str(method))
        return r is not None and r[0] == "method"

    def class_has_signal(self, cls_name, signal):
        r = API.find_member(str(cls_name), str(signal))
        return r is not None and r[0] == "signal"

    def class_has_enum(self, cls_name, name, no_inheritance=False):
        r = API.find_member(str(cls_name), str(name))
        return r is not None and r[0] == "enum"

    def class_has_integer_constant(self, cls_name, name):
        r = API.find_member(str(cls_name), str(name))
        return r is not None and r[0] == "constant"

    def class_get_integer_constant(self, cls_name, name):
        r = API.find_member(str(cls_name), str(name))
        if r is None or r[0] != "constant":
            return 0
        return int(r[1].value)

    def class_get_property(self, object, property):
        return object.get(property)

    def class_set_property(self, object, property, value):
        object.set(property, value)
        return 0

    def class_get_property_default_value(self, cls_name, property):
        r = API.find_member(str(cls_name), str(property))
        if r is None or r[0] != "property":
            return None
        return E.parse_default(r[1].type, r[1].default)

    def is_class_enabled(self, cls_name):
        return self.class_exists(cls_name)

    def is_class_enum_bitfield(self, cls_name, enum, no_inheritance=False):
        return False


register("ClassDB", ClassDB)


class ResourceLoader(_Object):
    _gd_native = "ResourceLoader"

    def exists(self, path, type_hint=""):
        p = str(path)
        if p.startswith("res://"):
            return os.path.exists(os.path.join(config.res_root, p[6:]))
        return os.path.exists(p)

    def load(self, path, type_hint="", cache_mode=1):
        loader = _obj.loader_module()
        return loader.load(path)

    def load_threaded_request(self, path, type_hint="", use_sub_threads=False, cache_mode=1):
        self.__dict__.setdefault("_threaded", {})[str(path)] = None
        return 0

    def load_threaded_get_status(self, path, progress=None):
        return 3 if str(path) in self.__dict__.get("_threaded", {}) else 0

    def load_threaded_get(self, path):
        loader = _obj.loader_module()
        return loader.load(path)

    def has_cached(self, path):
        loader = _obj.loader_module()
        return str(path) in loader.cache

    def get_cached_ref(self, path):
        loader = _obj.loader_module()
        return loader.cache.get(str(path))

    def list_directory(self, directory_path):
        from .containers import PackedStringArray
        p = str(directory_path)
        fs = os.path.join(config.res_root, p[6:]) if p.startswith("res://") else p
        try:
            return PackedStringArray(sorted(os.listdir(fs)))
        except OSError:
            return PackedStringArray()

    def get_dependencies(self, path):
        from .containers import PackedStringArray
        return PackedStringArray()

    def get_recognized_extensions_for_type(self, type):
        from .containers import PackedStringArray
        return PackedStringArray(["tres", "res"])

    def add_resource_format_loader(self, format_loader, at_front=False):
        pass

    def set_abort_on_missing_resources(self, abort):
        pass


register("ResourceLoader", ResourceLoader)


class ResourceSaver(_Object):
    _gd_native = "ResourceSaver"

    def save(self, resource, path="", flags=0):
        self.__dict__.setdefault("_saved", []).append(str(path) or getattr(resource, "resource_path", ""))
        return 0

    def get_recognized_extensions(self, type):
        from .containers import PackedStringArray
        return PackedStringArray(["tres", "res"])


register("ResourceSaver", ResourceSaver)


# ----------------------------------------------------------------------------------------------------------------
# Input / InputMap / InputEvent
# ----------------------------------------------------------------------------------------------------------------
_UI_ACTIONS = ["ui_accept", "ui_select", "ui_cancel", "ui_focus_next", "ui_focus_prev", "ui_left", "ui_right", "ui_up", "ui_down",
               "ui_page_up", "ui_page_down", "ui_home", "ui_end", "ui_cut", "ui_copy", "ui_paste", "ui_undo", "ui_redo",
               "ui_text_completion_query", "ui_text_completion_accept", "ui_text_completion_replace", "ui_text_newline",
               "ui_text_newline_blank", "ui_text_newline_above", "ui_text_indent", "ui_text_dedent", "ui_text_backspace",
               "ui_text_backspace_word", "ui_text_backspace_word.macos", "ui_text_backspace_all_to_left",
               "ui_text_backspace_all_to_left.macos", "ui_text_delete", "ui_text_delete_word", "ui_text_delete_word.macos",
               "ui_text_delete_all_to_right", "ui_text_delete_all_to_right.macos", "ui_text_caret_left", "ui_text_caret_word_left",
               "ui_text_caret_right", "ui_text_caret_word_right", "ui_text_caret_up", "ui_text_caret_down", "ui_text_caret_line_start",
               "ui_text_caret_line_end", "ui_text_caret_page_up", "ui_text_caret_page_down", "ui_text_caret_document_start",
               "ui_text_caret_document_end", "ui_text_caret_add_below", "ui_text_caret_add_above", "ui_text_scroll_up",
               "ui_text_scroll_down", "ui_text_select_all", "ui_text_select_word_under_caret", "ui_text_add_selection_for_next_occurrence",
               "ui_text_skip_selection_for_next_occurrence", "ui_text_clear_carets_and_selection", "ui_text_toggle_insert_mode",
               "ui_menu", "ui_text_submit", "ui_graph_duplicate", "ui_graph_delete", "ui_filedialog_up_one_level",
               "ui_filedialog_refresh", "ui_filedialog_show_hidden", "ui_swap_input_direction", "ui_unicode_start"]

_MODS = {"shift_pressed": 1, "alt_pressed": 2, "ctrl_pressed": 4, "meta_pressed": 8}


def _ev_class(ev):
    return type(ev)._gd_native


_Resource = cls("Resource")


class InputEvent(_Resource):
    _gd_native = "InputEvent"

    def is_action(self, action, exact_match=False):
        return E.singleton("InputMap").event_is_action(self, action, exact_match)

    def is_action_pressed(self, action, allow_echo=False, exact_match=False):
        if not self.is_action(action, exact_match):
            return False
        if not getattr(self, "pressed", False):
            return False
        if getattr(self, "echo", False) and not allow_echo:
            return False
        return True

    def is_action_released(self, action, exact_match=False):
        return self.is_action(action, exact_match) and not getattr(self, "pressed", True)

    def get_action_strength(self, action, exact_match=False):
        if not self.is_action(action, exact_match):
            return 0.0
        n = _ev_class(self)
        if n == "InputEventJoypadMotion":
            return min(1.0, abs(self.axis_value))
        if n == "InputEventAction":
            return float(self.strength)
        return 1.0 if getattr(self, "pressed", False) else 0.0

    def is_pressed(self):
        return bool(getattr(self, "pressed", False))

    def is_released(self):
        return not getattr(self, "pressed", True)

    def is_echo(self):
        return bool(getattr(self, "echo", False))

    def is_match(self, event, exact_match=True):
        return E.singleton("InputMap")._ev_match(self, event, exact_match)

    def is_action_type(self):
        return _ev_class(self) in ("InputEventAction", "InputEventKey", "InputEventMouseButton", "InputEventJoypadButton", "InputEventJoypadMotion", "InputEventScreenTouch")

    def accumulate(self, with_event):
        return False

    def xformed_by(self, xform, local_ofs=None):
        return self

    def as_text(self):
        n = _ev_class(self)
        if n == "InputEventKey":
            code = self.physical_keycode if self.physical_keycode else self.keycode
            return E.singleton("OS").get_keycode_string(code | self._mod_bits()) + (" (Physical)" if self.physical_keycode and not self.keycode else "")
        return n

    def _mod_bits(self):
        b = 0
        if getattr(self, "shift_pressed", False):
            b |= 1 << 25
        if getattr(self, "alt_pressed", False):
            b |= 1 << 26
        if getattr(self, "meta_pressed", False):
            b |= 1 << 27
        if getattr(self, "ctrl_pressed", False):
            b |= 1 << 28
        return b

    def to_string(self):
        return "%s: %s" % (_ev_class(self), self.as_text())


register("InputEvent", InputEvent)


class InputMap(_Object):
    _gd_native = "InputMap"

    def _gd_construct(self):
        _Object._gd_construct(self)
        d = self.__dict__
        d["_actions"] = {}
        for a in _UI_ACTIONS:
            d["_actions"][a] = {"deadzone": 0.5, "events": []}
        ps = _load_project_settings()
        for k, v in ps.items():
            if k.startswith("input/"):
                dz = 0.2
                try:
                    dz = float(v.get("deadzone", 0.2))
                except Exception:
                    pass
                d["_actions"][k[6:]] = {"deadzone": dz, "events": []}

    def _a(self, action):
        a = self.__dict__["_actions"].get(str(action))
        if a is None:
            err('The InputMap action "%s" doesn\'t exist.' % action)
        return a

    def has_action(self, action):
        return str(action) in self.__dict__["_actions"]

    def get_actions(self):
        from .containers import Array
        from .string import StringName
        return Array([StringName(a) for a in self.__dict__["_actions"]])

    def add_action(self, action, deadzone=0.2):
        n = str(action)
        if n in self.__dict__["_actions"]:
            err('InputMap already has action "%s".' % n)
            return
        self.__dict__["_actions"][n] = {"deadzone": float(deadzone), "events": []}

    def erase_action(self, action):
        a = self._a(action)
        if a is not None:
            del self.__dict__["_actions"][str(action)]

    def action_set_deadzone(self, action, deadzone):
        a = self._a(action)
        if a is not None:
            a["deadzone"] = float(deadzone)

    def action_get_deadzone(self, action):
        a = self._a(action)
        return a["deadzone"] if a is not None else 0.0

    def action_add_event(self, action, event):
        a = self._a(action)
        if a is not None and event is not None and not any(e is event for e in a["events"]):
            a["events"].append(event)

    def action_has_event(self, action, event):
        a = self._a(action)
        return a is not None and any(self._ev_match(e, event, True) for e in a["events"])

    def action_erase_event(self, action, event):
        a = self._a(action)
        if a is not None:
            a["events"] = [e for e in a["events"] if not self._ev_match(e, event, True)]

    def action_erase_events(self, action):
        a = self._a(action)
        if a is not None:
            a["events"] = []

    def action_get_events(self, action):
        from .containers import Array
        a = self._a(action)
        return Array(a["events"]) if a is not None else Array()

    def load_from_project_settings(self):
        d = self.__dict__
        _PS_CACHE.clear()
        self._gd_construct()

    def event_is_action(self, event, action, exact_match=False):
        a = self._a(action)
        if a is None:
            return False
        return any(self._ev_match(e, event, exact_match) for e in a["events"]) or (
            _ev_class(event) == "InputEventAction" and str(event.action) == str(action))

    def _ev_match(self, mapped, event, exact):
        """Does `event` (what happened) match the mapped event `mapped`?"""
        if mapped is event:
            return True
        if mapped is None or event is None:
            return False
        n = _ev_class(mapped)
        if n != _ev_class(event):
            return False
        if n == "InputEventKey":
            mk = mapped.physical_keycode or mapped.keycode
            ek = event.physical_keycode or event.keycode
            if mapped.physical_keycode and event.physical_keycode:
                same = mapped.physical_keycode == event.physical_keycode
            elif mapped.keycode and event.keycode:
                same = mapped.keycode == event.keycode
            else:
                same = mk == ek and mk != 0
            if not same:
                return False
            return self._mods_ok(mapped, event, exact)
        if n == "InputEventMouseButton":
            return mapped.button_index == event.button_index and self._mods_ok(mapped, event, exact)
        if n == "InputEventJoypadButton":
            return mapped.button_index == event.button_index
        if n == "InputEventJoypadMotion":
            return mapped.axis == event.axis and (mapped.axis_value < 0) == (event.axis_value < 0)
        if n == "InputEventAction":
            return str(mapped.action) == str(event.action)
        return False

    def _mods_ok(self, mapped, event, exact):
        for m in _MODS:
            mv = bool(getattr(mapped, m, False))
            ev = bool(getattr(event, m, False))
            if exact:
                if mv != ev:
                    return False
            elif mv and not ev:
                return False
        return True


register("InputMap", InputMap)


class _ActionState:
    __slots__ = ("pressed", "strength", "p_frame", "pp_frame", "r_frame", "pr_frame")

    def __init__(self):
        self.pressed = False
        self.strength = 0.0
        self.p_frame = -1
        self.pp_frame = -1
        self.r_frame = -1
        self.pr_frame = -1


class Input(_Object):
    _gd_native = "Input"

    def _gd_construct(self):
        _Object._gd_construct(self)
        M = _M()
        d = self.__dict__
        d["_act"] = {}
        d["_keys"] = set()
        d["_pkeys"] = set()
        d["_mb"] = set()
        d["_jb"] = set()
        d["_jaxis"] = {}
        d["_mouse_pos"] = M.Vector2()
        d["_mouse_mode"] = 0
        d["_mouse_vel"] = M.Vector2()
        d["_joys"] = {}
        d["_mask"] = 0
        d["_cursor_shape"] = 0

    @property
    def _mouse_pos(self):
        return self.__dict__["_mouse_pos"]

    @_mouse_pos.setter
    def _mouse_pos(self, v):
        self.__dict__["_mouse_pos"] = v

    # ---- frames
    def _frames(self):
        t = E.tree
        if t is None:
            return 0, 0, False
        td = t.__dict__
        return td["_frame"], td["_pframe"], td["_in_physics"]

    def _begin_frame(self, frame, pframe_next):
        pass

    def _end_physics(self):
        pass

    def _end_frame(self):
        pass

    # ---- mouse mode
    @property
    def mouse_mode(self):
        return self.__dict__["_mouse_mode"]

    @mouse_mode.setter
    def mouse_mode(self, v):
        self.set_mouse_mode(v)

    def set_mouse_mode(self, mode):
        self.__dict__["_mouse_mode"] = int(mode)

    def get_mouse_mode(self):
        return self.__dict__["_mouse_mode"]

    @property
    def use_accumulated_input(self):
        return self.__dict__.get("_acc_in", True)

    @use_accumulated_input.setter
    def use_accumulated_input(self, v):
        self.__dict__["_acc_in"] = bool(v)

    @property
    def emulate_mouse_from_touch(self):
        return False

    @emulate_mouse_from_touch.setter
    def emulate_mouse_from_touch(self, v):
        pass

    @property
    def emulate_touch_from_mouse(self):
        return False

    @emulate_touch_from_mouse.setter
    def emulate_touch_from_mouse(self, v):
        pass

    def get_mouse_button_mask(self):
        m = 0
        for b in self.__dict__["_mb"]:
            m |= 1 << (b - 1)
        return m

    def get_last_mouse_velocity(self):
        return self.__dict__["_mouse_vel"]

    def get_last_mouse_screen_velocity(self):
        return self.__dict__["_mouse_vel"]

    def warp_mouse(self, position):
        self.__dict__["_mouse_pos"] = position

    def set_custom_mouse_cursor(self, image, shape=0, hotspot=None):
        pass

    def set_default_cursor_shape(self, shape=0):
        self.__dict__["_cursor_shape"] = int(shape)

    def get_current_cursor_shape(self):
        return self.__dict__["_cursor_shape"]

    def set_use_accumulated_input(self, enable):
        self.use_accumulated_input = enable

    def is_using_accumulated_input(self):
        return self.use_accumulated_input

    def flush_buffered_events(self):
        pass

    def vibrate_handheld(self, duration_ms=500, amplitude=-1.0):
        pass

    def start_joy_vibration(self, device, weak_magnitude, strong_magnitude, duration=0.0):
        pass

    def stop_joy_vibration(self, device):
        pass

    def get_gravity(self):
        return _M().Vector3(0.0, 0.0, 0.0)

    def get_accelerometer(self):
        return _M().Vector3(0.0, 0.0, 0.0)

    def get_magnetometer(self):
        return _M().Vector3(0.0, 0.0, 0.0)

    def get_gyroscope(self):
        return _M().Vector3(0.0, 0.0, 0.0)

    # ---- actions
    def _check(self, action):
        n = str(action)
        if n not in E.singleton("InputMap").__dict__["_actions"]:
            err('The InputMap action "%s" doesn\'t exist.' % n)
            return None
        return n

    def action_press(self, action, strength=1.0):
        n = str(action)
        self._press_name(n, float(strength))

    def action_release(self, action):
        self._release_name(str(action))

    def _st(self, n):
        a = self.__dict__["_act"].get(n)
        if a is None:
            a = self.__dict__["_act"][n] = _ActionState()
        return a

    def _press_name(self, n, strength=1.0):
        a = self._st(n)
        f, pf, _ = self._frames()
        if not a.pressed:
            a.p_frame = f + 1
            a.pp_frame = pf + 1
        a.pressed = True
        a.strength = strength

    def _release_name(self, n):
        a = self._st(n)
        f, pf, _ = self._frames()
        if a.pressed:
            a.r_frame = f + 1
            a.pr_frame = pf + 1
        a.pressed = False
        a.strength = 0.0

    def is_action_pressed(self, action, exact_match=False):
        n = self._check(action)
        if n is None:
            return False
        return self._st(n).pressed

    def is_action_just_pressed(self, action, exact_match=False):
        n = self._check(action)
        if n is None:
            return False
        a = self._st(n)
        f, pf, phys = self._frames()
        if not a.pressed:
            return False
        return a.pp_frame == pf if phys else a.p_frame == f

    def is_action_just_released(self, action, exact_match=False):
        n = self._check(action)
        if n is None:
            return False
        a = self._st(n)
        f, pf, phys = self._frames()
        if a.pressed:
            return False
        return a.pr_frame == pf if phys else a.r_frame == f

    def get_action_strength(self, action, exact_match=False):
        n = self._check(action)
        if n is None:
            return 0.0
        a = self._st(n)
        if not a.pressed:
            return 0.0
        dz = E.singleton("InputMap").action_get_deadzone(n)
        s = a.strength
        return s

    def get_action_raw_strength(self, action, exact_match=False):
        n = self._check(action)
        if n is None:
            return 0.0
        a = self._st(n)
        return a.strength if a.pressed else 0.0

    def get_axis(self, negative_action, positive_action):
        return self.get_action_strength(positive_action) - self.get_action_strength(negative_action)

    def get_vector(self, negative_x, positive_x, negative_y, positive_y, deadzone=-1.0):
        M = _M()
        if deadzone < 0.0:
            im = E.singleton("InputMap")
            dzs = [im.action_get_deadzone(a) for a in (negative_x, positive_x, negative_y, positive_y) if self._check(a) is not None]
            deadzone = sum(dzs) / 4.0 if dzs else 0.2
        v = M.Vector2(self.get_action_raw_strength(positive_x) - self.get_action_raw_strength(negative_x),
                      self.get_action_raw_strength(positive_y) - self.get_action_raw_strength(negative_y))
        ln = v.length()
        if ln <= deadzone:
            return M.Vector2()
        if ln > 1.0:
            return v / ln
        return v.normalized() * ((ln - deadzone) / (1.0 - deadzone))

    def is_anything_pressed(self):
        d = self.__dict__
        return bool(d["_keys"] or d["_pkeys"] or d["_mb"] or d["_jb"] or any(a.pressed for a in d["_act"].values()))

    def is_key_pressed(self, keycode):
        return int(keycode) in self.__dict__["_keys"]

    def is_physical_key_pressed(self, keycode):
        return int(keycode) in self.__dict__["_pkeys"]

    def is_key_label_pressed(self, keycode):
        return int(keycode) in self.__dict__["_keys"]

    def is_mouse_button_pressed(self, button):
        return int(button) in self.__dict__["_mb"]

    def is_joy_button_pressed(self, device, button):
        return (int(device), int(button)) in self.__dict__["_jb"]

    def get_joy_axis(self, device, axis):
        return self.__dict__["_jaxis"].get((int(device), int(axis)), 0.0)

    def get_joy_name(self, device):
        return self.__dict__["_joys"].get(int(device), "")

    def get_joy_guid(self, device):
        return ""

    def get_joy_info(self, device):
        from .containers import Dictionary
        return Dictionary()

    def is_joy_known(self, device):
        return int(device) in self.__dict__["_joys"]

    def get_connected_joypads(self):
        from .containers import Array
        return Array(sorted(self.__dict__["_joys"]))

    def add_joy_mapping(self, mapping, update_existing=False):
        pass

    def remove_joy_mapping(self, guid):
        pass

    def get_joy_vibration_strength(self, device):
        return _M().Vector2()

    def get_joy_vibration_duration(self, device):
        return 0.0

    def set_joy_light(self, device, color):
        pass

    def set_gravity(self, v):
        pass

    def set_accelerometer(self, v):
        pass

    def set_gyroscope(self, v):
        pass

    def set_magnetometer(self, v):
        pass

    def parse_input_event(self, event):
        d = self.__dict__
        n = _ev_class(event)
        im = E.singleton("InputMap")
        if n == "InputEventKey":
            pressed = bool(event.pressed)
            if event.keycode:
                (d["_keys"].add if pressed else d["_keys"].discard)(int(event.keycode))
            if event.physical_keycode:
                (d["_pkeys"].add if pressed else d["_pkeys"].discard)(int(event.physical_keycode))
        elif n == "InputEventMouseButton":
            (d["_mb"].add if event.pressed else d["_mb"].discard)(int(event.button_index))
            d["_mouse_pos"] = event.position
        elif n == "InputEventMouseMotion":
            d["_mouse_pos"] = event.position
            d["_mouse_vel"] = event.velocity
        elif n == "InputEventJoypadButton":
            key = (int(event.device), int(event.button_index))
            (d["_jb"].add if event.pressed else d["_jb"].discard)(key)
        elif n == "InputEventJoypadMotion":
            d["_jaxis"][(int(event.device), int(event.axis))] = float(event.axis_value)
        # actions
        if n == "InputEventAction":
            if event.pressed:
                self._press_name(str(event.action), float(event.strength))
            else:
                self._release_name(str(event.action))
        else:
            for an, a in im.__dict__["_actions"].items():
                if any(im._ev_match(e, event, False) for e in a["events"]):
                    if n == "InputEventJoypadMotion":
                        if abs(event.axis_value) >= a["deadzone"]:
                            self._press_name(an, min(1.0, abs(event.axis_value)))
                        else:
                            self._release_name(an)
                    elif getattr(event, "pressed", False):
                        if getattr(event, "echo", False):
                            continue
                        self._press_name(an, 1.0)
                    elif hasattr(event, "pressed"):
                        self._release_name(an)
        t = E.tree
        if t is not None:
            t._dispatch_input(event)

    # ---- sim helpers (not Godot API)
    def sim_key(self, keycode, pressed=True, physical=True, **mods):
        ev = cls("InputEventKey")()
        if physical:
            ev.physical_keycode = int(keycode)
            ev.keycode = int(keycode)
        else:
            ev.keycode = int(keycode)
        ev.pressed = bool(pressed)
        for k, v in mods.items():
            setattr(ev, k, v)
        self.parse_input_event(ev)
        return ev

    def sim_mouse_button(self, index, pressed=True, position=None):
        ev = cls("InputEventMouseButton")()
        ev.button_index = int(index)
        ev.pressed = bool(pressed)
        ev.position = position if position is not None else self.__dict__["_mouse_pos"]
        self.parse_input_event(ev)
        return ev

    def sim_mouse_motion(self, position, relative=None):
        ev = cls("InputEventMouseMotion")()
        ev.position = position
        if relative is not None:
            ev.relative = relative
        self.parse_input_event(ev)
        return ev

    def sim_joy_axis(self, axis, value, device=0):
        self.__dict__["_joys"].setdefault(int(device), "Sim Pad")
        ev = cls("InputEventJoypadMotion")()
        ev.device = int(device)
        ev.axis = int(axis)
        ev.axis_value = float(value)
        self.parse_input_event(ev)
        return ev

    def sim_joy_button(self, button, pressed=True, device=0):
        self.__dict__["_joys"].setdefault(int(device), "Sim Pad")
        ev = cls("InputEventJoypadButton")()
        ev.device = int(device)
        ev.button_index = int(button)
        ev.pressed = bool(pressed)
        self.parse_input_event(ev)
        return ev

    def sim_reset(self):
        self._gd_construct()


register("Input", Input)


# ----------------------------------------------------------------------------------------------------------------
# DisplayServer, AudioServer, RenderingServer
# ----------------------------------------------------------------------------------------------------------------
class DisplayServer(_Object):
    _gd_native = "DisplayServer"

    def _gd_construct(self):
        _Object._gd_construct(self)
        M = _M()
        d = self.__dict__
        d["_wmode"] = 0
        d["_flags"] = {}
        d["_vsync"] = 1
        d["_wsize"] = window_size()
        d["_wpos"] = M.Vector2i(0, 0)
        d["_clip"] = ""
        d["_cursor"] = 0

    def get_name(self):
        return "headless-sim"

    def get_screen_count(self):
        return 1

    def get_primary_screen(self):
        return 0

    def get_keyboard_focus_screen(self):
        return 0

    def screen_get_size(self, screen=-1):
        return _M().Vector2i(2560, 1440)

    def screen_get_position(self, screen=-1):
        return _M().Vector2i(0, 0)

    def screen_get_usable_rect(self, screen=-1):
        return _M().Rect2i(0, 0, 2560, 1440)

    def screen_get_dpi(self, screen=-1):
        return 220

    def screen_get_scale(self, screen=-1):
        return 2.0

    def screen_get_refresh_rate(self, screen=-1):
        return 120.0

    def window_set_mode(self, mode, window_id=0):
        self.__dict__["_wmode"] = int(mode)

    def window_get_mode(self, window_id=0):
        return self.__dict__["_wmode"]

    def window_set_flag(self, flag, enabled, window_id=0):
        self.__dict__["_flags"][int(flag)] = bool(enabled)

    def window_get_flag(self, flag, window_id=0):
        return self.__dict__["_flags"].get(int(flag), False)

    def window_set_vsync_mode(self, vsync_mode, window_id=0):
        self.__dict__["_vsync"] = int(vsync_mode)

    def window_get_vsync_mode(self, window_id=0):
        return self.__dict__["_vsync"]

    def window_set_size(self, size, window_id=0):
        self.__dict__["_wsize"] = size

    def window_get_size(self, window_id=0):
        return self.__dict__["_wsize"]

    def window_get_size_with_decorations(self, window_id=0):
        return self.__dict__["_wsize"]

    def window_set_position(self, position, window_id=0):
        self.__dict__["_wpos"] = position

    def window_get_position(self, window_id=0):
        return self.__dict__["_wpos"]

    def window_get_current_screen(self, window_id=0):
        return 0

    def window_set_current_screen(self, screen, window_id=0):
        pass

    def window_set_title(self, title, window_id=0):
        self.__dict__["_title"] = str(title)

    def window_is_focused(self, window_id=0):
        return True

    def window_get_active_popup(self):
        return -1

    def clipboard_set(self, clipboard):
        self.__dict__["_clip"] = str(clipboard)

    def clipboard_get(self):
        return self.__dict__["_clip"]

    def cursor_set_shape(self, shape):
        self.__dict__["_cursor"] = int(shape)

    def cursor_get_shape(self):
        return self.__dict__["_cursor"]

    def keyboard_get_keycode_from_physical(self, keycode):
        return int(keycode)

    def keyboard_get_label_from_physical(self, keycode):
        return int(keycode)

    def keyboard_get_current_layout(self):
        return 0

    def mouse_get_position(self):
        p = E.singleton("Input").__dict__["_mouse_pos"]
        return _M().Vector2i(int(p.x), int(p.y))

    def mouse_get_mode(self):
        return E.singleton("Input").mouse_mode

    def mouse_set_mode(self, mouse_mode):
        E.singleton("Input").mouse_mode = mouse_mode

    def is_touchscreen_available(self):
        return False

    def has_feature(self, feature):
        return False

    def get_swap_cancel_ok(self):
        return False

    def is_dark_mode(self):
        return False

    def tts_is_speaking(self):
        return False

    def virtual_keyboard_get_height(self):
        return 0

    def get_display_cutouts(self):
        from .containers import Array
        return Array()

    def get_display_safe_area(self):
        return _M().Rect2i(0, 0, 2560, 1440)

    def process_events(self):
        pass

    def force_process_and_drop_events(self):
        pass


register("DisplayServer", DisplayServer)


class AudioServer(_Object):
    _gd_native = "AudioServer"

    def _gd_construct(self):
        _Object._gd_construct(self)
        self.__dict__["_buses"] = [{"name": "Master", "volume_db": 0.0, "send": "", "mute": False, "solo": False, "bypass": False, "effects": []}]
        self.__dict__["_mix"] = 44100.0

    def _bus(self, i):
        b = self.__dict__["_buses"]
        i = int(i)
        if i < 0 or i >= len(b):
            err("Index bus_index = %d is out of bounds (buses.size() = %d)." % (i, len(b)))
            return None
        return b[i]

    @property
    def bus_count(self):
        return len(self.__dict__["_buses"])

    @bus_count.setter
    def bus_count(self, v):
        b = self.__dict__["_buses"]
        v = max(1, int(v))
        while len(b) < v:
            b.append({"name": "New Bus" if len(b) == 1 else "New Bus %d" % len(b), "volume_db": 0.0, "send": "Master", "mute": False, "solo": False,
                      "bypass": False, "effects": []})
        del b[v:]

    def get_bus_count(self):
        return self.bus_count

    def set_bus_count(self, amount):
        self.bus_count = amount

    def add_bus(self, at_position=-1):
        b = self.__dict__["_buses"]
        nb = {"name": "New Bus" if len(b) == 1 else "New Bus %d" % len(b), "volume_db": 0.0, "send": "Master", "mute": False, "solo": False,
              "bypass": False, "effects": []}
        if at_position < 0 or at_position >= len(b):
            b.append(nb)
        else:
            b.insert(max(1, at_position), nb)

    def remove_bus(self, index):
        b = self._bus(index)
        if b is not None and int(index) > 0:
            del self.__dict__["_buses"][int(index)]

    def set_bus_name(self, bus_idx, name):
        b = self._bus(bus_idx)
        if b is not None:
            b["name"] = str(name)

    def get_bus_name(self, bus_idx):
        b = self._bus(bus_idx)
        return b["name"] if b is not None else ""

    def get_bus_index(self, bus_name):
        for i, b in enumerate(self.__dict__["_buses"]):
            if b["name"] == str(bus_name):
                return i
        return -1

    def set_bus_volume_db(self, bus_idx, volume_db):
        b = self._bus(bus_idx)
        if b is not None:
            b["volume_db"] = float(volume_db)

    def get_bus_volume_db(self, bus_idx):
        b = self._bus(bus_idx)
        return b["volume_db"] if b is not None else 0.0

    def set_bus_send(self, bus_idx, send):
        b = self._bus(bus_idx)
        if b is not None:
            b["send"] = str(send)

    def get_bus_send(self, bus_idx):
        from .string import StringName
        b = self._bus(bus_idx)
        return StringName(b["send"] if b is not None else "")

    def set_bus_mute(self, bus_idx, enable):
        b = self._bus(bus_idx)
        if b is not None:
            b["mute"] = bool(enable)

    def is_bus_mute(self, bus_idx):
        b = self._bus(bus_idx)
        return b["mute"] if b is not None else False

    def set_bus_solo(self, bus_idx, enable):
        b = self._bus(bus_idx)
        if b is not None:
            b["solo"] = bool(enable)

    def is_bus_solo(self, bus_idx):
        b = self._bus(bus_idx)
        return b["solo"] if b is not None else False

    def set_bus_bypass_effects(self, bus_idx, enable):
        b = self._bus(bus_idx)
        if b is not None:
            b["bypass"] = bool(enable)

    def is_bus_bypassing_effects(self, bus_idx):
        b = self._bus(bus_idx)
        return b["bypass"] if b is not None else False

    def add_bus_effect(self, bus_idx, effect, at_position=-1):
        b = self._bus(bus_idx)
        if b is None:
            return
        if at_position < 0:
            b["effects"].append({"effect": effect, "enabled": True})
        else:
            b["effects"].insert(at_position, {"effect": effect, "enabled": True})

    def remove_bus_effect(self, bus_idx, effect_idx):
        b = self._bus(bus_idx)
        if b is not None and 0 <= effect_idx < len(b["effects"]):
            del b["effects"][effect_idx]

    def get_bus_effect_count(self, bus_idx):
        b = self._bus(bus_idx)
        return len(b["effects"]) if b is not None else 0

    def get_bus_effect(self, bus_idx, effect_idx):
        b = self._bus(bus_idx)
        if b is None or not (0 <= effect_idx < len(b["effects"])):
            return None
        return b["effects"][effect_idx]["effect"]

    def set_bus_effect_enabled(self, bus_idx, effect_idx, enabled):
        b = self._bus(bus_idx)
        if b is not None and 0 <= effect_idx < len(b["effects"]):
            b["effects"][effect_idx]["enabled"] = bool(enabled)

    def is_bus_effect_enabled(self, bus_idx, effect_idx):
        b = self._bus(bus_idx)
        return bool(b is not None and 0 <= effect_idx < len(b["effects"]) and b["effects"][effect_idx]["enabled"])

    def swap_bus_effects(self, bus_idx, effect_idx, by_effect_idx):
        b = self._bus(bus_idx)
        if b is not None:
            e = b["effects"]
            if not (0 <= effect_idx < len(e) and 0 <= by_effect_idx < len(e)):
                err("Effect index is out of range.")
                return
            e[effect_idx], e[by_effect_idx] = e[by_effect_idx], e[effect_idx]

    def move_bus(self, index, to_index):
        b = self.__dict__["_buses"]
        x = b.pop(int(index))
        b.insert(int(to_index), x)

    def get_mix_rate(self):
        return self.__dict__["_mix"]

    def get_output_latency(self):
        return 0.015

    def get_time_since_last_mix(self):
        return 0.0

    def get_time_to_next_mix(self):
        return 0.0

    def get_speaker_mode(self):
        return 0

    def get_output_device_list(self):
        from .containers import PackedStringArray
        return PackedStringArray(["Default"])

    def get_output_device(self):
        return "Default"

    def get_input_device_list(self):
        from .containers import PackedStringArray
        return PackedStringArray()

    def get_bus_peak_volume_left_db(self, bus_idx, channel):
        return -200.0

    def get_bus_peak_volume_right_db(self, bus_idx, channel):
        return -200.0

    def is_bus_channel_active(self, bus_idx, channel):
        return False

    def generate_bus_layout(self):
        return cls("AudioBusLayout")()

    def set_bus_layout(self, bus_layout):
        pass

    def lock(self):
        pass

    def unlock(self):
        pass


register("AudioServer", AudioServer)


class RenderingServer(_Object):
    _gd_native = "RenderingServer"

    def _gd_construct(self):
        _Object._gd_construct(self)
        d = self.__dict__
        d["_globals"] = {}
        d["_rid"] = 1000

    def _new_rid(self):
        from .globals import RID
        d = self.__dict__
        d["_rid"] += 1
        return RID(d["_rid"])

    def global_shader_parameter_set(self, name, value):
        self.__dict__["_globals"][str(name)] = value

    def global_shader_parameter_set_override(self, name, value):
        self.__dict__["_globals"][str(name)] = value

    def global_shader_parameter_get(self, name):
        return self.__dict__["_globals"].get(str(name))

    def global_shader_parameter_add(self, name, type, default_value, ):
        self.__dict__["_globals"][str(name)] = default_value

    def global_shader_parameter_remove(self, name):
        self.__dict__["_globals"].pop(str(name), None)

    def global_shader_parameter_get_list(self):
        from .containers import Array
        return Array(self.__dict__["_globals"].keys())

    def get_rendering_device(self):
        return None

    def get_video_adapter_name(self):
        return "Apple M3 Max"

    def get_video_adapter_vendor(self):
        return "Apple"

    def get_video_adapter_type(self):
        return 1

    def get_video_adapter_api_version(self):
        return "Metal"

    def force_draw(self, swap_buffers=True, frame_step=0.0):
        pass

    def force_sync(self):
        pass

    def get_frame_setup_time_cpu(self):
        return 0.0

    def get_white_texture(self):
        return self._new_rid()

    def set_default_clear_color(self, color):
        self.__dict__["_clear"] = color

    def has_feature(self, feature):
        return False

    def is_on_render_thread(self):
        return True

    def call_on_render_thread(self, callable):
        callable.call()

    def viewport_set_scaling_3d_scale(self, viewport, scale):
        pass

    def viewport_set_scaling_3d_mode(self, viewport, scale):
        pass

    def request_frame_drawn_callback(self, callable):
        callable.call()

    def free_rid(self, rid):
        pass

    def has_os_feature(self, feature):
        return False


# every `*_create` method of the server returns a fresh RID
for _n, _m_ in API.classes["RenderingServer"].methods.items():
    if _n.endswith("_create") or _n.endswith("_allocate") or _n.startswith("_") is False and _m_.ret == "RID" and "get" not in _n:
        if _n in RenderingServer.__dict__:
            continue

        def _mk(nm, m=_m_):
            def f(self, *a):
                return self._new_rid()
            f.__name__ = nm
            return f
        setattr(RenderingServer, _n, _mk(_n))
register("RenderingServer", RenderingServer)
