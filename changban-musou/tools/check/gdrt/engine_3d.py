"""Hand-written engine classes: CanvasItem, Node2D, Control, Node3D, Camera3D, VisualInstance3D, MeshInstance3D."""
import math

from . import config
from .errors import GDError
from .obj import Signal
from . import engine as E
from .engine import cls, register, API
from .engine_node import Node, _order_key

_vec = None


def V():
    global _vec
    if _vec is None:
        from . import vec, xform
        _vec = type("M", (), {})()
        for n in ("Vector2", "Vector3", "Vector2i", "Rect2", "Color", "AABB", "Plane"):
            setattr(_vec, n, getattr(vec, n, None))
        from .color import Color
        _vec.Color = Color
        for n in ("Basis", "Transform3D", "Transform2D", "Quaternion", "Projection"):
            setattr(_vec, n, getattr(xform, n))
    return _vec


_V3 = None
_B = None
_T3 = None


def _m():
    return V()


# ----------------------------------------------------------------------------------------------------------------
# CanvasItem
# ----------------------------------------------------------------------------------------------------------------
class CanvasItem(Node):
    _gd_native = "CanvasItem"

    def _gd_construct(self):
        Node._gd_construct(self)
        d = self.__dict__
        d["_visible"] = True
        d["_drawing"] = False
        d["_draw_count"] = 0
        d["_modulate"] = None
        d["_ci_top"] = False

    # visibility
    @property
    def visible(self):
        return self.__dict__["_visible"]

    @visible.setter
    def visible(self, v):
        self.set_visible(v)

    def set_visible(self, v):
        d = self.__dict__
        v = bool(v)
        if d["_visible"] == v:
            return
        d["_visible"] = v
        if v:
            self.queue_redraw()
        self.visibility_changed.emit()
        if v:
            pass
        else:
            pass

    def is_visible(self):
        return self.__dict__["_visible"]

    def is_visible_in_tree(self):
        n = self
        while n is not None:
            if isinstance(n, CanvasItem) and not n.__dict__["_visible"]:
                return False
            n = n.__dict__["_parent"]
        return self.__dict__["_tree"] is not None

    def show(self):
        self.set_visible(True)

    def hide(self):
        self.set_visible(False)

    # drawing
    def queue_redraw(self):
        t = self.__dict__["_tree"]
        if t is not None:
            t.__dict__["_redraw"].add(self)

    def _gd_do_draw(self):
        d = self.__dict__
        if not self.is_visible_in_tree():
            return
        d["_drawing"] = True
        try:
            f = getattr(type(self), "_draw", None)
            if f is not None:
                f(self)
            self._gd_notify(30)         # NOTIFICATION_DRAW
            self.draw.emit()
        finally:
            d["_drawing"] = False

    def _gd_propagate_enter(self, tree):
        Node._gd_propagate_enter(self, tree)
        tree.__dict__["_redraw"].add(self)

    def get_canvas_item(self):
        return self.get_rid() if hasattr(self, "get_rid") else None

    def get_global_mouse_position(self):
        from . import singletons
        return singletons.get("Input")._mouse_pos

    def get_local_mouse_position(self):
        return self.get_global_mouse_position()

    def get_viewport_rect(self):
        vp = self.get_viewport()
        return vp.get_visible_rect() if vp is not None else _m().Rect2()

    def get_world_2d(self):
        return None

    def get_canvas_transform(self):
        return _m().Transform2D()

    def get_global_transform_with_canvas(self):
        return self.get_global_transform()

    def get_screen_transform(self):
        return _m().Transform2D()

    def is_local_transform_notification_enabled(self):
        return False

    def set_notify_transform(self, enable):
        pass

    def set_notify_local_transform(self, enable):
        pass

    def make_canvas_position_local(self, p):
        return p

    def make_input_local(self, event):
        return event


def _make_draw(name, nargs_req, nargs_max):
    def draw(self, *args):
        d = self.__dict__
        if not d["_drawing"]:
            raise GDError("Drawing is only allowed inside this node's `_draw()`, functions connected to its `draw` signal, "
                          "or when it receives NOTIFICATION_DRAW.")
        n = len(args)
        if n < nargs_req or (nargs_max is not None and n > nargs_max):
            raise GDError("Invalid call to function '%s' in base '%s'. Expected %d to %s arguments." % (name, type(self)._gd_native, nargs_req, nargs_max))
        d["_draw_count"] += 1
        return None
    draw.__name__ = name
    return draw


for _n, _m_ in API.classes["CanvasItem"].methods.items():
    if _n.startswith("draw_") or _n in ("draw_set_transform", "draw_set_transform_matrix"):
        setattr(CanvasItem, _n, _make_draw(_n, sum(1 for a in _m_.args if a.default is None), None if _m_.vararg else len(_m_.args)))
register("CanvasItem", CanvasItem)


# ----------------------------------------------------------------------------------------------------------------
# Node2D
# ----------------------------------------------------------------------------------------------------------------
class Node2D(CanvasItem):
    _gd_native = "Node2D"

    def _gd_construct(self):
        CanvasItem._gd_construct(self)
        M = _m()
        d = self.__dict__
        d["_pos2"] = M.Vector2()
        d["_rot2"] = 0.0
        d["_scl2"] = M.Vector2(1.0, 1.0)
        d["_skew2"] = 0.0

    def _tform(self):
        d = self.__dict__
        return _m().Transform2D(d["_rot2"], d["_scl2"], d["_skew2"], d["_pos2"])

    @property
    def position(self):
        return self.__dict__["_pos2"]

    @position.setter
    def position(self, v):
        self.__dict__["_pos2"] = _v2(v)

    @property
    def rotation(self):
        return self.__dict__["_rot2"]

    @rotation.setter
    def rotation(self, v):
        self.__dict__["_rot2"] = float(v)

    @property
    def rotation_degrees(self):
        return math.degrees(self.__dict__["_rot2"])

    @rotation_degrees.setter
    def rotation_degrees(self, v):
        self.__dict__["_rot2"] = math.radians(float(v))

    @property
    def scale(self):
        return self.__dict__["_scl2"]

    @scale.setter
    def scale(self, v):
        self.__dict__["_scl2"] = _v2(v)

    @property
    def skew(self):
        return self.__dict__["_skew2"]

    @skew.setter
    def skew(self, v):
        self.__dict__["_skew2"] = float(v)

    @property
    def transform(self):
        return self._tform()

    @transform.setter
    def transform(self, t):
        d = self.__dict__
        d["_pos2"] = t.get_origin() if hasattr(t, "get_origin") else t.origin
        d["_rot2"] = t.get_rotation()
        d["_scl2"] = t.get_scale()
        d["_skew2"] = t.get_skew() if hasattr(t, "get_skew") else 0.0

    def _p2(self):
        p = self.__dict__["_parent"]
        return p if isinstance(p, CanvasItem) else None

    def get_global_transform(self):
        t = self._tform()
        p = self._p2()
        while p is not None:
            if isinstance(p, Node2D):
                t = p._tform() * t
            p = p._p2() if isinstance(p, Node2D) else None
        return t

    @property
    def global_transform(self):
        return self.get_global_transform()

    @global_transform.setter
    def global_transform(self, t):
        p = self._p2()
        if isinstance(p, Node2D):
            t = p.get_global_transform().affine_inverse() * t
        self.transform = t

    @property
    def global_position(self):
        return self.get_global_transform().get_origin()

    @global_position.setter
    def global_position(self, v):
        p = self._p2()
        if isinstance(p, Node2D):
            v = p.get_global_transform().affine_inverse().xform(v)
        self.position = v

    @property
    def global_rotation(self):
        return self.get_global_transform().get_rotation()

    @global_rotation.setter
    def global_rotation(self, v):
        t = self.get_global_transform()
        self.global_transform = _m().Transform2D(float(v), t.get_scale(), t.get_skew() if hasattr(t, "get_skew") else 0.0, t.get_origin())

    @property
    def global_scale(self):
        return self.get_global_transform().get_scale()

    @global_scale.setter
    def global_scale(self, v):
        t = self.get_global_transform()
        self.global_transform = _m().Transform2D(t.get_rotation(), v, t.get_skew() if hasattr(t, "get_skew") else 0.0, t.get_origin())

    def get_global_scale(self):
        return self.global_scale

    def set_global_scale(self, v):
        self.global_scale = v

    def get_position(self):
        return self.position

    def set_position(self, v):
        self.position = v

    def get_rotation(self):
        return self.rotation

    def set_rotation(self, v):
        self.rotation = v

    def get_scale(self):
        return self.scale

    def set_scale(self, v):
        self.scale = v

    def get_global_position(self):
        return self.global_position

    def set_global_position(self, v):
        self.global_position = v

    def get_global_rotation(self):
        return self.global_rotation

    def set_global_rotation(self, v):
        self.global_rotation = v

    def get_transform(self):
        return self.transform

    def set_transform(self, t):
        self.transform = t

    def set_global_transform(self, t):
        self.global_transform = t

    def rotate(self, radians):
        self.rotation = self.rotation + float(radians)

    def translate(self, offset):
        self.position = self.position + self._tform().basis_xform(offset)

    def global_translate(self, offset):
        self.global_position = self.global_position + offset

    def apply_scale(self, ratio):
        self.scale = self.scale * ratio

    def move_local_x(self, delta, scaled=False):
        t = self._tform()
        self.position = self.position + t.x * delta

    def move_local_y(self, delta, scaled=False):
        t = self._tform()
        self.position = self.position + t.y * delta

    def look_at(self, point):
        gp = self.global_position
        self.global_rotation = (point - gp).angle()

    def get_angle_to(self, point):
        return self.to_local(point).angle()

    def to_local(self, global_point):
        return self.get_global_transform().affine_inverse().xform(global_point)

    def to_global(self, local_point):
        return self.get_global_transform().xform(local_point)

    def get_relative_transform_to_parent(self, parent):
        t = self._tform()
        p = self._p2()
        while p is not None and p is not parent:
            if isinstance(p, Node2D):
                t = p._tform() * t
            p = p._p2() if isinstance(p, Node2D) else None
        return t


def _v2(v):
    M = _m()
    if type(v) is M.Vector2:
        return v
    if type(v).__name__ == "Vector2i":
        return M.Vector2(float(v.x), float(v.y))
    raise GDError("Invalid assignment of property or key with value of type '%s' on a base object of type 'Node2D'." % type(v).__name__)


register("Node2D", Node2D)


# ----------------------------------------------------------------------------------------------------------------
# Control (anchors, offsets, rect)
# ----------------------------------------------------------------------------------------------------------------
class Control(CanvasItem):
    _gd_native = "Control"

    def _gd_construct(self):
        CanvasItem._gd_construct(self)
        M = _m()
        d = self.__dict__
        d["_al"] = 0.0
        d["_at"] = 0.0
        d["_ar"] = 0.0
        d["_ab"] = 0.0
        d["_ol"] = 0.0
        d["_ot"] = 0.0
        d["_or"] = 0.0
        d["_ob"] = 0.0
        d["_cms"] = M.Vector2()
        d["_scl_c"] = M.Vector2(1.0, 1.0)
        d["_rot_c"] = 0.0
        d["_pivot"] = M.Vector2()
        d["_focus"] = False

    # parent size for anchor maths
    def _parent_size(self):
        p = self.__dict__["_parent"]
        if isinstance(p, Control):
            return p._rect_size()
        vp = self.get_viewport() if self.__dict__["_tree"] is not None else None
        if vp is not None:
            r = vp.get_visible_rect()
            return r.size
        from . import singletons
        s = singletons.window_size()
        return _m().Vector2(float(s.x), float(s.y))

    def _rect_pos(self):
        d = self.__dict__
        ps = self._parent_size()
        return _m().Vector2(d["_al"] * ps.x + d["_ol"], d["_at"] * ps.y + d["_ot"])

    def _rect_size(self):
        d = self.__dict__
        ps = self._parent_size()
        w = (d["_ar"] - d["_al"]) * ps.x + d["_or"] - d["_ol"]
        h = (d["_ab"] - d["_at"]) * ps.y + d["_ob"] - d["_ot"]
        cm = d["_cms"]
        mn = self.get_combined_minimum_size()
        return _m().Vector2(max(w, cm.x, mn.x), max(h, cm.y, mn.y))

    def get_minimum_size(self):
        return _m().Vector2()

    def get_combined_minimum_size(self):
        return _m().Vector2(max(self.__dict__["_cms"].x, self.get_minimum_size().x), max(self.__dict__["_cms"].y, self.get_minimum_size().y))

    @property
    def position(self):
        return self._rect_pos()

    @position.setter
    def position(self, v):
        self.set_position(v)

    def set_position(self, position, keep_offsets=False):
        d = self.__dict__
        p = self._rect_pos()
        dx = position.x - p.x
        dy = position.y - p.y
        d["_ol"] += dx
        d["_or"] += dx
        d["_ot"] += dy
        d["_ob"] += dy

    def get_position(self):
        return self._rect_pos()

    @property
    def size(self):
        return self._rect_size()

    @size.setter
    def size(self, v):
        self.set_size(v)

    def set_size(self, size, keep_offsets=False):
        d = self.__dict__
        ps = self._parent_size()
        sz = self._rect_size()
        size = _m().Vector2(max(size.x, self.get_combined_minimum_size().x), max(size.y, self.get_combined_minimum_size().y))
        pos = self._rect_pos()
        d["_or"] = pos.x + size.x - d["_ar"] * ps.x
        d["_ob"] = pos.y + size.y - d["_ab"] * ps.y
        self.resized.emit()

    def get_size(self):
        return self._rect_size()

    @property
    def custom_minimum_size(self):
        return self.__dict__["_cms"]

    @custom_minimum_size.setter
    def custom_minimum_size(self, v):
        self.__dict__["_cms"] = _v2(v)

    def set_custom_minimum_size(self, v):
        self.custom_minimum_size = v

    def get_custom_minimum_size(self):
        return self.__dict__["_cms"]

    @property
    def global_position(self):
        return self.get_global_position()

    @global_position.setter
    def global_position(self, v):
        self.set_global_position(v)

    def get_global_position(self):
        p = self.__dict__["_parent"]
        base = _m().Vector2()
        if isinstance(p, (Control, Node2D)):
            base = p.get_global_position() if isinstance(p, Control) else p.global_position
        return base + self._rect_pos()

    def set_global_position(self, position, keep_offsets=False):
        p = self.__dict__["_parent"]
        base = _m().Vector2()
        if isinstance(p, (Control, Node2D)):
            base = p.get_global_position() if isinstance(p, Control) else p.global_position
        self.set_position(position - base)

    def get_global_transform(self):
        return _m().Transform2D(0.0, self.get_global_position())

    def get_transform(self):
        return _m().Transform2D(0.0, self._rect_pos())

    def get_rect(self):
        p = self._rect_pos()
        s = self._rect_size()
        return _m().Rect2(p.x, p.y, s.x, s.y)

    def get_global_rect(self):
        p = self.get_global_position()
        s = self._rect_size()
        return _m().Rect2(p.x, p.y, s.x, s.y)

    def get_screen_position(self):
        return self.get_global_position()

    def get_parent_area_size(self):
        return self._parent_size()

    def get_parent_control(self):
        p = self.__dict__["_parent"]
        return p if isinstance(p, Control) else None

    # anchors and offsets
    def _anchor_prop(key):
        def g(self):
            return self.__dict__[key]

        def s(self, v):
            self.__dict__[key] = float(v)
        return property(g, s)

    anchor_left = _anchor_prop("_al")
    anchor_top = _anchor_prop("_at")
    anchor_right = _anchor_prop("_ar")
    anchor_bottom = _anchor_prop("_ab")
    offset_left = _anchor_prop("_ol")
    offset_top = _anchor_prop("_ot")
    offset_right = _anchor_prop("_or")
    offset_bottom = _anchor_prop("_ob")
    del _anchor_prop

    def set_anchor(self, side, anchor, keep_offset=True, push_opposite_anchor=True):
        k = ("_al", "_at", "_ar", "_ab")[int(side)]
        d = self.__dict__
        if keep_offset:
            ps = self._parent_size()
            pos = self._rect_pos()
            size = self._rect_size()
            d[k] = float(anchor)
            self._set_rect_keep(pos, size, ps)
        else:
            d[k] = float(anchor)

    def _set_rect_keep(self, pos, size, ps):
        d = self.__dict__
        d["_ol"] = pos.x - d["_al"] * ps.x
        d["_ot"] = pos.y - d["_at"] * ps.y
        d["_or"] = pos.x + size.x - d["_ar"] * ps.x
        d["_ob"] = pos.y + size.y - d["_ab"] * ps.y

    def set_offset(self, side, offset):
        self.__dict__[("_ol", "_ot", "_or", "_ob")[int(side)]] = float(offset)

    def get_offset(self, offset):
        return self.__dict__[("_ol", "_ot", "_or", "_ob")[int(offset)]]

    def get_anchor(self, side):
        return self.__dict__[("_al", "_at", "_ar", "_ab")[int(side)]]

    def set_anchors_preset(self, preset, keep_offsets=False):
        d = self.__dict__
        pos = self._rect_pos()
        size = self._rect_size()
        ps = self._parent_size()
        h = {0: (0, 0), 1: (1, 0), 2: (0, 1), 3: (1, 1), 4: (0, .5), 5: (.5, 0), 6: (1, .5), 7: (.5, 1), 8: (.5, .5)}
        p = int(preset)
        if p in h:
            ax, ay = h[p]
            d["_al"] = d["_ar"] = float(ax)
            d["_at"] = d["_ab"] = float(ay)
        elif p == 9:       # left wide
            d["_al"], d["_at"], d["_ar"], d["_ab"] = 0.0, 0.0, 0.0, 1.0
        elif p == 10:      # top wide
            d["_al"], d["_at"], d["_ar"], d["_ab"] = 0.0, 0.0, 1.0, 0.0
        elif p == 11:      # right wide
            d["_al"], d["_at"], d["_ar"], d["_ab"] = 1.0, 0.0, 1.0, 1.0
        elif p == 12:      # bottom wide
            d["_al"], d["_at"], d["_ar"], d["_ab"] = 0.0, 1.0, 1.0, 1.0
        elif p == 13:      # vcenter wide
            d["_al"], d["_at"], d["_ar"], d["_ab"] = 0.5, 0.0, 0.5, 1.0
        elif p == 14:      # hcenter wide
            d["_al"], d["_at"], d["_ar"], d["_ab"] = 0.0, 0.5, 1.0, 0.5
        elif p == 15:      # full rect
            d["_al"], d["_at"], d["_ar"], d["_ab"] = 0.0, 0.0, 1.0, 1.0
        if keep_offsets:
            self._set_rect_keep(pos, size, ps)

    def set_offsets_preset(self, preset, resize_mode=0, margin=0):
        d = self.__dict__
        ps = self._parent_size()
        size = self._rect_size() if resize_mode != 3 else _m().Vector2()
        p = int(preset)
        ax = d["_al"] * ps.x
        ay = d["_at"] * ps.y
        bx = d["_ar"] * ps.x
        by = d["_ab"] * ps.y
        if p in (0, 3, 4, 9) or p in (10, 12, 15) or p in (14,):
            pass
        # use the generic rule of Godot: offsets so that the rect keeps its minimum size / fills the anchor rect
        if p == 15:
            d["_ol"] = margin
            d["_ot"] = margin
            d["_or"] = -margin
            d["_ob"] = -margin
            return
        left = d["_al"] * ps.x
        top = d["_at"] * ps.y
        right = d["_ar"] * ps.x
        bottom = d["_ab"] * ps.y
        cm = self.get_combined_minimum_size()
        w = size.x if resize_mode in (0, 1) else cm.x
        h = size.y if resize_mode in (0, 2) else cm.y
        # horizontal
        if p in (0, 2, 4, 9):                       # left
            d["_ol"] = margin
            d["_or"] = margin + w
        elif p in (1, 3, 6, 11):                    # right
            d["_ol"] = -w - margin
            d["_or"] = -margin
        elif p in (5, 7, 8, 13):                    # horizontal center
            d["_ol"] = -w / 2
            d["_or"] = w / 2
        elif p in (10, 12, 14):                     # wide horizontally
            d["_ol"] = margin
            d["_or"] = -margin
        # vertical
        if p in (0, 1, 5, 10):                      # top
            d["_ot"] = margin
            d["_ob"] = margin + h
        elif p in (2, 3, 7, 12):                    # bottom
            d["_ot"] = -h - margin
            d["_ob"] = -margin
        elif p in (4, 6, 8, 14):                    # vertical center
            d["_ot"] = -h / 2
            d["_ob"] = h / 2
        elif p in (9, 11, 13):                      # wide vertically
            d["_ot"] = margin
            d["_ob"] = -margin

    def set_anchors_and_offsets_preset(self, preset, resize_mode=0, margin=0):
        self.set_anchors_preset(preset, False)
        self.set_offsets_preset(preset, resize_mode, margin)

    def set_anchor_and_offset(self, side, anchor, offset, push_opposite_anchor=False):
        self.set_anchor(side, anchor, False)
        self.set_offset(side, offset)

    def set_begin(self, position):
        self.__dict__["_ol"] = position.x
        self.__dict__["_ot"] = position.y

    def set_end(self, position):
        self.__dict__["_or"] = position.x
        self.__dict__["_ob"] = position.y

    def get_begin(self):
        return _m().Vector2(self.__dict__["_ol"], self.__dict__["_ot"])

    def get_end(self):
        return _m().Vector2(self.__dict__["_or"], self.__dict__["_ob"])

    @property
    def pivot_offset(self):
        return self.__dict__["_pivot"]

    @pivot_offset.setter
    def pivot_offset(self, v):
        self.__dict__["_pivot"] = _v2(v)

    # focus
    def grab_focus(self):
        self.__dict__["_focus"] = True

    def release_focus(self):
        self.__dict__["_focus"] = False

    def has_focus(self):
        return self.__dict__["_focus"]

    def set_focus_mode(self, mode):
        self.__dict__["focus_mode"] = int(mode)

    # theme lookups return defaults (no theme in the sim)
    def get_theme_color(self, name, theme_type=""):
        return _m().Color(1.0, 1.0, 1.0, 1.0)

    def get_theme_constant(self, name, theme_type=""):
        return 0

    def get_theme_font_size(self, name, theme_type=""):
        return 16

    def get_theme_stylebox(self, name, theme_type=""):
        return cls("StyleBoxEmpty")()

    def get_theme_font(self, name, theme_type=""):
        return None

    def get_theme_icon(self, name, theme_type=""):
        return None

    def get_theme_default_font_size(self):
        return 16

    def add_theme_color_override(self, name, color):
        self.__dict__.setdefault("_theme_over", {})[("color", str(name))] = color

    def add_theme_constant_override(self, name, c):
        self.__dict__.setdefault("_theme_over", {})[("const", str(name))] = c

    def add_theme_font_size_override(self, name, s):
        self.__dict__.setdefault("_theme_over", {})[("font_size", str(name))] = s

    def add_theme_stylebox_override(self, name, s):
        self.__dict__.setdefault("_theme_over", {})[("style", str(name))] = s

    def add_theme_font_override(self, name, f):
        self.__dict__.setdefault("_theme_over", {})[("font", str(name))] = f

    def add_theme_icon_override(self, name, i):
        self.__dict__.setdefault("_theme_over", {})[("icon", str(name))] = i

    def has_theme_color_override(self, name):
        return ("color", str(name)) in self.__dict__.get("_theme_over", {})

    def get_global_mouse_position(self):
        from . import singletons
        return singletons.get("Input")._mouse_pos

    def accept_event(self):
        vp = self.get_viewport()
        if vp is not None:
            vp.set_input_as_handled()

    def force_drag(self, data, preview):
        pass

    def warp_mouse(self, position):
        pass

    def is_layout_rtl(self):
        return False


register("Control", Control)


# ----------------------------------------------------------------------------------------------------------------
# Node3D
# ----------------------------------------------------------------------------------------------------------------
class Node3D(Node):
    _gd_native = "Node3D"

    def _gd_construct(self):
        Node._gd_construct(self)
        M = _m()
        d = self.__dict__
        d["_pos"] = M.Vector3()
        d["_euler"] = M.Vector3()
        d["_scale"] = M.Vector3(1.0, 1.0, 1.0)
        d["_basis"] = M.Basis()
        d["_bdirty"] = False       # basis must be rebuilt from euler/scale
        d["_edirty"] = False       # euler/scale must be derived from basis
        d["_gt"] = None            # cached global transform
        d["_top"] = False
        d["_vis"] = True
        d["_ro"] = 2               # EULER_ORDER_YXZ

    # ---- local state (lazy euler/scale/basis like Node3D)
    def _basis_(self):
        d = self.__dict__
        if d["_bdirty"]:
            M = _m()
            d["_basis"] = M.Basis.from_euler(d["_euler"], d["_ro"]) * M.Basis.from_scale(d["_scale"])
            d["_bdirty"] = False
        return d["_basis"]

    def _derive(self):
        d = self.__dict__
        if d["_edirty"]:
            b = d["_basis"]
            d["_scale"] = b.get_scale()
            d["_euler"] = b.orthonormalized().get_euler(d["_ro"]) if b.determinant() != 0 else d["_euler"]
            d["_edirty"] = False

    def _dirty_global(self):
        d = self.__dict__
        if d["_gt"] is None and d.get("_gt_dirty_children_done"):
            pass
        d["_gt"] = None
        for c in d["_children"]:
            if isinstance(c, Node3D) and c.__dict__["_gt"] is not None:
                c._dirty_global()

    def _p3(self):
        d = self.__dict__
        if d["_top"]:
            return None
        p = d["_parent"]
        return p if isinstance(p, Node3D) else None

    @property
    def position(self):
        return self.__dict__["_pos"]

    @position.setter
    def position(self, v):
        d = self.__dict__
        M = _m()
        if type(v) is not M.Vector3:
            raise GDError("Invalid assignment of property or key 'position' with value of type '%s' on a base object of type 'Node3D'." % _tn(v))
        d["_pos"] = v
        if d["_gt"] is not None or d["_children"]:
            self._dirty_global()

    @property
    def rotation(self):
        self._derive()
        return self.__dict__["_euler"]

    @rotation.setter
    def rotation(self, v):
        d = self.__dict__
        if type(v) is not _m().Vector3:
            raise GDError("Invalid assignment of property or key 'rotation' with value of type '%s' on a base object of type 'Node3D'." % _tn(v))
        self._derive()
        d["_euler"] = v
        d["_bdirty"] = True
        self._dirty_global()

    @property
    def rotation_degrees(self):
        r = self.rotation
        return _m().Vector3(math.degrees(r.x), math.degrees(r.y), math.degrees(r.z))

    @rotation_degrees.setter
    def rotation_degrees(self, v):
        self.rotation = _m().Vector3(math.radians(v.x), math.radians(v.y), math.radians(v.z))

    @property
    def scale(self):
        self._derive()
        return self.__dict__["_scale"]

    @scale.setter
    def scale(self, v):
        d = self.__dict__
        if type(v) is not _m().Vector3:
            raise GDError("Invalid assignment of property or key 'scale' with value of type '%s' on a base object of type 'Node3D'." % _tn(v))
        self._derive()
        d["_scale"] = v
        d["_bdirty"] = True
        self._dirty_global()

    @property
    def basis(self):
        return self._basis_()

    @basis.setter
    def basis(self, b):
        d = self.__dict__
        d["_basis"] = b
        d["_bdirty"] = False
        d["_edirty"] = True
        self._dirty_global()

    @property
    def quaternion(self):
        return self._basis_().get_rotation_quaternion()

    @quaternion.setter
    def quaternion(self, q):
        self._derive()
        M = _m()
        s = self.__dict__["_scale"]
        self.basis = M.Basis(q) * M.Basis.from_scale(s)

    @property
    def rotation_order(self):
        return self.__dict__["_ro"]

    @rotation_order.setter
    def rotation_order(self, o):
        self._derive()
        self.__dict__["_ro"] = int(o)
        self.__dict__["_bdirty"] = True

    @property
    def rotation_edit_mode(self):
        return self.__dict__.get("_rem", 0)

    @rotation_edit_mode.setter
    def rotation_edit_mode(self, v):
        self.__dict__["_rem"] = int(v)

    @property
    def transform(self):
        return _m().Transform3D(self._basis_(), self.__dict__["_pos"])

    @transform.setter
    def transform(self, t):
        d = self.__dict__
        d["_basis"] = t.basis
        d["_bdirty"] = False
        d["_edirty"] = True
        d["_pos"] = t.origin
        self._dirty_global()

    def get_position(self):
        return self.position

    def set_position(self, v):
        self.position = v

    def get_rotation(self):
        return self.rotation

    def set_rotation(self, v):
        self.rotation = v

    def get_rotation_degrees(self):
        return self.rotation_degrees

    def set_rotation_degrees(self, v):
        self.rotation_degrees = v

    def get_scale(self):
        return self.scale

    def set_scale(self, v):
        self.scale = v

    def get_basis(self):
        return self.basis

    def set_basis(self, b):
        self.basis = b

    def get_quaternion(self):
        return self.quaternion

    def set_quaternion(self, q):
        self.quaternion = q

    def get_transform(self):
        return self.transform

    def set_transform(self, t):
        self.transform = t

    def get_rotation_order(self):
        return self.rotation_order

    def set_rotation_order(self, o):
        self.rotation_order = o

    def get_rotation_edit_mode(self):
        return self.rotation_edit_mode

    def set_rotation_edit_mode(self, m):
        self.rotation_edit_mode = m

    # ---- global state
    def get_global_transform(self):
        d = self.__dict__
        g = d["_gt"]
        if g is None:
            p = self._p3()
            loc = _m().Transform3D(self._basis_(), d["_pos"])
            g = loc if p is None else p.get_global_transform() * loc
            d["_gt"] = g
        return g

    @property
    def global_transform(self):
        return self.get_global_transform()

    @global_transform.setter
    def global_transform(self, t):
        self.set_global_transform(t)

    def set_global_transform(self, t):
        p = self._p3()
        if p is not None:
            t = p.get_global_transform().affine_inverse() * t
        self.transform = t

    @property
    def global_position(self):
        return self.get_global_transform().origin

    @global_position.setter
    def global_position(self, v):
        self.set_global_position(v)

    def get_global_position(self):
        return self.get_global_transform().origin

    def set_global_position(self, v):
        if type(v) is not _m().Vector3:
            raise GDError("Invalid assignment of property or key 'global_position' with value of type '%s' on a base object of type 'Node3D'." % _tn(v))
        p = self._p3()
        if p is None:
            self.position = v
        else:
            self.position = p.get_global_transform().affine_inverse().xform(v)

    @property
    def global_basis(self):
        return self.get_global_transform().basis

    @global_basis.setter
    def global_basis(self, b):
        t = self.get_global_transform()
        self.set_global_transform(_m().Transform3D(b, t.origin))

    def get_global_basis(self):
        return self.global_basis

    def set_global_basis(self, b):
        self.global_basis = b

    @property
    def global_rotation(self):
        return self.get_global_transform().basis.get_euler(self.__dict__["_ro"])

    @global_rotation.setter
    def global_rotation(self, e):
        t = self.get_global_transform()
        M = _m()
        s = t.basis.get_scale()
        self.set_global_transform(M.Transform3D(M.Basis.from_euler(e, self.__dict__["_ro"]) * M.Basis.from_scale(s), t.origin))

    @property
    def global_rotation_degrees(self):
        r = self.global_rotation
        return _m().Vector3(math.degrees(r.x), math.degrees(r.y), math.degrees(r.z))

    @global_rotation_degrees.setter
    def global_rotation_degrees(self, v):
        self.global_rotation = _m().Vector3(math.radians(v.x), math.radians(v.y), math.radians(v.z))

    def get_global_rotation(self):
        return self.global_rotation

    def set_global_rotation(self, e):
        self.global_rotation = e

    def get_global_rotation_degrees(self):
        return self.global_rotation_degrees

    def set_global_rotation_degrees(self, v):
        self.global_rotation_degrees = v

    @property
    def top_level(self):
        return self.__dict__["_top"]

    @top_level.setter
    def top_level(self, v):
        self.set_as_top_level(v)

    def set_as_top_level(self, enable):
        d = self.__dict__
        enable = bool(enable)
        if d["_top"] == enable:
            return
        if d["_tree"] is not None or d["_parent"] is not None:
            g = self.get_global_transform()
            d["_top"] = enable
            d["_gt"] = None
            if enable:
                self.transform = g
            else:
                self.set_global_transform(g)
        else:
            d["_top"] = enable

    def is_set_as_top_level(self):
        return self.__dict__["_top"]

    def _gd_propagate_enter(self, tree):
        self.__dict__["_gt"] = None
        Node._gd_propagate_enter(self, tree)

    def add_child(self, node, force_readable_name=False, internal=0):
        Node.add_child(self, node, force_readable_name, internal)
        if isinstance(node, Node3D):
            node._dirty_global()

    def remove_child(self, node):
        Node.remove_child(self, node)
        if isinstance(node, Node3D):
            node._dirty_global()

    # ---- visibility
    @property
    def visible(self):
        return self.__dict__["_vis"]

    @visible.setter
    def visible(self, v):
        self.set_visible(v)

    def set_visible(self, v):
        d = self.__dict__
        v = bool(v)
        if d["_vis"] == v:
            return
        d["_vis"] = v
        self.visibility_changed.emit()

    def is_visible(self):
        return self.__dict__["_vis"]

    def is_visible_in_tree(self):
        n = self
        while n is not None:
            if isinstance(n, Node3D) and not n.__dict__["_vis"]:
                return False
            n = n.__dict__["_parent"]
        return self.__dict__["_tree"] is not None

    def show(self):
        self.set_visible(True)

    def hide(self):
        self.set_visible(False)

    # ---- methods
    def get_parent_node_3d(self):
        p = self.__dict__["_parent"]
        return p if isinstance(p, Node3D) else None

    def get_world_3d(self):
        vp = self.get_viewport()
        return vp.find_world_3d() if vp is not None else None

    def set_identity(self):
        self.transform = _m().Transform3D()

    def set_notify_transform(self, enable):
        pass

    def set_notify_local_transform(self, enable):
        pass

    def is_transform_notification_enabled(self):
        return False

    def force_update_transform(self):
        self.get_global_transform()

    def set_disable_scale(self, disable):
        pass

    def is_scale_disabled(self):
        return False

    def to_local(self, global_point):
        return self.get_global_transform().affine_inverse().xform(global_point)

    def to_global(self, local_point):
        return self.get_global_transform().xform(local_point)

    def rotate(self, axis, angle):
        self.basis = self._basis_().rotated(axis, float(angle))

    def global_rotate(self, axis, angle):
        t = self.get_global_transform()
        M = _m()
        self.set_global_transform(M.Transform3D(t.basis.rotated(axis, float(angle)), t.origin))

    def rotate_object_local(self, axis, angle):
        self.basis = self._basis_().rotated_local(axis, float(angle))

    def rotate_x(self, angle):
        self.rotate(_m().Vector3(1.0, 0.0, 0.0), angle)

    def rotate_y(self, angle):
        self.rotate(_m().Vector3(0.0, 1.0, 0.0), angle)

    def rotate_z(self, angle):
        self.rotate(_m().Vector3(0.0, 0.0, 1.0), angle)

    def translate(self, offset):
        self.position = self.transform.translated_local(offset).origin

    def translate_object_local(self, offset):
        self.position = self.transform.translated_local(offset).origin

    def global_translate(self, offset):
        self.global_position = self.global_position + offset

    def scale_object_local(self, scale):
        self.basis = self._basis_().scaled_local(scale)

    def orthonormalize(self):
        self.basis = self._basis_().orthonormalized()

    def orthonormalized(self):
        return self.transform.orthonormalized()

    def look_at(self, target, up=None, use_model_front=False):
        M = _m()
        if up is None:
            up = M.Vector3(0.0, 1.0, 0.0)
        origin = self.get_global_transform().origin
        self.look_at_from_position(origin, target, up, use_model_front)

    def look_at_from_position(self, position, target, up=None, use_model_front=False):
        M = _m()
        if up is None:
            up = M.Vector3(0.0, 1.0, 0.0)
        if position == target:
            raise GDError("Node origin and target are in the same position, look_at() failed.")
        if up.length_squared() == 0:
            raise GDError("The up vector can't be zero, look_at() failed.")
        v = target - position
        if v.normalized().cross(up).length_squared() == 0:
            raise GDError("Up vector and direction between node origin and target are aligned, look_at() failed.")
        cur = self.get_global_transform()
        t = M.Transform3D(M.Basis.looking_at(target - position, up, use_model_front), position)
        # keep the scale of the node
        s = cur.basis.get_scale()
        t = M.Transform3D(t.basis.scaled_local(s), position)
        self.set_global_transform(t)

    def get_relative_transform(self, parent):
        t = self.transform
        p = self.__dict__["_parent"]
        while p is not None and p is not parent and isinstance(p, Node3D):
            t = p.transform * t
            p = p.__dict__["_parent"]
        return t

    def get_visibility_parent(self):
        return None


def _tn(v):
    from . import core
    return core.type_name_of(v)


register("Node3D", Node3D)


# ----------------------------------------------------------------------------------------------------------------
# Camera3D
# ----------------------------------------------------------------------------------------------------------------
_N3 = cls("Node3D")


class Camera3D(_N3):
    _gd_native = "Camera3D"

    def _gd_construct(self):
        _N3._gd_construct(self)
        d = self.__dict__
        d["_cur"] = False
        d["_fov"] = 75.0
        d["_near"] = 0.05
        d["_far"] = 4000.0
        d["_ka"] = 1
        d["_proj"] = 0
        d["_osize"] = 1.0
        d["_hoff"] = 0.0
        d["_voff"] = 0.0

    def _vp(self):
        return self.get_viewport() if self.__dict__["_tree"] is not None else None

    def make_current(self):
        d = self.__dict__
        d["_cur"] = True
        vp = self._vp()
        if vp is not None:
            old = vp.__dict__["_camera3d"]
            if old is not None and old is not self:
                old.__dict__["_cur"] = False
            vp.__dict__["_camera3d"] = self

    def clear_current(self, enable_next=True):
        d = self.__dict__
        d["_cur"] = False
        vp = self._vp()
        if vp is not None and vp.__dict__["_camera3d"] is self:
            vp.__dict__["_camera3d"] = None

    def is_current(self):
        d = self.__dict__
        vp = self._vp()
        return d["_cur"] and (vp is None or vp.__dict__["_camera3d"] is self)

    @property
    def current(self):
        return self.__dict__["_cur"]

    @current.setter
    def current(self, v):
        if v:
            self.make_current()
        else:
            self.clear_current()

    def set_current(self, v):
        self.current = v

    def _gd_propagate_enter(self, tree):
        _N3._gd_propagate_enter(self, tree)
        d = self.__dict__
        vp = self._vp()
        if vp is not None and (d["_cur"] or vp.__dict__["_camera3d"] is None):
            old = vp.__dict__["_camera3d"]
            if old is not None and old is not self:
                old.__dict__["_cur"] = False
            d["_cur"] = True
            vp.__dict__["_camera3d"] = self

    def _gd_exit_tree(self):
        vp = self._vp()
        if vp is not None and vp.__dict__["_camera3d"] is self:
            vp.__dict__["_camera3d"] = None
        _N3._gd_exit_tree(self)

    @property
    def fov(self):
        return self.__dict__["_fov"]

    @fov.setter
    def fov(self, v):
        self.__dict__["_fov"] = float(v)

    def set_fov(self, v):
        self.fov = v

    def get_fov(self):
        return self.fov

    @property
    def near(self):
        return self.__dict__["_near"]

    @near.setter
    def near(self, v):
        self.__dict__["_near"] = float(v)

    @property
    def far(self):
        return self.__dict__["_far"]

    @far.setter
    def far(self, v):
        self.__dict__["_far"] = float(v)

    @property
    def keep_aspect(self):
        return self.__dict__["_ka"]

    @keep_aspect.setter
    def keep_aspect(self, v):
        self.__dict__["_ka"] = int(v)

    @property
    def projection(self):
        return self.__dict__["_proj"]

    @projection.setter
    def projection(self, v):
        self.__dict__["_proj"] = int(v)

    @property
    def size(self):
        return self.__dict__["_osize"]

    @size.setter
    def size(self, v):
        self.__dict__["_osize"] = float(v)

    def set_perspective(self, fov, z_near, z_far):
        d = self.__dict__
        d["_fov"], d["_near"], d["_far"], d["_proj"] = float(fov), float(z_near), float(z_far), 0

    def set_orthogonal(self, size, z_near, z_far):
        d = self.__dict__
        d["_osize"], d["_near"], d["_far"], d["_proj"] = float(size), float(z_near), float(z_far), 1

    def get_camera_transform(self):
        return self.get_global_transform()

    def _view(self):
        vp = self._vp()
        r = vp.get_visible_rect() if vp is not None else _m().Rect2(0.0, 0.0, 1920.0, 1080.0)
        return r.size

    def _tans(self):
        d = self.__dict__
        w, h = self._view().x, self._view().y
        aspect = w / h if h else 1.0
        if d["_ka"] == 1:     # keep height: fov is vertical
            ty = math.tan(math.radians(d["_fov"]) / 2)
            tx = ty * aspect
        else:                 # keep width: fov is horizontal
            tx = math.tan(math.radians(d["_fov"]) / 2)
            ty = tx / aspect
        return tx, ty

    def unproject_position(self, world_point):
        d = self.__dict__
        M = _m()
        local = self.get_global_transform().affine_inverse().xform(world_point)
        sz = self._view()
        if d["_proj"] == 0:
            tx, ty = self._tans()
            z = -local.z
            if z == 0:
                z = 1e-9
            nx = local.x / z / tx if tx else 0.0
            ny = local.y / z / ty if ty else 0.0
        else:
            s = d["_osize"]
            aspect = sz.x / sz.y if sz.y else 1.0
            ty = s / 2 if d["_ka"] == 1 else s / 2 / aspect
            tx = ty * aspect
            nx = local.x / tx
            ny = local.y / ty
        return M.Vector2((nx + 1) / 2 * sz.x, (1 - ny) / 2 * sz.y)

    def project_ray_normal(self, screen_point):
        M = _m()
        sz = self._view()
        nx = screen_point.x / sz.x * 2 - 1
        ny = 1 - screen_point.y / sz.y * 2
        tx, ty = self._tans()
        if self.__dict__["_proj"] == 0:
            v = M.Vector3(nx * tx, ny * ty, -1.0).normalized()
        else:
            v = M.Vector3(0.0, 0.0, -1.0)
        return self.get_global_transform().basis.xform(v).normalized()

    def project_local_ray_normal(self, screen_point):
        M = _m()
        sz = self._view()
        nx = screen_point.x / sz.x * 2 - 1
        ny = 1 - screen_point.y / sz.y * 2
        tx, ty = self._tans()
        return M.Vector3(nx * tx, ny * ty, -1.0).normalized()

    def project_ray_origin(self, screen_point):
        d = self.__dict__
        M = _m()
        if d["_proj"] == 0:
            return self.get_global_transform().origin
        sz = self._view()
        nx = screen_point.x / sz.x * 2 - 1
        ny = 1 - screen_point.y / sz.y * 2
        s = d["_osize"]
        aspect = sz.x / sz.y if sz.y else 1.0
        ty = s / 2 if d["_ka"] == 1 else s / 2 / aspect
        tx = ty * aspect
        return self.get_global_transform().xform(M.Vector3(nx * tx, ny * ty, -d["_near"]))

    def project_position(self, screen_point, z_depth):
        M = _m()
        sz = self._view()
        nx = screen_point.x / sz.x * 2 - 1
        ny = 1 - screen_point.y / sz.y * 2
        tx, ty = self._tans()
        local = M.Vector3(nx * tx * z_depth, ny * ty * z_depth, -z_depth)
        return self.get_global_transform().xform(local)

    def is_position_behind(self, world_point):
        local = self.get_global_transform().affine_inverse().xform(world_point)
        return local.z >= -self.__dict__["_near"]

    def is_position_in_frustum(self, world_point):
        d = self.__dict__
        local = self.get_global_transform().affine_inverse().xform(world_point)
        if local.z >= -d["_near"] or local.z <= -d["_far"]:
            return False
        tx, ty = self._tans()
        z = -local.z
        return abs(local.x) <= tx * z and abs(local.y) <= ty * z

    def get_camera_projection(self):
        M = _m()
        d = self.__dict__
        sz = self._view()
        aspect = sz.x / sz.y if sz.y else 1.0
        if d["_proj"] == 0:
            return M.Projection.create_perspective(d["_fov"], aspect, d["_near"], d["_far"], d["_ka"] == 0)
        return M.Projection.create_orthogonal(-d["_osize"] * aspect / 2, d["_osize"] * aspect / 2, -d["_osize"] / 2, d["_osize"] / 2, d["_near"], d["_far"])

    def get_frustum(self):
        from .containers import Array
        return Array()

    def get_camera_rid(self):
        return self.get_rid() if hasattr(self, "get_rid") else None

    def get_pyramid_shape_rid(self):
        return None


register("Camera3D", Camera3D)


# ----------------------------------------------------------------------------------------------------------------
# VisualInstance3D / GeometryInstance3D / MeshInstance3D
# ----------------------------------------------------------------------------------------------------------------
class VisualInstance3D(_N3):
    _gd_native = "VisualInstance3D"

    def _gd_construct(self):
        _N3._gd_construct(self)
        self.__dict__["_layers"] = 1

    @property
    def layers(self):
        return self.__dict__["_layers"]

    @layers.setter
    def layers(self, v):
        self.__dict__["_layers"] = int(v)

    def set_layer_mask_value(self, layer_number, value):
        if not 1 <= layer_number <= 20:
            raise GDError("Condition \"layer_number < 1\" is true." if layer_number < 1 else "Condition \"layer_number > 20\" is true.")
        d = self.__dict__
        if value:
            d["_layers"] |= 1 << (layer_number - 1)
        else:
            d["_layers"] &= ~(1 << (layer_number - 1))

    def get_layer_mask_value(self, layer_number):
        if not 1 <= layer_number <= 20:
            raise GDError("Condition \"layer_number < 1\" is true." if layer_number < 1 else "Condition \"layer_number > 20\" is true.")
        return bool(self.__dict__["_layers"] & (1 << (layer_number - 1)))

    def get_aabb(self):
        return _m().AABB()

    def get_base(self):
        return None

    def get_instance(self):
        return None


register("VisualInstance3D", VisualInstance3D)
_GI = VisualInstance3D


class GeometryInstance3D(_GI):
    _gd_native = "GeometryInstance3D"

    def set_instance_shader_parameter(self, name, value):
        self.__dict__.setdefault("_inst_params", {})[str(name)] = value

    def get_instance_shader_parameter(self, name):
        return self.__dict__.get("_inst_params", {}).get(str(name))

    def get_instance_shader_parameter_list(self):
        from .containers import Array
        return Array(self.__dict__.get("_inst_params", {}).keys())

    def get_active_material(self, surface):
        return None


register("GeometryInstance3D", GeometryInstance3D)


class MeshInstance3D(GeometryInstance3D):
    _gd_native = "MeshInstance3D"

    def _gd_construct(self):
        GeometryInstance3D._gd_construct(self)
        d = self.__dict__
        d["mesh"] = None
        d["_sov"] = {}

    def get_surface_override_material_count(self):
        m = self.__dict__.get("mesh")
        return m.get_surface_count() if m is not None and hasattr(m, "get_surface_count") else 0

    def get_surface_override_material(self, surface):
        n = self.get_surface_override_material_count()
        if surface < 0 or surface >= max(n, 0):
            raise GDError("Index p_surface = %d is out of bounds (get_surface_override_material_count() = %d)." % (surface, n))
        return self.__dict__["_sov"].get(surface)

    def set_surface_override_material(self, surface, material):
        n = self.get_surface_override_material_count()
        if surface < 0 or surface >= n:
            raise GDError("Index p_surface = %d is out of bounds (get_surface_override_material_count() = %d)." % (surface, n))
        self.__dict__["_sov"][surface] = material

    def get_active_material(self, surface):
        d = self.__dict__
        m = d["_sov"].get(surface)
        if m is not None:
            return m
        ov = d.get("material_override")
        if ov is not None:
            return ov
        mesh = d.get("mesh")
        if mesh is not None and hasattr(mesh, "surface_get_material"):
            try:
                return mesh.surface_get_material(surface)
            except GDError:
                return None
        return None

    def get_aabb(self):
        mesh = self.__dict__.get("mesh")
        return mesh.get_aabb() if mesh is not None and hasattr(mesh, "get_aabb") else _m().AABB()

    def create_trimesh_collision(self):
        pass

    def create_convex_collision(self, clean=True, simplify=False):
        pass

    def create_multiple_convex_collisions(self, settings=None):
        pass

    def create_debug_tangents(self):
        pass

    def find_blend_shape_by_name(self, name):
        return -1

    def get_blend_shape_value(self, idx):
        return 0.0

    def set_blend_shape_value(self, idx, v):
        pass

    def get_blend_shape_count(self):
        return 0

    def bake_mesh_from_current_blend_shape_mix(self, existing=None):
        return self.__dict__.get("mesh")

    def bake_mesh_from_current_skeleton_pose(self, existing=None):
        return self.__dict__.get("mesh")

    def get_skin_reference(self):
        return None


register("MeshInstance3D", MeshInstance3D)
