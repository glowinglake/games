"""Python stubs of the Godot engine classes that the UI code uses, plus Python-native stand-ins for
GameData / Controls / AudioBus (used when no .gd file defines them).

Rules for stubs: every property is declared in `_g_props` (so the translator resolves bare names in subclasses),
internal helpers start with `_g_`, unknown ALL_CAPS attributes return a stable dummy int (reported at the end)."""
import json as _json
import math
import os
import shutil
import time as _time

from PIL import Image as PILImage

from . import fonts
from . import rt
from .rt import GDError, State, Callable, dummy_const, g_str
from .values import (Vector2, Vector2i, Vector3, Color, Rect2, Rect2i, Transform2D, PackedStringArray, PackedFloat32Array,
                     PackedVector2Array, PackedColorArray, PACKED_CLASSES, cp, fmt_float)

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.dirname(HERE)
RES_ROOT = os.path.abspath(os.path.join(TOOL, "..", "..", "next", "game")) + os.sep
FIXTURES = os.path.join(TOOL, "fixtures")
USER_ROOT = "/tmp/ui_preview/user" + os.sep


def _all_caps(name):
    return name[:1].isupper() and name.replace("_", "").isalnum() and name == name.upper()


class GDMeta(type):
    def can_instantiate(cls):
        """GDScript.can_instantiate() on a class object that load() returned."""
        return True

    def __getattr__(cls, name):
        if _all_caps(name):
            return dummy_const(cls.__name__, name)
        raise AttributeError("type object '%s' has no attribute '%s'" % (cls.__name__, name))


class Signal:
    def __init__(self, owner=None, name=""):
        self.owner, self.name, self._cbs = owner, name, []

    def connect(self, cb, flags=0):
        if cb not in self._cbs:
            self._cbs.append(cb)
        return 0

    def disconnect(self, cb):
        if cb in self._cbs:
            self._cbs.remove(cb)

    def is_connected(self, cb):
        return cb in self._cbs

    def has_connections(self):
        return bool(self._cbs)

    def get_connections(self):
        return [{"callable": c, "signal": self, "flags": 0} for c in self._cbs]

    def emit(self, *a):
        for cb in list(self._cbs):
            cb(*a)

    def is_null(self):
        return False

    def get_name(self):
        return self.name

    def get_object(self):
        return self.owner


class Object(metaclass=GDMeta):
    _g_props = ()
    _g_signals = ()
    _g_translated = False

    def __init__(self):
        self._g_freed = False
        self._g_meta = {}
        for c in type(self).__mro__:
            for s in c.__dict__.get("_g_signals", ()):
                if s not in self.__dict__:
                    setattr(self, s, Signal(self, s))

    def __getattr__(self, name):
        if name.startswith("_g_") or name.startswith("__"):
            raise AttributeError(name)
        if _all_caps(name):
            return dummy_const(type(self).__name__, name)
        raise AttributeError("Invalid access to property or key '%s' on a base object of type '%s'." % (name, type(self).__name__))

    @classmethod
    def new(cls, *args):
        o = cls.__new__(cls)
        o.__init__()
        for c in reversed(cls.__mro__):
            f = c.__dict__.get("_gd_vars")
            if f:
                f(o)
        o._init(*args)
        return o

    def _init(self, *a):
        pass

    # --- Object API
    def get_class(self):
        return type(self).__name__

    def is_class(self, n):
        return any(c.__name__ == n for c in type(self).__mro__)

    def get(self, prop):
        return getattr(self, prop, None)

    def set(self, prop, v):
        setattr(self, prop, v)

    def has_method(self, n):
        return callable(getattr(self, n, None))

    def has_signal(self, n):
        return isinstance(self.__dict__.get(n), Signal)

    def call(self, name, *a):
        return getattr(self, name)(*a)

    def call_deferred(self, name, *a):
        return getattr(self, name)(*a)

    def connect(self, sig, cb, flags=0):
        getattr(self, sig).connect(cb)
        return 0

    def emit_signal(self, sig, *a):
        getattr(self, sig).emit(*a)
        return 0

    def is_connected(self, sig, cb):
        return getattr(self, sig).is_connected(cb)

    def disconnect(self, sig, cb):
        getattr(self, sig).disconnect(cb)

    def set_meta(self, k, v):
        self._g_meta[k] = v

    def get_meta(self, k, d=None):
        return self._g_meta.get(k, d)

    def has_meta(self, k):
        return k in self._g_meta

    def get_instance_id(self):
        return id(self) % 10 ** 9

    def get_script(self):
        return type(self)

    def free(self):
        self._g_freed = True

    def to_string(self):
        return "<%s#%d>" % (type(self).__name__, self.get_instance_id())

    def notification(self, what, reversed=False):
        pass


class RefCounted(Object):
    pass


class Resource(RefCounted):
    _g_props = ("resource_path", "resource_name")

    def __init__(self):
        super().__init__()
        self.resource_path = ""
        self.resource_name = ""


# ------------------------------------------------------------------ scene tree

class Node(Object):
    _g_props = ("name", "process_mode", "owner", "unique_name_in_owner")
    _g_signals = ("ready", "tree_entered", "tree_exiting", "tree_exited", "child_entered_tree", "child_exiting_tree", "renamed")
    PROCESS_MODE_INHERIT = 0
    PROCESS_MODE_PAUSABLE = 1
    PROCESS_MODE_WHEN_PAUSED = 2
    PROCESS_MODE_ALWAYS = 3
    PROCESS_MODE_DISABLED = 4
    NOTIFICATION_READY = 13
    NOTIFICATION_PROCESS = 17
    NOTIFICATION_WM_WINDOW_FOCUS_OUT = 1005
    NOTIFICATION_WM_CLOSE_REQUEST = 1006
    NOTIFICATION_APPLICATION_FOCUS_IN = 2016
    NOTIFICATION_APPLICATION_FOCUS_OUT = 2017

    def __init__(self):
        super().__init__()
        self.name = type(self).__name__
        self.process_mode = 0
        self.owner = None
        self.unique_name_in_owner = False
        self._g_parent = None
        self._g_children = []
        self._g_in_tree = False
        self._g_readied = False
        self._g_proc = True
        self._g_groups = set()

    # virtuals (so that super() calls and bare names resolve)
    def _ready(self): pass
    def _enter_tree(self): pass
    def _exit_tree(self): pass
    def _process(self, delta): pass
    def _physics_process(self, delta): pass
    def _input(self, event): pass
    def _unhandled_input(self, event): pass
    def _unhandled_key_input(self, event): pass
    def _shortcut_input(self, event): pass
    def _notification(self, what): pass
    def _draw(self): pass
    def _gui_input(self, event): pass

    def add_child(self, node, force_readable_name=False, internal=0):
        if node._g_parent is not None:
            raise GDError("add_child: node already has a parent")
        node._g_parent = self
        self._g_children.append(node)
        self.child_entered_tree.emit(node)
        if self._g_in_tree:
            node._g_enter()

    def remove_child(self, node):
        if node in self._g_children:
            self._g_children.remove(node)
            if node._g_in_tree:
                node._g_exit()
            node._g_parent = None

    def _g_enter(self):
        self._g_in_tree = True
        self._enter_tree()
        self.tree_entered.emit()
        for c in list(self._g_children):
            c._g_enter()
        if not self._g_readied:
            self._g_readied = True
            self._ready()
            self.ready.emit()

    def _g_exit(self):
        self.tree_exiting.emit()
        self._exit_tree()
        for c in list(self._g_children):
            c._g_exit()
        self._g_in_tree = False
        self.tree_exited.emit()

    def queue_free(self):
        self._g_freed = True
        if self._g_parent is not None:
            self._g_parent.remove_child(self)

    def free(self):
        self.queue_free()

    def get_parent(self):
        return self._g_parent

    def get_children(self, include_internal=False):
        return list(self._g_children)

    def get_child(self, i, include_internal=False):
        return self._g_children[i]

    def get_child_count(self, include_internal=False):
        return len(self._g_children)

    def get_index(self):
        return self._g_parent._g_children.index(self) if self._g_parent else 0

    def move_child(self, node, i):
        self._g_children.remove(node)
        self._g_children.insert(i, node)

    def get_node_or_null(self, path):
        cur = self
        for part in str(path).split("/"):
            if part in ("", "."):
                continue
            if part == "..":
                cur = cur._g_parent
            else:
                cur = next((c for c in cur._g_children if c.name == part), None)
            if cur is None:
                return None
        return cur

    def get_node(self, path):
        n = self.get_node_or_null(path)
        if n is None:
            raise GDError("Node not found: '%s'" % path)
        return n

    def has_node(self, path):
        return self.get_node_or_null(path) is not None

    def find_child(self, pattern, recursive=True, owned=True):
        for c in self._g_children:
            if c.name == pattern:
                return c
            if recursive:
                r = c.find_child(pattern)
                if r:
                    return r
        return None

    def is_inside_tree(self):
        return self._g_in_tree

    def get_tree(self):
        return TREE

    def get_viewport(self):
        return TREE.root

    def get_window(self):
        return TREE.root

    def set_process(self, on): self._g_proc = bool(on)
    def is_processing(self): return self._g_proc
    def set_physics_process(self, on): pass
    def set_process_input(self, on): pass
    def set_process_unhandled_input(self, on): pass
    def set_process_mode(self, m): self.process_mode = m
    def set_name(self, n): self.name = n
    def get_name(self): return self.name
    def get_path(self): return "/root/" + self.name
    def add_to_group(self, g, persistent=False): self._g_groups.add(g)
    def remove_from_group(self, g): self._g_groups.discard(g)
    def is_in_group(self, g): return g in self._g_groups
    def get_process_delta_time(self): return 1 / 60.0
    def create_tween(self): return Tween()
    def is_node_ready(self): return self._g_readied
    def reparent(self, p, keep=True):
        if self._g_parent:
            self._g_parent.remove_child(self)
        p.add_child(self)

    def _g_walk(self):
        yield self
        for c in list(self._g_children):
            yield from c._g_walk()

    def _g_tick(self, dt):
        if self._g_freed:
            return
        if self._g_proc and type(self)._process is not Node._process:
            self._process(dt)
        for c in list(self._g_children):
            c._g_tick(dt)


class CanvasItem(Node):
    _g_props = ("visible", "modulate", "self_modulate", "z_index", "show_behind_parent", "material", "light_mask",
                "top_level", "clip_children", "texture_filter")
    _g_signals = ("visibility_changed", "item_rect_changed")

    def __init__(self):
        super().__init__()
        self.visible = True
        self.modulate = Color(1, 1, 1, 1)
        self.self_modulate = Color(1, 1, 1, 1)
        self.z_index = 0
        self.show_behind_parent = False
        self.material = None
        self.light_mask = 1
        self.top_level = False
        self.clip_children = 0
        self.texture_filter = 0
        self._g_calls = []
        self._g_xf = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
        self._g_pmod = None
        self._g_redraws = 0

    def show(self): self.visible = True
    def hide(self): self.visible = False
    def is_visible(self): return self.visible
    def is_visible_in_tree(self): return self.visible
    def queue_redraw(self): self._g_redraws += 1
    def get_canvas_item(self): return id(self)
    def get_global_mouse_position(self): return Input._g_mouse.copy()
    def get_local_mouse_position(self): return Input._g_mouse.copy()
    def set_visible(self, v): self.visible = v
    def get_global_transform(self): return Transform2D()
    def get_canvas_transform(self): return Transform2D()
    def get_viewport_rect(self): return TREE.root.get_visible_rect()
    def set_modulate(self, c): self.modulate = c
    def get_modulate(self): return self.modulate

    # ---- recording
    def _g_mc(self, c):
        m = self.modulate
        pm = self._g_pmod
        r, g, b, a = c.r, c.g, c.b, c.a
        if m.r != 1 or m.g != 1 or m.b != 1 or m.a != 1:
            r, g, b, a = r * m.r, g * m.g, b * m.b, a * m.a
        if pm is not None:
            r, g, b, a = r * pm[0], g * pm[1], b * pm[2], a * pm[3]
        return (r, g, b, a)

    def draw_set_transform(self, position=None, rotation=0.0, scale=None):
        px, py = (position.x, position.y) if position is not None else (0.0, 0.0)
        sx, sy = (scale.x, scale.y) if scale is not None else (1.0, 1.0)
        c, s = math.cos(rotation), math.sin(rotation)
        self._g_xf = (c * sx, s * sx, -s * sy, c * sy, px, py)

    def draw_set_transform_matrix(self, t):
        self._g_xf = (t.x.x, t.x.y, t.y.x, t.y.y, t.origin.x, t.origin.y)

    def draw_rect(self, rect, color, filled=True, width=-1.0, antialiased=False):
        self._g_calls.append(("rect", self._g_xf, rect.position.x, rect.position.y, rect.size.x, rect.size.y,
                              self._g_mc(color), bool(filled), float(width)))

    def draw_polygon(self, points, colors, uvs=None, texture=None):
        pts = [(p.x, p.y) for p in points]
        cols = [self._g_mc(c) for c in colors]
        if len(cols) != 1 and len(cols) != len(pts):
            raise GDError("draw_polygon: colors size (%d) must be 1 or the number of points (%d)" % (len(cols), len(pts)))
        self._g_calls.append(("poly", self._g_xf, pts, cols))

    def draw_colored_polygon(self, points, color, uvs=None, texture=None):
        self._g_calls.append(("poly", self._g_xf, [(p.x, p.y) for p in points], [self._g_mc(color)]))

    def draw_circle(self, position, radius, color, filled=True, width=-1.0, antialiased=False):
        self._g_calls.append(("circle", self._g_xf, position.x, position.y, float(radius), self._g_mc(color)))

    def draw_arc(self, center, radius, start_angle, end_angle, point_count, color, width=-1.0, antialiased=False):
        self._g_calls.append(("arc", self._g_xf, center.x, center.y, float(radius), float(start_angle), float(end_angle),
                              int(point_count), self._g_mc(color), float(width)))

    def draw_line(self, from_, to, color, width=-1.0, antialiased=False):
        self._g_calls.append(("line", self._g_xf, from_.x, from_.y, to.x, to.y, self._g_mc(color), float(width)))

    def draw_polyline(self, points, color, width=-1.0, antialiased=False):
        self._g_calls.append(("polyline", self._g_xf, [(p.x, p.y) for p in points], self._g_mc(color), float(width)))

    def draw_multiline(self, points, color, width=-1.0, antialiased=False):
        for i in range(0, len(points) - 1, 2):
            self.draw_line(points[i], points[i + 1], color, width)

    def _g_text(self, font, pos, text, alignment, width, size, color, outline, ocolor):
        chain = font._g_chain() if font is not None else None
        x, y = pos.x, pos.y
        if chain is not None and width is not None and width > 0 and alignment != 0:
            tw = chain.width(text, size)
            x += (width - tw) * (0.5 if alignment == 1 else 1.0)
        self._g_calls.append(("text", self._g_xf, chain, x, y, text, float(size), self._g_mc(color), float(outline),
                              self._g_mc(ocolor) if ocolor is not None else None))

    def draw_string(self, font, pos, text, alignment=0, width=-1, font_size=16, modulate=None, justification_flags=3,
                    direction=0, orientation=0):
        self._g_text(font, pos, text, alignment, width, font_size, modulate or Color(1, 1, 1, 1), 0, None)

    def draw_string_outline(self, font, pos, text, alignment=0, width=-1, font_size=16, size=1, modulate=None,
                            justification_flags=3, direction=0, orientation=0):
        self._g_text(font, pos, text, alignment, width, font_size, Color(0, 0, 0, 0), size, modulate or Color(1, 1, 1, 1))

    def draw_multiline_string(self, font, pos, text, alignment=0, width=-1, font_size=16, max_lines=-1, modulate=None,
                              brk_flags=3, justification_flags=3, direction=0, orientation=0):
        chain = font._g_chain()
        lines = []
        for para in text.split("\n"):
            if width is None or width <= 0:
                lines.append(para)
                continue
            cur = ""
            for word in para.split(" "):
                cand = word if cur == "" else cur + " " + word
                if cur and chain.width(cand, font_size) > width:
                    lines.append(cur)
                    cur = word
                else:
                    cur = cand
            lines.append(cur)
        if max_lines > 0:
            lines = lines[:max_lines]
        lh = chain.height(font_size)
        for i, ln in enumerate(lines):
            self.draw_string(font, Vector2(pos.x, pos.y + i * lh), ln, alignment, width, font_size, modulate)

    def draw_style_box(self, style_box, rect):
        self._g_calls.append(("stylebox", self._g_xf, style_box, rect.position.x, rect.position.y, rect.size.x, rect.size.y))

    def draw_texture_rect(self, texture, rect, tile=False, modulate=None, transpose=False):
        self._g_calls.append(("tex", self._g_xf, texture, rect.position.x, rect.position.y, rect.size.x, rect.size.y, tile,
                              self._g_mc(modulate or Color(1, 1, 1, 1))))

    def draw_texture(self, texture, position, modulate=None):
        s = texture.get_size() if texture is not None else Vector2()
        self._g_calls.append(("tex", self._g_xf, texture, position.x, position.y, s.x, s.y, False,
                              self._g_mc(modulate or Color(1, 1, 1, 1))))

    def draw_texture_rect_region(self, texture, rect, src_rect, modulate=None, transpose=False, clip_uv=True):
        self.draw_texture_rect(texture, rect, False, modulate)

    # ---- test API (not in Godot): inspect what was drawn without rendering
    def test_clear_calls(self):
        self._g_calls = []

    def test_call_count(self):
        return len(self._g_calls)

    def test_text_rects(self):
        """Rect2 of every draw_string / draw_string_outline fill box, with the draw transform applied."""
        out = []
        for c in self._g_calls:
            if c[0] != "text" or c[2] is None or not c[5]:
                continue
            _, xf, chain, x, y, text, size = c[:7]
            tw, asc, desc = chain.width(text, size), chain.ascent(size), chain.descent(size)
            a, b, cc, d, e, f = xf
            pts = [(a * px + cc * py + e, b * px + d * py + f) for px, py in ((x, y - asc), (x + tw, y + desc))]
            out.append(Rect2(pts[0][0], pts[0][1], pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]))
        return out

    def test_texts(self):
        return [c[5] for c in self._g_calls if c[0] == "text"]


class Control(CanvasItem):
    _g_props = ("size", "position", "custom_minimum_size", "anchor_left", "anchor_top", "anchor_right", "anchor_bottom",
                "offset_left", "offset_top", "offset_right", "offset_bottom", "mouse_filter", "focus_mode", "pivot_offset",
                "clip_contents", "rotation", "scale", "theme", "tooltip_text", "mouse_default_cursor_shape",
                "grow_horizontal", "grow_vertical", "size_flags_horizontal", "size_flags_vertical", "global_position",
                "layout_direction")
    _g_signals = ("resized", "gui_input", "mouse_entered", "mouse_exited", "focus_entered", "focus_exited", "minimum_size_changed")
    PRESET_TOP_LEFT, PRESET_TOP_RIGHT, PRESET_BOTTOM_LEFT, PRESET_BOTTOM_RIGHT = 0, 1, 2, 3
    PRESET_CENTER_LEFT, PRESET_CENTER_TOP, PRESET_CENTER_RIGHT, PRESET_CENTER_BOTTOM, PRESET_CENTER = 4, 5, 6, 7, 8
    PRESET_LEFT_WIDE, PRESET_TOP_WIDE, PRESET_RIGHT_WIDE, PRESET_BOTTOM_WIDE = 9, 10, 11, 12
    PRESET_VCENTER_WIDE, PRESET_HCENTER_WIDE, PRESET_FULL_RECT = 13, 14, 15
    MOUSE_FILTER_STOP, MOUSE_FILTER_PASS, MOUSE_FILTER_IGNORE = 0, 1, 2
    FOCUS_NONE, FOCUS_CLICK, FOCUS_ALL = 0, 1, 2
    PRESET_MODE_MINSIZE, PRESET_MODE_KEEP_WIDTH, PRESET_MODE_KEEP_HEIGHT, PRESET_MODE_KEEP_SIZE = 0, 1, 2, 3
    CURSOR_ARROW, CURSOR_POINTING_HAND = 0, 2

    def __init__(self):
        super().__init__()
        self.size = Vector2()
        self.position = Vector2()
        self.global_position = Vector2()
        self.custom_minimum_size = Vector2()
        self.anchor_left = self.anchor_top = self.anchor_right = self.anchor_bottom = 0.0
        self.offset_left = self.offset_top = self.offset_right = self.offset_bottom = 0.0
        self.mouse_filter = 0
        self.focus_mode = 0
        self.pivot_offset = Vector2()
        self.clip_contents = False
        self.rotation = 0.0
        self.scale = Vector2(1, 1)
        self.theme = None
        self.tooltip_text = ""
        self.mouse_default_cursor_shape = 0
        self.grow_horizontal = self.grow_vertical = 1
        self.size_flags_horizontal = self.size_flags_vertical = 1
        self.layout_direction = 0
        self._g_focus = False

    def set_anchors_and_offsets_preset(self, preset, resize_mode=0, margin=0):
        if preset == Control.PRESET_FULL_RECT:
            self.anchor_left = self.anchor_top = 0.0
            self.anchor_right = self.anchor_bottom = 1.0
            self.offset_left = self.offset_top = self.offset_right = self.offset_bottom = 0.0

    def set_anchors_preset(self, preset, keep_offsets=False):
        self.set_anchors_and_offsets_preset(preset)

    def accept_event(self): TREE.root._g_handled = True
    def grab_focus(self, hide_focus=False): self._g_focus = True
    def release_focus(self): self._g_focus = False
    def has_focus(self): return self._g_focus
    def get_rect(self): return Rect2(self.position, self.size)
    def get_global_rect(self): return Rect2(self.position, self.size)
    def get_size(self): return self.size.copy()
    def set_size(self, v, keep_offsets=False): self.size = Vector2(v)
    def get_position(self): return self.position.copy()
    def set_position(self, v, keep_offsets=False): self.position = Vector2(v)
    def get_global_position(self): return self.position.copy()
    def set_global_position(self, v, keep_offsets=False): self.position = Vector2(v)
    def get_minimum_size(self): return Vector2()
    def get_combined_minimum_size(self): return self.custom_minimum_size.copy()
    def set_anchor(self, side, v, keep_offset=False, push_opposite_anchor=True): pass
    def set_offset(self, side, v): pass
    def get_screen_position(self): return self.position.copy()
    def set_focus_mode(self, m): self.focus_mode = m
    def set_mouse_filter(self, m): self.mouse_filter = m
    def force_drag(self, *a): pass
    def add_theme_color_override(self, *a): pass
    def add_theme_font_override(self, *a): pass
    def add_theme_font_size_override(self, *a): pass


class Node2D(CanvasItem):
    _g_props = ("position", "rotation", "scale", "global_position", "skew", "global_rotation")

    def __init__(self):
        super().__init__()
        self.position = Vector2()
        self.global_position = Vector2()
        self.rotation = 0.0
        self.global_rotation = 0.0
        self.skew = 0.0
        self.scale = Vector2(1, 1)


class Node3D(Node):
    _g_props = ("position", "rotation", "scale", "global_position", "visible", "transform", "global_transform", "rotation_degrees")

    def __init__(self):
        super().__init__()
        self.position = Vector3()
        self.global_position = Vector3()
        self.rotation = Vector3()
        self.rotation_degrees = Vector3()
        self.scale = Vector3(1, 1, 1)
        self.visible = True

    def show(self): self.visible = True
    def hide(self): self.visible = False

    def look_at_from_position(self, position, target, up=None, use_model_front=False):
        self.position = Vector3(position)


class Camera3D(Node3D):
    _g_props = ("fov", "near", "far", "current", "projection", "environment")

    def __init__(self):
        super().__init__()
        self.fov, self.near, self.far, self.current = 75.0, 0.05, 4000.0, True
        self.projection = 0
        self.environment = None
        self._g_center = Vector2(960, 540)
        self._g_scale = 50.0
        self._g_behind = False

    def unproject_position(self, v):
        return Vector2(self._g_center.x + v.x * self._g_scale, self._g_center.y - v.y * self._g_scale)

    def is_position_behind(self, v):
        return self._g_behind

    # test API
    def test_set_projection(self, center, scale):
        self._g_center, self._g_scale = Vector2(center), float(scale)

    def test_set_behind(self, b):
        self._g_behind = bool(b)

    def make_current(self): self.current = True


class CanvasLayer(Node):
    _g_props = ("layer", "visible", "offset")

    def __init__(self):
        super().__init__()
        self.layer, self.visible, self.offset = 1, True, Vector2()

    def show(self): self.visible = True
    def hide(self): self.visible = False


class ColorRect(Control):
    _g_props = ("color",)

    def __init__(self):
        super().__init__()
        self.color = Color(1, 1, 1, 1)

    def _draw(self):
        self.draw_rect(Rect2(Vector2(), self.size), self.color)


class Label(Control):
    _g_props = ("text", "horizontal_alignment", "vertical_alignment", "autowrap_mode", "label_settings")

    def __init__(self):
        super().__init__()
        self.text, self.horizontal_alignment, self.vertical_alignment, self.autowrap_mode, self.label_settings = "", 0, 0, 0, None


class TextureRect(Control):
    _g_props = ("texture", "expand_mode", "stretch_mode")

    def __init__(self):
        super().__init__()
        self.texture, self.expand_mode, self.stretch_mode = None, 0, 0

    def _draw(self):
        if self.texture is not None:
            self.draw_texture_rect(self.texture, Rect2(Vector2(), self.size), False)


class Panel(Control):
    pass


class Timer(Node):
    _g_props = ("wait_time", "one_shot", "autostart")
    _g_signals = ("timeout",)

    def __init__(self):
        super().__init__()
        self.wait_time, self.one_shot, self.autostart = 1.0, False, False

    def start(self, t=-1.0): pass
    def stop(self): pass


class AudioStream(Resource):
    pass


class AudioStreamPlayer(Node):
    _g_props = ("stream", "volume_db", "pitch_scale", "bus", "playing", "autoplay")
    _g_signals = ("finished",)

    def __init__(self):
        super().__init__()
        self.stream, self.volume_db, self.pitch_scale, self.bus, self.playing, self.autoplay = None, 0.0, 1.0, "Master", False, False

    def play(self, from_position=0.0): self.playing = True
    def stop(self): self.playing = False


class SceneTreeTimer(RefCounted):
    _g_signals = ("timeout",)


class Tween(RefCounted):
    _g_signals = ("finished", "step_finished", "loop_finished")

    def __getattr__(self, name):
        if name.startswith("_g_") or name.startswith("__"):
            raise AttributeError(name)
        if _all_caps(name):
            return dummy_const("Tween", name)
        return lambda *a, **k: self


class Viewport(Node):
    MSAA_DISABLED, MSAA_2X, MSAA_4X, MSAA_8X = 0, 1, 2, 3
    _g_props = ("size", "scaling_3d_scale", "physics_object_picking", "gui_snap_controls_to_pixels", "msaa_3d",
                "use_taa", "scaling_3d_mode")
    _g_signals = ("size_changed",)

    def __init__(self):
        super().__init__()
        self._g_size = Vector2(1920, 1080)
        self.size = Vector2i(1920, 1080)
        self.scaling_3d_scale = 1.0
        self.physics_object_picking = False
        self._g_handled = False
        self._g_camera = None

    def get_visible_rect(self): return Rect2(Vector2(), self._g_size)
    def set_input_as_handled(self): self._g_handled = True
    def is_input_handled(self): return self._g_handled
    def get_mouse_position(self): return Input._g_mouse.copy()
    def warp_mouse(self, p): Input._g_mouse = Vector2(p)
    def gui_get_focus_owner(self): return None
    def set_size(self, s): self._g_size = Vector2(s)
    def get_size(self): return Vector2i(self._g_size)

    def get_camera_3d(self):
        if self._g_camera is None:
            self._g_camera = Camera3D()
        return self._g_camera


class Window(Viewport):
    _g_props = ("title", "mode", "min_size", "content_scale_size", "content_scale_mode", "content_scale_aspect")

    def __init__(self):
        super().__init__()
        self.title, self.mode = "", 0
        self.min_size = Vector2i()
        self.content_scale_size = Vector2i()


class SceneTree(Object):
    _g_props = ("paused", "root", "current_scene", "auto_accept_quit")
    _g_signals = ("process_frame", "physics_frame", "tree_changed")

    def __init__(self):
        super().__init__()
        self.paused = False
        self.root = Window()
        self.root._g_in_tree = True
        self.root._g_readied = True
        self.current_scene = None
        self.auto_accept_quit = True
        self.quit_requested = False

    def create_timer(self, t, process_always=True, process_in_physics=False, ignore_time_scale=False):
        return SceneTreeTimer()

    def create_tween(self): return Tween()
    def quit(self, code=0): self.quit_requested = True
    def change_scene_to_file(self, p): return 0
    def change_scene_to_packed(self, p): return 0
    def reload_current_scene(self): return 0
    def get_nodes_in_group(self, g): return [n for n in self.root._g_walk() if g in getattr(n, "_g_groups", ())]
    def call_group(self, g, m, *a):
        for n in self.get_nodes_in_group(g):
            getattr(n, m)(*a)
    def set_group(self, *a): pass
    def get_frame(self): return 0
    def set_pause(self, p): self.paused = p


TREE = SceneTree()


# ------------------------------------------------------------------ input

_KEY_ARROWS = {"ui_left": [("key", rt.KEYS["KEY_LEFT"]), ("joy", 13)], "ui_right": [("key", rt.KEYS["KEY_RIGHT"]), ("joy", 14)],
               "ui_up": [("key", rt.KEYS["KEY_UP"]), ("joy", 11)], "ui_down": [("key", rt.KEYS["KEY_DOWN"]), ("joy", 12)],
               "ui_accept": [("key", rt.KEYS["KEY_ENTER"]), ("key", rt.KEYS["KEY_KP_ENTER"]), ("key", rt.KEYS["KEY_SPACE"]), ("joy", 0)],
               "ui_select": [("key", rt.KEYS["KEY_SPACE"]), ("joy", 3)], "ui_cancel": [("key", rt.KEYS["KEY_ESCAPE"]), ("joy", 1)],
               "ui_focus_next": [("key", rt.KEYS["KEY_TAB"])], "ui_page_up": [("key", rt.KEYS["KEY_PAGEUP"])],
               "ui_page_down": [("key", rt.KEYS["KEY_PAGEDOWN"])], "ui_home": [("key", rt.KEYS["KEY_HOME"])],
               "ui_end": [("key", rt.KEYS["KEY_END"])]}


class InputMap(Object):
    _actions = {}

    @classmethod
    def _g_reset(cls):
        cls._actions = {k: list(v) for k, v in _KEY_ARROWS.items()}

    @classmethod
    def has_action(cls, a): return a in cls._actions
    @classmethod
    def add_action(cls, a, deadzone=0.5): cls._actions.setdefault(a, [])
    @classmethod
    def erase_action(cls, a): cls._actions.pop(a, None)
    @classmethod
    def get_actions(cls): return list(cls._actions)
    @classmethod
    def action_erase_events(cls, a): cls._actions[a] = []
    @classmethod
    def action_get_events(cls, a): return []

    @classmethod
    def action_add_event(cls, a, ev):
        cls._actions.setdefault(a, []).append(cls._ev_key(ev))

    @staticmethod
    def _ev_key(ev):
        if isinstance(ev, InputEventKey):
            return ("key", ev.keycode or ev.physical_keycode)
        if isinstance(ev, InputEventJoypadButton):
            return ("joy", ev.button_index)
        if isinstance(ev, InputEventMouseButton):
            return ("mouse", ev.button_index)
        return ("other", 0)

    @classmethod
    def event_is_action(cls, ev, a, exact=False):
        return cls._ev_key(ev) in cls._actions.get(a, [])


class InputEvent(Resource):
    _g_props = ("device", "pressed", "echo")

    def __init__(self):
        super().__init__()
        self.device, self.pressed, self.echo = 0, False, False

    def is_action_pressed(self, action, allow_echo=False, exact_match=False):
        return bool(self.pressed) and (allow_echo or not self.echo) and InputMap.event_is_action(self, action)

    def is_action_released(self, action, exact_match=False):
        return (not self.pressed) and InputMap.event_is_action(self, action)

    def is_action(self, action, exact_match=False):
        return InputMap.event_is_action(self, action)

    def is_echo(self): return bool(self.echo)
    def is_pressed(self): return bool(self.pressed)
    def as_text(self): return type(self).__name__
    def is_action_type(self): return False


class InputEventWithModifiers(InputEvent):
    _g_props = ("shift_pressed", "ctrl_pressed", "alt_pressed", "meta_pressed", "command_or_control_autoremap")

    def __init__(self):
        super().__init__()
        self.shift_pressed = self.ctrl_pressed = self.alt_pressed = self.meta_pressed = False
        self.command_or_control_autoremap = False


class InputEventKey(InputEventWithModifiers):
    _g_props = ("keycode", "physical_keycode", "key_label", "unicode", "location")

    def __init__(self):
        super().__init__()
        self.keycode = self.physical_keycode = self.key_label = self.unicode = self.location = 0

    def get_keycode_with_modifiers(self): return self.keycode
    def get_physical_keycode_with_modifiers(self): return self.physical_keycode
    def as_text_keycode(self): return key_name(self.keycode)
    def as_text_physical_keycode(self): return key_name(self.physical_keycode)


class InputEventMouse(InputEventWithModifiers):
    _g_props = ("position", "global_position", "button_mask")

    def __init__(self):
        super().__init__()
        self.position, self.global_position, self.button_mask = Vector2(), Vector2(), 0


class InputEventMouseButton(InputEventMouse):
    _g_props = ("button_index", "double_click", "factor", "canceled")

    def __init__(self):
        super().__init__()
        self.button_index, self.double_click, self.factor, self.canceled = 0, False, 1.0, False


class InputEventMouseMotion(InputEventMouse):
    _g_props = ("relative", "velocity", "screen_relative")

    def __init__(self):
        super().__init__()
        self.relative, self.velocity, self.screen_relative = Vector2(), Vector2(), Vector2()


class InputEventJoypadButton(InputEvent):
    _g_props = ("button_index", "pressure")

    def __init__(self):
        super().__init__()
        self.button_index, self.pressure = 0, 0.0


class InputEventJoypadMotion(InputEvent):
    _g_props = ("axis", "axis_value")

    def __init__(self):
        super().__init__()
        self.axis, self.axis_value = 0, 0.0


class InputEventAction(InputEvent):
    _g_props = ("action", "strength")

    def __init__(self):
        super().__init__()
        self.action, self.strength = "", 1.0

    def is_action_pressed(self, action, allow_echo=False, exact_match=False):
        return self.pressed and self.action == action

    def is_action(self, action, exact_match=False):
        return self.action == action


def key_name(code):
    for k, v in rt.KEYS.items():
        if v == code:
            return k[4:].title() if len(k) > 5 else k[4:]
    return str(code)


class Input(Object):
    MOUSE_MODE_VISIBLE, MOUSE_MODE_HIDDEN, MOUSE_MODE_CAPTURED, MOUSE_MODE_CONFINED = 0, 1, 2, 3
    mouse_mode = 0
    _g_keys = set()
    _g_actions = set()
    _g_joy = set()
    _g_mouse = Vector2()

    @classmethod
    def _g_reset(cls):
        cls._g_keys, cls._g_actions, cls._g_joy, cls._g_mouse, cls.mouse_mode = set(), set(), set(), Vector2(), 0

    @classmethod
    def is_action_pressed(cls, a, exact=False):
        if a in cls._g_actions:
            return True
        for kind, code in InputMap._actions.get(a, ()):
            if (kind == "key" and code in cls._g_keys) or (kind == "joy" and code in cls._g_joy):
                return True
        return False

    @classmethod
    def is_action_just_pressed(cls, a, exact=False): return cls.is_action_pressed(a)
    @classmethod
    def is_action_just_released(cls, a, exact=False): return False
    @classmethod
    def is_physical_key_pressed(cls, k): return k in cls._g_keys
    @classmethod
    def is_key_pressed(cls, k): return k in cls._g_keys
    @classmethod
    def is_joy_button_pressed(cls, d, b): return b in cls._g_joy
    @classmethod
    def is_mouse_button_pressed(cls, b): return False
    @classmethod
    def get_action_strength(cls, a, exact=False): return 1.0 if cls.is_action_pressed(a) else 0.0
    @classmethod
    def get_axis(cls, neg, pos): return float(cls.is_action_pressed(pos)) - float(cls.is_action_pressed(neg))
    @classmethod
    def get_vector(cls, nx, px, ny, py, dz=-1.0):
        return Vector2(cls.get_axis(nx, px), cls.get_axis(ny, py))
    @classmethod
    def get_joy_axis(cls, d, a): return 0.0
    @classmethod
    def get_connected_joypads(cls): return []
    @classmethod
    def get_mouse_mode(cls): return cls.mouse_mode
    @classmethod
    def set_mouse_mode(cls, m): cls.mouse_mode = m
    @classmethod
    def get_last_mouse_velocity(cls): return Vector2()
    @classmethod
    def parse_input_event(cls, e): pass
    @classmethod
    def action_press(cls, a, s=1.0): cls._g_actions.add(a)
    @classmethod
    def action_release(cls, a): cls._g_actions.discard(a)
    @classmethod
    def set_default_cursor_shape(cls, s=0): pass
    @classmethod
    def warp_mouse(cls, p): cls._g_mouse = Vector2(p)

    # test API (not in Godot)
    @classmethod
    def test_set_key(cls, code, pressed=True):
        (cls._g_keys.add if pressed else cls._g_keys.discard)(code)
    @classmethod
    def test_set_action(cls, a, pressed=True):
        (cls._g_actions.add if pressed else cls._g_actions.discard)(a)
    @classmethod
    def test_set_joy(cls, b, pressed=True):
        (cls._g_joy.add if pressed else cls._g_joy.discard)(b)
    @classmethod
    def test_clear(cls): cls._g_reset()


# ------------------------------------------------------------------ fonts and text

class TextServer(Object):
    FONT_ANTIALIASING_NONE, FONT_ANTIALIASING_GRAY, FONT_ANTIALIASING_LCD = 0, 1, 2
    HINTING_NONE, HINTING_LIGHT, HINTING_NORMAL = 0, 1, 2
    SUBPIXEL_POSITIONING_DISABLED, SUBPIXEL_POSITIONING_AUTO, SUBPIXEL_POSITIONING_ONE_HALF, SUBPIXEL_POSITIONING_ONE_QUARTER = 0, 1, 2, 3
    JUSTIFICATION_NONE, JUSTIFICATION_KASHIDA, JUSTIFICATION_WORD_BOUND, JUSTIFICATION_TRIM_EDGE_SPACES = 0, 1, 2, 4
    BREAK_NONE, BREAK_MANDATORY, BREAK_WORD_BOUND, BREAK_GRAPHEME_BOUND = 0, 1, 2, 4
    DIRECTION_AUTO, DIRECTION_LTR, DIRECTION_RTL = 0, 1, 2
    AUTOWRAP_OFF, AUTOWRAP_ARBITRARY, AUTOWRAP_WORD, AUTOWRAP_WORD_SMART = 0, 1, 2, 3
    ORIENTATION_HORIZONTAL, ORIENTATION_VERTICAL = 0, 1


class Font(Resource):
    _g_props = ("fallbacks",)

    def __init__(self):
        super().__init__()
        self.fallbacks = []

    def _g_chain(self):
        return fonts.chain_for(["Helvetica Neue"], 400)

    def get_string_size(self, text, alignment=0, width=-1, font_size=16, justification_flags=3, direction=0, orientation=0):
        c = self._g_chain()
        lines = text.split("\n")
        return Vector2(max(c.width(l, font_size) for l in lines), c.height(font_size) * len(lines))

    def get_multiline_string_size(self, text, alignment=0, width=-1, font_size=16, max_lines=-1, brk_flags=3, justification_flags=3, direction=0, orientation=0):
        return self.get_string_size(text, alignment, width, font_size)

    def get_ascent(self, font_size=16): return self._g_chain().ascent(font_size)
    def get_descent(self, font_size=16): return self._g_chain().descent(font_size)
    def get_height(self, font_size=16): return self._g_chain().height(font_size)
    def get_char_size(self, ch, font_size=16): return Vector2(self._g_chain().width(chr(ch), font_size), self.get_height(font_size))
    def has_char(self, ch): return self._g_chain().has_char(ch)
    def get_font_name(self): return self._g_chain().primary_name
    def get_font_style_name(self): return ""
    def set_fallbacks(self, f): self.fallbacks = f
    def get_supported_chars(self): return ""

    def draw_string(self, canvas_item, pos, text, alignment=0, width=-1, font_size=16, modulate=None, justification_flags=3, direction=0, orientation=0):
        canvas_item.draw_string(self, pos, text, alignment, width, font_size, modulate)


class FontFile(Font):
    pass


class SystemFont(Font):
    _g_props = ("font_names", "font_weight", "font_italic", "font_stretch", "allow_system_fallback", "antialiasing", "hinting",
                "subpixel_positioning", "oversampling", "generate_mipmaps", "force_autohinter", "msdf_pixel_range", "msdf_size")

    def __init__(self):
        super().__init__()
        self.font_names = PackedStringArray()
        self.font_weight = 400
        self.font_italic = False
        self.font_stretch = 100
        self.allow_system_fallback = True
        self.antialiasing = 1
        self.hinting = 1
        self.subpixel_positioning = 1
        self.oversampling = 0.0
        self.generate_mipmaps = False
        self.force_autohinter = False
        self.msdf_pixel_range = 16
        self.msdf_size = 48

    def _g_chain(self):
        return fonts.chain_for(list(self.font_names), self.font_weight, self.allow_system_fallback)


class FontVariation(Font):
    _g_props = ("base_font", "variation_embolden")

    def __init__(self):
        super().__init__()
        self.base_font, self.variation_embolden = None, 0.0

    def _g_chain(self):
        return self.base_font._g_chain() if self.base_font else super()._g_chain()


# ------------------------------------------------------------------ textures, images, style boxes

class Texture2D(Resource):
    def __init__(self):
        super().__init__()
        self._g_img = None

    @property
    def _g_image(self):
        return self._g_img

    @_g_image.setter
    def _g_image(self, v):
        self._g_img = v

    def get_width(self): return self._g_image.width if self._g_image else 0
    def get_height(self): return self._g_image.height if self._g_image else 0
    def get_size(self): return Vector2(self.get_width(), self.get_height())
    def get_image(self): return Image._g_wrap(self._g_image)
    def has_alpha(self): return True


class ImageTexture(Texture2D):
    @staticmethod
    def create_from_image(img):
        t = ImageTexture()
        t._g_image = img._g_image if img is not None else None
        return t

    def update(self, img): self._g_image = img._g_image
    def set_image(self, img): self._g_image = img._g_image


class Gradient(Resource):
    _g_props = ("offsets", "colors", "interpolation_mode")

    def __init__(self):
        super().__init__()
        self.offsets = PackedFloat32Array([0.0, 1.0])
        self.colors = PackedColorArray([Color(0, 0, 0, 1), Color(1, 1, 1, 1)])
        self.interpolation_mode = 0

    def add_point(self, o, c):
        self.offsets.append(o)
        self.colors.append(c)

    def sample(self, t):
        pts = sorted(zip(self.offsets, self.colors), key=lambda p: p[0])
        if t <= pts[0][0]:
            return pts[0][1].copy()
        for (o0, c0), (o1, c1) in zip(pts, pts[1:]):
            if t <= o1:
                return c0.lerp(c1, (t - o0) / (o1 - o0) if o1 > o0 else 0)
        return pts[-1][1].copy()


class GradientTexture2D(Texture2D):
    _g_props = ("gradient", "width", "height", "fill", "fill_from", "fill_to")

    def __init__(self):
        super().__init__()
        self.gradient, self.width, self.height, self.fill = None, 64, 64, 0
        self.fill_from, self.fill_to = Vector2(0, 0), Vector2(1, 0)

    def get_width(self): return self.width
    def get_height(self): return self.height
    def get_size(self): return Vector2(self.width, self.height)

    @property
    def _g_image(self):
        import numpy as np
        g = self.gradient
        w, h = max(1, int(self.width)), max(1, int(self.height))
        if g is None or not len(g.colors):
            return None
        xs, ys = (np.arange(w) + 0.5) / w, (np.arange(h) + 0.5) / h
        px, py = np.meshgrid(xs, ys)
        a, b = self.fill_from, self.fill_to
        dx, dy = b.x - a.x, b.y - a.y
        if self.fill == 1:  # radial
            t = np.hypot(px - a.x, py - a.y) / max(1e-9, math.hypot(dx, dy))
        else:
            t = ((px - a.x) * dx + (py - a.y) * dy) / max(1e-9, dx * dx + dy * dy)
        pts = sorted(zip(g.offsets, g.colors), key=lambda p: p[0])
        offs = [p[0] for p in pts]
        chans = [np.interp(t, offs, [p[1][i] for p in pts]) for i in range(4)]
        arr = (np.clip(np.stack(chans, axis=-1), 0, 1) * 255 + 0.5).astype("uint8")
        return PILImage.fromarray(arr, "RGBA")


class Image(Resource):
    FORMAT_RGBA8, FORMAT_RGB8, FORMAT_L8 = 5, 4, 0

    def __init__(self):
        super().__init__()
        self._g_image = None

    @staticmethod
    def _g_wrap(pil):
        im = Image()
        im._g_image = pil
        return im

    @staticmethod
    def load_from_file(path):
        host = to_host(path)
        if host is None or not os.path.isfile(host):
            return None
        try:
            return Image._g_wrap(PILImage.open(host).convert("RGBA"))
        except Exception:
            return None

    @staticmethod
    def create(w, h, mipmaps=False, fmt=5):
        return Image._g_wrap(PILImage.new("RGBA", (int(w), int(h)), (0, 0, 0, 0)))

    def get_width(self): return self._g_image.width
    def get_height(self): return self._g_image.height
    def get_size(self): return Vector2i(self._g_image.width, self._g_image.height)
    def fill(self, c): self._g_image.paste((c.r8, c.g8, c.b8, c.a8), (0, 0, self._g_image.width, self._g_image.height))
    def set_pixel(self, x, y, c): self._g_image.putpixel((x, y), (c.r8, c.g8, c.b8, c.a8))
    def get_pixel(self, x, y):
        r, g, b, a = self._g_image.getpixel((x, y))
        return Color(r / 255, g / 255, b / 255, a / 255)
    def resize(self, w, h, interpolation=1): self._g_image = self._g_image.resize((int(w), int(h)))
    def is_empty(self): return self._g_image is None


class StyleBox(Resource):
    def _g_radius(self): return (0.0,)


class StyleBoxFlat(StyleBox):
    _g_props = ("bg_color", "border_color", "border_width_left", "border_width_top", "border_width_right", "border_width_bottom",
                "corner_radius_top_left", "corner_radius_top_right", "corner_radius_bottom_left", "corner_radius_bottom_right",
                "shadow_color", "shadow_size", "shadow_offset", "draw_center", "anti_aliasing", "content_margin_left",
                "content_margin_top", "content_margin_right", "content_margin_bottom")

    def __init__(self):
        super().__init__()
        self.bg_color = Color(0.6, 0.6, 0.6, 1)
        self.border_color = Color(0.8, 0.8, 0.8, 1)
        self.border_width_left = self.border_width_top = self.border_width_right = self.border_width_bottom = 0
        self.corner_radius_top_left = self.corner_radius_top_right = 0
        self.corner_radius_bottom_left = self.corner_radius_bottom_right = 0
        self.shadow_color = Color(0, 0, 0, 0.6)
        self.shadow_size = 0
        self.shadow_offset = Vector2()
        self.draw_center = True
        self.anti_aliasing = True
        self.content_margin_left = self.content_margin_top = self.content_margin_right = self.content_margin_bottom = -1.0

    def set_border_width_all(self, w):
        self.border_width_left = self.border_width_top = self.border_width_right = self.border_width_bottom = w

    def set_corner_radius_all(self, r):
        self.corner_radius_top_left = self.corner_radius_top_right = r
        self.corner_radius_bottom_left = self.corner_radius_bottom_right = r

    def set_content_margin_all(self, m):
        self.content_margin_left = self.content_margin_top = self.content_margin_right = self.content_margin_bottom = m

    def _g_radius(self):
        return (self.corner_radius_top_left, self.corner_radius_top_right, self.corner_radius_bottom_left, self.corner_radius_bottom_right)


class Theme(Resource):
    pass


class Material(Resource):
    pass


class ShaderMaterial(Material):
    def set_shader_parameter(self, *a): pass


class PackedScene(Resource):
    def instantiate(self, hint=0): return Node()


# ------------------------------------------------------------------ files

def to_host(path):
    if path.startswith("res://"):
        rel = path[6:]
        real = os.path.join(RES_ROOT, rel)
        if os.path.exists(real):
            return real
        if rel.startswith("data/"):
            fx = os.path.join(FIXTURES, rel[5:])
            if os.path.exists(fx):
                return fx
        return real
    if path.startswith("user://"):
        os.makedirs(USER_ROOT, exist_ok=True)
        return os.path.join(USER_ROOT, path[7:])
    return path


class FileAccess(RefCounted):
    READ, WRITE, READ_WRITE, WRITE_READ = 1, 2, 3, 7
    _g_err = 0

    def __init__(self):
        super().__init__()
        self._g_f = None
        self._g_text = ""
        self._g_pos = 0

    @staticmethod
    def open(path, flags):
        host = to_host(path)
        fa = FileAccess()
        try:
            if flags == FileAccess.READ:
                if not os.path.isfile(host):
                    FileAccess._g_err = rt.ERR["ERR_FILE_NOT_FOUND"]
                    return None
                with open(host, "r", encoding="utf-8", errors="replace") as f:
                    fa._g_text = f.read()
            else:
                os.makedirs(os.path.dirname(host) or ".", exist_ok=True) if path.startswith("user://") else None
                fa._g_f = open(host, "w" if flags in (FileAccess.WRITE, FileAccess.WRITE_READ) else "a", encoding="utf-8")
        except OSError:
            FileAccess._g_err = rt.ERR["ERR_FILE_CANT_OPEN"]
            return None
        FileAccess._g_err = 0
        return fa

    @staticmethod
    def file_exists(path):
        return os.path.isfile(to_host(path))

    @staticmethod
    def get_open_error(): return FileAccess._g_err

    @staticmethod
    def get_file_as_string(path, ):
        fa = FileAccess.open(path, FileAccess.READ)
        return fa.get_as_text() if fa else ""

    @staticmethod
    def get_modified_time(path):
        try:
            return int(os.path.getmtime(to_host(path)))
        except OSError:
            return 0

    def get_as_text(self, skip_cr=False): return self._g_text
    def store_string(self, s):
        self._g_f.write(s)
        return True
    def store_line(self, s):
        self._g_f.write(s + "\n")
        return True
    def get_length(self): return len(self._g_text.encode())
    def eof_reached(self): return self._g_pos >= len(self._g_text)
    def get_line(self):
        i = self._g_text.find("\n", self._g_pos)
        j = len(self._g_text) if i < 0 else i
        s = self._g_text[self._g_pos:j]
        self._g_pos = j + 1
        return s
    def flush(self):
        if self._g_f:
            self._g_f.flush()
    def close(self):
        if self._g_f:
            self._g_f.close()
            self._g_f = None
    def is_open(self): return True


class DirAccess(RefCounted):
    @staticmethod
    def copy_absolute(src, dst, chmod=-1):
        s, d = to_host(src), to_host(dst)
        if not os.path.isfile(s):
            return rt.ERR["ERR_FILE_NOT_FOUND"]
        try:
            shutil.copyfile(s, d)
        except OSError:
            return rt.ERR["ERR_FILE_CANT_WRITE"]
        return 0

    @staticmethod
    def rename_absolute(src, dst):
        s, d = to_host(src), to_host(dst)
        if not os.path.exists(s):
            return rt.ERR["ERR_FILE_NOT_FOUND"]
        try:
            os.replace(s, d)
        except OSError:
            return rt.ERR["ERR_FILE_CANT_WRITE"]
        return 0

    @staticmethod
    def remove_absolute(p):
        h = to_host(p)
        if not os.path.exists(h):
            return rt.ERR["ERR_FILE_NOT_FOUND"]
        os.remove(h)
        return 0

    @staticmethod
    def file_exists(p): return os.path.isfile(to_host(p))
    @staticmethod
    def dir_exists_absolute(p): return os.path.isdir(to_host(p))
    @staticmethod
    def make_dir_recursive_absolute(p):
        os.makedirs(to_host(p), exist_ok=True)
        return 0

    @staticmethod
    def open(path):
        h = to_host(path)
        if not os.path.isdir(h):
            return None
        d = DirAccess()
        d._g_dir = h
        return d

    def get_files(self): return PackedStringArray(sorted(f for f in os.listdir(self._g_dir) if os.path.isfile(os.path.join(self._g_dir, f))))
    def get_directories(self): return PackedStringArray(sorted(f for f in os.listdir(self._g_dir) if os.path.isdir(os.path.join(self._g_dir, f))))


class ResourceLoader(Object):
    @staticmethod
    def exists(path, type_hint=""):
        h = to_host(path)
        if os.path.exists(h):
            return True
        f = State.hooks.get("load")
        return bool(path.endswith(".gd") and f and f(path) is not None)

    @staticmethod
    def load(path, type_hint="", cache_mode=1):
        if path.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
            im = Image.load_from_file(path)
            return ImageTexture.create_from_image(im) if im else None
        f = State.hooks.get("load")
        return f(path) if f else None


class ClassDB(Object):
    @staticmethod
    def class_exists(n): return n in NS_STUBS
    @staticmethod
    def can_instantiate(n): return n in NS_STUBS
    @staticmethod
    def instantiate(n): return NS_STUBS[n].new()


# ------------------------------------------------------------------ json

def _json_fix(v):
    if isinstance(v, bool) or v is None or isinstance(v, str):
        return v
    if isinstance(v, int):
        return float(v)
    if isinstance(v, list):
        return [_json_fix(x) for x in v]
    if isinstance(v, dict):
        return {k: _json_fix(x) for k, x in v.items()}
    return v


def _jstr(v, indent, level, sort_keys, full):
    if v is None:
        return "null"
    if v is True:
        return "true"
    if v is False:
        return "false"
    c = v.__class__
    if c is int:
        return str(v)
    if c is float:
        if v == int(v) and abs(v) < 1e15:
            return "%d.0" % int(v)
        return fmt_float(v) if not full else repr(v)
    if c is str:
        return _json.dumps(v, ensure_ascii=False)
    if c in (Vector2, Vector2i, Vector3, Color, Rect2):
        return _json.dumps(str(v))
    nl = "\n" + indent * (level + 1) if indent else ""
    nlend = "\n" + indent * level if indent else ""
    sep = ": " if indent else ":"
    if isinstance(v, list):
        if not v:
            return "[]"
        return "[" + nl + ("," + nl).join(_jstr(x, indent, level + 1, sort_keys, full) for x in v) + nlend + "]"
    if isinstance(v, dict):
        if not v:
            return "{}"
        keys = sorted(v, key=lambda k: str(k)) if sort_keys else list(v)
        return "{" + nl + ("," + nl).join(_json.dumps(str(k), ensure_ascii=False) + sep + _jstr(v[k], indent, level + 1, sort_keys, full)
                                          for k in keys) + nlend + "}"
    return _json.dumps(g_str(v))


class JSON(RefCounted):
    def __init__(self):
        super().__init__()
        self.data = None
        self._g_msg = ""
        self._g_line = 0

    @staticmethod
    def stringify(data, indent="", sort_keys=True, full_precision=False):
        return _jstr(data, indent, 0, sort_keys, full_precision)

    @staticmethod
    def parse_string(text):
        try:
            return _json_fix(_json.loads(text, parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c))))
        except Exception:
            return None

    def parse(self, text, keep_text=False):
        try:
            self.data = _json_fix(_json.loads(text, parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c))))
            return 0
        except Exception as e:
            self._g_msg = str(e)
            self.data = None
            return rt.ERR["ERR_PARSE_ERROR"]

    def get_error_message(self): return self._g_msg
    def get_error_line(self): return self._g_line


# ------------------------------------------------------------------ singletons and misc

class ProjectSettings(Object):
    _g_values = {"display/window/size/viewport_width": 1920, "display/window/size/viewport_height": 1080}

    @classmethod
    def get_setting(cls, name, default=None): return cls._g_values.get(name, default)
    @classmethod
    def set_setting(cls, name, v): cls._g_values[name] = v
    @classmethod
    def has_setting(cls, name): return name in cls._g_values
    @classmethod
    def globalize_path(cls, p): return to_host(p)


class Engine(Object):
    max_fps = 0
    time_scale = 1.0
    physics_ticks_per_second = 60

    @classmethod
    def get_frames_per_second(cls): return 60.0
    @classmethod
    def is_editor_hint(cls): return False
    @classmethod
    def get_version_info(cls): return {"major": 4, "minor": 8, "patch": 0, "string": "4.8.0"}
    @classmethod
    def has_singleton(cls, n): return False


class DisplayServer(Object):
    WINDOW_MODE_WINDOWED, WINDOW_MODE_MINIMIZED, WINDOW_MODE_MAXIMIZED, WINDOW_MODE_FULLSCREEN = 0, 1, 2, 3
    WINDOW_MODE_EXCLUSIVE_FULLSCREEN = 4
    WINDOW_FLAG_RESIZE_DISABLED, WINDOW_FLAG_BORDERLESS = 0, 3
    VSYNC_DISABLED, VSYNC_ENABLED, VSYNC_ADAPTIVE, VSYNC_MAILBOX = 0, 1, 2, 3
    _g_state = {}

    @classmethod
    def window_set_mode(cls, m, w=0): cls._g_state["mode"] = m
    @classmethod
    def window_get_mode(cls, w=0): return cls._g_state.get("mode", 0)
    @classmethod
    def window_set_flag(cls, f, v, w=0): cls._g_state["flag%d" % f] = v
    @classmethod
    def window_set_vsync_mode(cls, m, w=0): cls._g_state["vsync"] = m
    @classmethod
    def window_get_current_screen(cls, w=0): return 0
    @classmethod
    def screen_get_position(cls, s=-1): return Vector2i(0, 0)
    @classmethod
    def screen_get_size(cls, s=-1): return Vector2i(2560, 1440)
    @classmethod
    def window_set_position(cls, p, w=0): pass
    @classmethod
    def window_set_size(cls, p, w=0): pass
    @classmethod
    def window_get_size(cls, w=0): return Vector2i(1920, 1080)
    @classmethod
    def mouse_set_mode(cls, m): Input.mouse_mode = m
    @classmethod
    def clipboard_set(cls, s): pass
    @classmethod
    def window_set_title(cls, t, w=0): pass


class AudioServer(Object):
    @classmethod
    def get_bus_index(cls, n): return 0
    @classmethod
    def set_bus_volume_db(cls, i, db): pass
    @classmethod
    def get_bus_volume_db(cls, i): return 0.0
    @classmethod
    def set_bus_mute(cls, i, m): pass
    @classmethod
    def get_bus_count(cls): return 1


class OS(Object):
    @classmethod
    def get_name(cls): return "macOS"
    @classmethod
    def has_feature(cls, f): return f in ("macos", "debug", "editor_hint_off")
    @classmethod
    def get_user_data_dir(cls): return USER_ROOT
    @classmethod
    def is_debug_build(cls): return True
    @classmethod
    def get_environment(cls, n): return os.environ.get(n, "")
    @classmethod
    def has_environment(cls, n): return n in os.environ
    @classmethod
    def get_cmdline_user_args(cls): return PackedStringArray()
    @classmethod
    def get_cmdline_args(cls): return PackedStringArray()
    @classmethod
    def get_locale(cls): return "en_US"
    @classmethod
    def shell_open(cls, u): return 0
    @classmethod
    def get_executable_path(cls): return "/Applications/Godot.app"
    @classmethod
    def delay_msec(cls, ms): pass
    @classmethod
    def get_ticks_msec(cls): return Time.get_ticks_msec()
    _g_loggers = []
    @classmethod
    def add_logger(cls, lg): cls._g_loggers.append(lg)
    @classmethod
    def remove_logger(cls, lg):
        if lg in cls._g_loggers:
            cls._g_loggers.remove(lg)


class Time(Object):
    _g_ms = None

    @classmethod
    def get_ticks_msec(cls): return int(cls._g_ms if cls._g_ms is not None else _time.monotonic() * 1000)
    @classmethod
    def get_ticks_usec(cls): return cls.get_ticks_msec() * 1000
    @classmethod
    def get_unix_time_from_system(cls): return _time.time()
    @classmethod
    def get_datetime_dict_from_system(cls, utc=False):
        t = _time.gmtime() if utc else _time.localtime()
        return {"year": t.tm_year, "month": t.tm_mon, "day": t.tm_mday, "hour": t.tm_hour, "minute": t.tm_min, "second": t.tm_sec}
    @classmethod
    def get_date_string_from_system(cls, utc=False): return _time.strftime("%Y-%m-%d")
    @classmethod
    def get_time_string_from_system(cls, utc=False): return _time.strftime("%H:%M:%S")


class Logger(RefCounted):
    """Base of custom loggers. Test API: _g_emit(...) calls _log_error like the engine does."""
    ERROR_TYPE_ERROR, ERROR_TYPE_WARNING, ERROR_TYPE_SCRIPT, ERROR_TYPE_SHADER = 0, 1, 2, 3

    def _log_error(self, function, file, line, code, rationale, editor_notify, error_type, script_backtraces): pass
    def _log_message(self, message, error): pass


class Mutex(RefCounted):
    def lock(self): pass
    def unlock(self): pass
    def try_lock(self): return True


class Performance(Object):
    """get_monitor: test_values[monitor] if set, else counts of the fake tree (OBJECT_NODE_COUNT = nodes under the root)."""
    TIME_FPS, OBJECT_COUNT, OBJECT_NODE_COUNT, MEMORY_STATIC = 0, 1, 2, 3
    test_values = {}

    @classmethod
    def get_monitor(cls, m):
        if m in cls.test_values:
            return float(cls.test_values[m])
        if m == cls.OBJECT_NODE_COUNT:
            return float(sum(1 for _ in TREE.root._g_walk()))
        if m == cls.OBJECT_COUNT:
            return float(sum(1 for _ in TREE.root._g_walk()) + 25)
        if m == cls.MEMORY_STATIC:
            return 64.0 * 1024 * 1024
        return 60.0


class RandomNumberGenerator(RefCounted):
    _g_props = ("seed", "state")

    def __init__(self):
        super().__init__()
        import random
        self._g_r = random.Random(1)
        self.seed = 0
        self.state = 0

    def __setattr__(self, k, v):
        object.__setattr__(self, k, v)
        if k == "seed":
            self._g_r.seed(v)

    def randomize(self): self._g_r.seed(_time.time())
    def randf(self): return self._g_r.random()
    def randi(self): return self._g_r.randrange(0, 2 ** 32)
    def randf_range(self, a, b): return self._g_r.uniform(a, b)
    def randi_range(self, a, b): return self._g_r.randint(min(a, b), max(a, b))
    def randfn(self, mean=0.0, dev=1.0): return self._g_r.gauss(mean, dev)


# ------------------------------------------------------------------ stand-ins for classes written by other agents

class AudioBus(Object):
    last = None

    @staticmethod
    def apply_settings(d):
        AudioBus.last = dict(d) if isinstance(d, dict) else d


class Controls(Object):
    """Stand-in of scripts/app/controls.gd: the same binding model (3 slots: key, mouse, pad) and the same rules, kept in memory.
    prompt() answers with the first bound label only (the real one joins key and mouse), so existing previews do not change."""
    _PROMPTS = {"light": "J", "heavy": "K", "musou": "L", "jump": "Space", "dodge": "Shift", "guard": "'", "face": "P",
                "lock": "Tab", "pause": "Esc", "move_left": "A", "move_right": "D", "move_forward": "W", "move_back": "S",
                "cam_left": "Left", "cam_right": "Right", "cam_up": "Up", "cam_down": "Down"}
    _ACTIONS = ["move_left", "move_right", "move_forward", "move_back", "cam_left", "cam_right", "cam_up", "cam_down", "light",
                "heavy", "musou", "jump", "guard", "dodge", "face", "lock", "pause"]
    _b = None
    _BTN = {0: ("A", "Cross", "B"), 1: ("B", "Circle", "A"), 2: ("X", "Square", "Y"), 3: ("Y", "Triangle", "X"), 4: "View",
            5: "Guide", 6: "Menu", 7: "L3", 8: "R3", 9: "LB", 10: "RB", 11: "D-Pad Up", 12: "D-Pad Down", 13: "D-Pad Left",
            14: "D-Pad Right"}
    _MOUSE = {1: "LMB", 2: "RMB", 3: "MMB", 4: "Wheel Up", 5: "Wheel Down", 6: "Wheel Left", 7: "Wheel Right", 8: "Mouse 4", 9: "Mouse 5"}

    @staticmethod
    def _defaults():
        K = rt.KEYS
        key = lambda n: {"t": "key", "code": K[n]}
        pad = lambda b: {"t": "pad_btn", "btn": b}
        axis = lambda a, d: {"t": "pad_axis", "axis": a, "dir": d}
        mouse = lambda b: {"t": "mouse", "btn": b}
        return {
            "move_left": [key("KEY_A"), None, axis(0, -1)], "move_right": [key("KEY_D"), None, axis(0, 1)],
            "move_forward": [key("KEY_W"), None, axis(1, -1)], "move_back": [key("KEY_S"), None, axis(1, 1)],
            "cam_left": [key("KEY_LEFT"), None, axis(2, -1)], "cam_right": [key("KEY_RIGHT"), None, axis(2, 1)],
            "cam_up": [key("KEY_UP"), None, axis(3, -1)], "cam_down": [key("KEY_DOWN"), None, axis(3, 1)],
            "light": [key("KEY_J"), mouse(1), pad(2)], "heavy": [key("KEY_K"), mouse(2), pad(3)],
            "musou": [key("KEY_L"), None, pad(1)], "jump": [key("KEY_SPACE"), None, pad(0)],
            "guard": [key("KEY_APOSTROPHE"), None, pad(9)], "dodge": [key("KEY_SHIFT"), None, pad(10)],
            "face": [key("KEY_P"), None, pad(8)], "lock": [key("KEY_TAB"), None, pad(7)],
            "pause": [key("KEY_ESCAPE"), None, pad(6)]}

    @staticmethod
    def _bind():
        if Controls._b is None:
            Controls._b = Controls._defaults()
        return Controls._b

    @staticmethod
    def _slot_of(e):
        if isinstance(e, InputEventKey): return 0
        if isinstance(e, InputEventMouseButton): return 1
        if isinstance(e, (InputEventJoypadButton, InputEventJoypadMotion)): return 2
        return -1

    @staticmethod
    def _noise(e):
        if isinstance(e, InputEventJoypadMotion): return abs(e.axis_value) < 0.5
        if isinstance(e, InputEventMouseMotion): return e.relative.length() < 4.0
        return False

    @staticmethod
    def _spec(e):
        if isinstance(e, InputEventKey): return {"t": "key", "code": int(e.physical_keycode or e.keycode)}
        if isinstance(e, InputEventMouseButton): return {"t": "mouse", "btn": int(e.button_index)}
        if isinstance(e, InputEventJoypadButton): return {"t": "pad_btn", "btn": int(e.button_index)}
        if isinstance(e, InputEventJoypadMotion): return {"t": "pad_axis", "axis": int(e.axis), "dir": -1 if e.axis_value < 0 else 1}
        return None

    @staticmethod
    def _allowed(action, e):
        s = Controls._spec(e)
        if Controls._noise(e) or s is None: return False
        if s["t"] == "key": return action == "pause" or s["code"] != rt.KEYS["KEY_ESCAPE"]
        if s["t"] == "mouse": return not action.startswith("move_")
        return True

    @staticmethod
    def _label(s, full):
        if s is None: return ""
        if s["t"] == "key":
            c = s["code"]
            names = {rt.KEYS["KEY_ESCAPE"]: "Esc", rt.KEYS["KEY_APOSTROPHE"]: "'"}
            return names.get(c, key_name(c))
        if s["t"] == "mouse": return Controls._MOUSE.get(s["btn"], "Mouse %d" % s["btn"])
        if s["t"] == "pad_btn":
            v = Controls._BTN.get(s["btn"], "Button %d" % s["btn"])
            return v[0] if isinstance(v, tuple) else v
        if s["axis"] in (4, 5): return ("LT", "RT")[s["axis"] - 4]
        stick = "Left Stick" if s["axis"] < 2 else "Right Stick"
        if not full: return stick
        if s["axis"] % 2 == 0: return stick + (" Left" if s["dir"] < 0 else " Right")
        return stick + (" Up" if s["dir"] < 0 else " Down")

    @staticmethod
    def _slots(action): return Controls._bind().get(action, [None, None, None])

    @staticmethod
    def prompt(action):
        for s in Controls._slots(action):
            if s is not None: return Controls._label(s, False)
        return Controls._PROMPTS.get(action, "")
    @staticmethod
    def prompt_all(action):
        parts = [Controls._label(s, False) for s in Controls._slots(action) if s is not None]
        return " / ".join(parts) if parts else "-"
    @staticmethod
    def slot_label(action, slot):
        s = Controls._slots(action)[slot] if 0 <= slot < 3 else None
        return Controls._label(s, True) if s is not None else "-"
    @staticmethod
    def event_label(e, full=True): return Controls._label(Controls._spec(e), full)
    @staticmethod
    def bindings(): return {a: [dict(s) if s is not None else None for s in v] for a, v in Controls._bind().items()}
    @staticmethod
    def load_bindings(d):
        b = Controls._bind()
        for a, slots in d.items():
            if a not in b or not isinstance(slots, list): continue
            for i in range(min(len(slots), 3)):
                s = slots[i]
                if s is None: b[a][i] = None
                elif isinstance(s, dict) and s.get("t") in ("key", "mouse", "pad_btn", "pad_axis"):
                    e = Controls._event(s)
                    if e is not None and Controls._slot_of(e) == i and Controls._allowed(a, e): b[a][i] = Controls._spec(e)

    @staticmethod
    def _event(s):
        t = s.get("t")
        if t == "key":
            e = InputEventKey(); e.physical_keycode = e.keycode = int(s.get("code", 0)); return e if e.keycode > 0 else None
        if t == "mouse":
            e = InputEventMouseButton(); e.button_index = int(s.get("btn", 0)); return e if 1 <= e.button_index <= 9 else None
        if t == "pad_btn":
            e = InputEventJoypadButton(); e.button_index = int(s.get("btn", -1)); return e if 0 <= e.button_index < 128 else None
        if t == "pad_axis":
            e = InputEventJoypadMotion(); e.axis = int(s.get("axis", -1)); e.axis_value = float(s.get("dir", 0))
            return e if 0 <= e.axis < 10 and abs(e.axis_value) == 1.0 else None
        return None

    @staticmethod
    def actions(): return list(Controls._ACTIONS)
    @staticmethod
    def setup():
        Controls._bind()
        for a in Controls._ACTIONS:
            InputMap.add_action(a)
    @staticmethod
    def device(): return "kbm"
    @staticmethod
    def note_event(e): pass
    @staticmethod
    def move_vector(): return Vector2()
    @staticmethod
    def look_vector(): return Vector2()
    @staticmethod
    def reset(action=""):
        d = Controls._defaults()
        for a in Controls._ACTIONS:
            if action == "" or action == a: Controls._bind()[a] = d[a]
    @staticmethod
    def conflicts(e):
        s = Controls._spec(e)
        if s is None or Controls._noise(e): return ""
        for a in Controls._ACTIONS:
            if s in Controls._slots(a): return a
        return ""
    @staticmethod
    def rebind(action, event, slot=-1):
        if action not in Controls._ACTIONS or event is None or not Controls._allowed(action, event): return False
        Controls._bind()[action][Controls._slot_of(event)] = Controls._spec(event)
        return True


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return _json.load(f)
    except (OSError, ValueError):
        return None


class GameData(Object):
    """Reads next/game/data/<kind>/<id>.json; a missing file falls back to tools/ui/fixtures (whole id, never per field)."""
    root = "res://"

    @staticmethod
    def _get(kind, id_):
        h = to_host("res://data/%s/%s.json" % (kind, id_))
        d = _read_json(h) if os.path.isfile(h) else None
        return d if isinstance(d, dict) else {}

    @staticmethod
    def hero(id): return GameData._get("heroes", id)
    @staticmethod
    def weapon(id): return GameData._get("weapons", id)
    @staticmethod
    def campaign(id): return GameData._get("campaigns", id)

    @staticmethod
    def index():
        d = _read_json(to_host("res://data/index.json"))
        return d if isinstance(d, dict) else {}

    @staticmethod
    def hero_ids(kingdom=""):
        out = []
        for k, ids in GameData.index().get("heroes", {}).items():
            if kingdom == "" or k == kingdom:
                out.extend(str(i) for i in ids)
        return out

    @staticmethod
    def campaign_ids(): return [str(i) for i in GameData.index().get("campaigns", [])]

    @staticmethod
    def kingdom_of(id):
        for k, ids in GameData.index().get("heroes", {}).items():
            if id in ids:
                return k
        return str(GameData.hero(id).get("kingdom", ""))

    @staticmethod
    def reload(): pass

    @staticmethod
    def v3(a):
        if len(a) >= 3:
            return Vector3(a[0], a[1], a[2])
        if len(a) == 2:
            return Vector3(a[0], 0.0, a[1])
        return Vector3()

    @staticmethod
    def color(s, palette=None):
        if s.startswith("#"):
            return Color.html(s)
        v = (palette or {}).get(s)
        if isinstance(v, str) and v.startswith("#"):
            return Color.html(v)
        return Color(1, 1, 1, 1)


# ------------------------------------------------------------------ 3D stubs for HeroView3D (they only hold values, nothing is rendered)

class SubViewportContainer(Control):
    _g_props = ("stretch", "stretch_shrink")

    def __init__(self):
        super().__init__()
        self.stretch, self.stretch_shrink = False, 1


class SubViewport(Viewport):
    _g_props = ("own_world_3d", "transparent_bg", "handle_input_locally", "render_target_update_mode")
    UPDATE_DISABLED, UPDATE_ONCE, UPDATE_WHEN_VISIBLE, UPDATE_WHEN_PARENT_VISIBLE, UPDATE_ALWAYS = 0, 1, 2, 3, 4

    def __init__(self):
        super().__init__()
        self.own_world_3d, self.transparent_bg, self.handle_input_locally = False, False, True
        self.render_target_update_mode = 2


class Light3D(Node3D):
    _g_props = ("light_color", "light_energy", "shadow_enabled")

    def __init__(self):
        super().__init__()
        self.light_color, self.light_energy, self.shadow_enabled = Color(1, 1, 1, 1), 1.0, False


class DirectionalLight3D(Light3D):
    pass


class OmniLight3D(Light3D):
    _g_props = ("omni_range",)

    def __init__(self):
        super().__init__()
        self.omni_range = 5.0


class GeometryInstance3D(Node3D):
    _g_props = ("cast_shadow", "material_override")
    SHADOW_CASTING_SETTING_OFF, SHADOW_CASTING_SETTING_ON, SHADOW_CASTING_SETTING_DOUBLE_SIDED, SHADOW_CASTING_SETTING_SHADOWS_ONLY = 0, 1, 2, 3

    def __init__(self):
        super().__init__()
        self.cast_shadow, self.material_override = 1, None


class MeshInstance3D(GeometryInstance3D):
    _g_props = ("mesh",)

    def __init__(self):
        super().__init__()
        self.mesh = None


class _Mesh(Resource):
    pass


class CylinderMesh(_Mesh):
    _g_props = ("top_radius", "bottom_radius", "height", "radial_segments", "rings")

    def __init__(self):
        super().__init__()
        self.top_radius, self.bottom_radius, self.height, self.radial_segments, self.rings = 0.5, 0.5, 2.0, 64, 4


class TorusMesh(_Mesh):
    _g_props = ("inner_radius", "outer_radius", "rings", "ring_segments")

    def __init__(self):
        super().__init__()
        self.inner_radius, self.outer_radius, self.rings, self.ring_segments = 0.5, 1.0, 64, 32


class StandardMaterial3D(Material):
    _g_props = ("albedo_color", "metallic", "roughness", "emission_enabled", "emission", "emission_energy_multiplier")

    def __init__(self):
        super().__init__()
        self.albedo_color, self.metallic, self.roughness = Color(1, 1, 1, 1), 0.0, 1.0
        self.emission_enabled, self.emission, self.emission_energy_multiplier = False, Color(0, 0, 0, 1), 1.0


class Environment(Resource):
    _g_props = ("background_mode", "ambient_light_source", "ambient_light_color", "ambient_light_energy", "tonemap_mode")
    BG_CLEAR_COLOR, BG_COLOR, BG_SKY = 0, 1, 2
    AMBIENT_SOURCE_BG, AMBIENT_SOURCE_DISABLED, AMBIENT_SOURCE_COLOR, AMBIENT_SOURCE_SKY = 0, 1, 2, 3
    TONE_MAPPER_LINEAR, TONE_MAPPER_REINHARDT, TONE_MAPPER_FILMIC, TONE_MAPPER_ACES = 0, 1, 2, 3

    def __init__(self):
        super().__init__()
        self.background_mode, self.ambient_light_source, self.ambient_light_energy, self.tonemap_mode = 0, 0, 1.0, 0
        self.ambient_light_color = Color(0, 0, 0, 1)


STANDINS = {"AudioBus": AudioBus, "Controls": Controls, "GameData": GameData}


def collect_draw(root, base=(1.0, 0.0, 0.0, 1.0, 0.0, 0.0), pmod=None, out=None):
    """Runs _draw() of a node tree and returns all recorded draw calls with node offsets applied."""
    if out is None:
        out = []
    if isinstance(root, CanvasItem):
        if not root.visible or root._g_freed:
            return out
        root._g_calls = []
        root._g_xf = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
        root._g_pmod = pmod
        if type(root)._draw is not Node._draw or isinstance(root, (ColorRect, TextureRect)):
            root._draw()
        for c in root._g_calls:
            out.append((c[0], _compose(base, c[1])) + tuple(c[2:]))
        m = root.modulate
        pm = (m.r * (pmod[0] if pmod else 1), m.g * (pmod[1] if pmod else 1), m.b * (pmod[2] if pmod else 1), m.a * (pmod[3] if pmod else 1))
        pm = None if pm == (1, 1, 1, 1) else pm
        pos = getattr(root, "position", None)
        base = _compose(base, (1.0, 0.0, 0.0, 1.0, pos.x, pos.y)) if isinstance(pos, Vector2) and not root.top_level else base
        pmod = pm
    for ch in root._g_children:
        collect_draw(ch, base, pmod, out)
    return out


def _compose(A, B):
    a1, b1, c1, d1, e1, f1 = A
    a2, b2, c2, d2, e2, f2 = B
    return (a1 * a2 + c1 * b2, b1 * a2 + d1 * b2, a1 * c2 + c1 * d2, b1 * c2 + d1 * d2,
            a1 * e2 + c1 * f2 + e1, b1 * e2 + d1 * f2 + f1)


NS_STUBS = {}


def _register():
    g = globals()
    for n, v in list(g.items()):
        if isinstance(v, type) and issubclass(v, Object) and not n.startswith("_"):
            NS_STUBS[n] = v
    NS_STUBS["Signal"] = Signal


_register()


def reset_state():
    """Fresh engine singletons for a new environment (one per shot or per test)."""
    global TREE
    Input._g_reset()
    InputMap._g_reset()
    Performance.test_values = {}
    OS._g_loggers = []
    Engine.max_fps = 0
    DisplayServer._g_state = {}
    AudioBus.last = None
    Controls._b = None
    FileAccess._g_err = 0
    Time._g_ms = None
    TREE = SceneTree()
    State.rng.seed(12345)
    fonts.font_index()


def make_namespace():
    """Base namespace: runtime functions and constants + every engine stub class."""
    ns = rt.make_globals()
    ns.update(NS_STUBS)
    ns["Callable"] = Callable
    ns["_gd_unset"] = object()
    ns["_gd_any"] = None
    ns["_gd_inf"] = None
    ns["__builtins__"] = {"__build_class__": __build_class__, "__name__": "gdlite", "staticmethod": staticmethod,
                          "super": super, "object": object, "isinstance": isinstance, "classmethod": classmethod}
    return ns
