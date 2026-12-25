"""Hand-written engine classes: Node, SceneTree, SceneTreeTimer, Timer, Tween, Viewport, Window, CanvasLayer (scene tree core)."""
import math
from types import GeneratorType

from . import config
from . import obj as _obj
from .errors import GDError
from .obj import GDObject, RefCounted, Callable, Signal, pyname, start_coroutine, GDEnum
from . import engine as E
from .engine import cls, register, API

NOTIFICATION_ENTER_TREE = 10
NOTIFICATION_EXIT_TREE = 11
NOTIFICATION_READY = 13
NOTIFICATION_PAUSED = 14
NOTIFICATION_UNPAUSED = 15
NOTIFICATION_PHYSICS_PROCESS = 16
NOTIFICATION_PROCESS = 17
NOTIFICATION_PARENTED = 18
NOTIFICATION_UNPARENTED = 19
NOTIFICATION_CHILD_ORDER_CHANGED = 24
NOTIFICATION_POST_ENTER_TREE = 27

PROCESS_INHERIT, PROCESS_PAUSABLE, PROCESS_WHEN_PAUSED, PROCESS_ALWAYS, PROCESS_DISABLED = 0, 1, 2, 3, 4

_hrcr = [0]                 # counter for `@Class@N` names
_delete_queue = []

_BAD_NAME = str.maketrans("", "", '.:@/"%')


def _valid_name(n):
    return str(n).translate(_BAD_NAME)


def _vec2i(x, y):
    from .vec import Vector2i
    return Vector2i(x, y)


def _vec(name):
    from . import vec
    return getattr(vec, name)


# ----------------------------------------------------------------------------------------------------------------
# Node
# ----------------------------------------------------------------------------------------------------------------
_Object = cls("Object")


class Node(_Object):
    _gd_native = "Node"

    def _gd_construct(self):
        _Object._gd_construct(self)
        d = self.__dict__
        d["_parent"] = None
        d["_children"] = []
        d["_name"] = ""
        d["_tree"] = None
        d["_owner"] = None
        d["_groups"] = set()
        d["_ready_done"] = False
        d["_proc"] = False
        d["_phys"] = False
        d["_inp"] = False
        d["_uinp"] = False
        d["_pmode"] = 0
        d["_prio"] = 0
        d["_pprio"] = 0
        d["_unique"] = False
        d["_queued_free"] = False
        d["_uniq_names"] = None
        d["_ready_req"] = False

    # ---- identity
    @property
    def name(self):
        return _SN(self.__dict__["_name"])

    @name.setter
    def name(self, v):
        self.set_name(v)

    def get_name(self):
        return self.name

    def set_name(self, name):
        d = self.__dict__
        n = _valid_name(name)
        if n == "":
            n = ""
        p = d["_parent"]
        old = d["_name"]
        if p is None:
            d["_name"] = n
        else:
            d["_name"] = n
            p._validate_child_name(self, True)
        if old != d["_name"] and d["_tree"] is not None:
            self.renamed.emit()
            d["_tree"].node_renamed.emit(self)

    @property
    def owner(self):
        return self.__dict__["_owner"]

    @owner.setter
    def owner(self, v):
        self.set_owner(v)

    def get_owner(self):
        return self.__dict__["_owner"]

    def set_owner(self, owner):
        d = self.__dict__
        old = d["_owner"]
        if old is not None:
            u = old.__dict__.get("_uniq_names")
            if u:
                for k in [k for k, v in u.items() if v is self]:
                    del u[k]
        if owner is not None:
            if not (owner is self or owner.is_ancestor_of(self)):
                raise GDError("Invalid owner. Owner must be an ancestor in the tree.")
        d["_owner"] = owner
        if owner is not None and d["_unique"]:
            self._reg_unique()

    def _reg_unique(self):
        d = self.__dict__
        o = d["_owner"]
        if o is None:
            return
        u = o.__dict__.get("_uniq_names")
        if u is None:
            u = o.__dict__["_uniq_names"] = {}
        u[d["_name"]] = self

    @property
    def unique_name_in_owner(self):
        return self.__dict__["_unique"]

    @unique_name_in_owner.setter
    def unique_name_in_owner(self, v):
        self.set_unique_name_in_owner(v)

    def is_unique_name_in_owner(self):
        return self.__dict__["_unique"]

    def set_unique_name_in_owner(self, enable):
        d = self.__dict__
        d["_unique"] = bool(enable)
        if enable:
            self._reg_unique()
        else:
            o = d["_owner"]
            if o is not None:
                u = o.__dict__.get("_uniq_names")
                if u and u.get(d["_name"]) is self:
                    del u[d["_name"]]

    @property
    def process_mode(self):
        return self.__dict__["_pmode"]

    @process_mode.setter
    def process_mode(self, v):
        self.set_process_mode(v)

    def get_process_mode(self):
        return self.__dict__["_pmode"]

    def set_process_mode(self, mode):
        d = self.__dict__
        mode = int(mode)
        if mode < 0 or mode > 4:
            raise GDError("Invalid process mode %d." % mode)
        d["_pmode"] = mode
        if d["_tree"] is not None:
            d["_tree"]._proc_dirty = True

    @property
    def process_priority(self):
        return self.__dict__["_prio"]

    @process_priority.setter
    def process_priority(self, v):
        self.set_process_priority(v)

    def get_process_priority(self):
        return self.__dict__["_prio"]

    def set_process_priority(self, priority):
        d = self.__dict__
        d["_prio"] = int(priority)
        if d["_tree"] is not None:
            d["_tree"]._proc_dirty = True

    @property
    def process_physics_priority(self):
        return self.__dict__["_pprio"]

    @process_physics_priority.setter
    def process_physics_priority(self, v):
        self.set_physics_process_priority(v)

    def get_physics_process_priority(self):
        return self.__dict__["_pprio"]

    def set_physics_process_priority(self, priority):
        d = self.__dict__
        d["_pprio"] = int(priority)
        if d["_tree"] is not None:
            d["_tree"]._proc_dirty = True

    # ---- processing switches
    def set_process(self, enable):
        d = self.__dict__
        d["_proc"] = bool(enable)
        if d["_tree"] is not None:
            d["_tree"]._proc_dirty = True

    def is_processing(self):
        return self.__dict__["_proc"]

    def set_physics_process(self, enable):
        d = self.__dict__
        d["_phys"] = bool(enable)
        if d["_tree"] is not None:
            d["_tree"]._proc_dirty = True

    def is_physics_processing(self):
        return self.__dict__["_phys"]

    def set_process_input(self, enable):
        self.__dict__["_inp"] = bool(enable)

    def is_processing_input(self):
        return self.__dict__["_inp"]

    def set_process_unhandled_input(self, enable):
        self.__dict__["_uinp"] = bool(enable)

    def is_processing_unhandled_input(self):
        return self.__dict__["_uinp"]

    def set_process_shortcut_input(self, enable):
        pass

    def set_process_unhandled_key_input(self, enable):
        pass

    def set_process_internal(self, enable):
        pass

    def set_physics_process_internal(self, enable):
        pass

    def get_process_delta_time(self):
        t = self.__dict__["_tree"]
        return t._dt if t is not None else 0.0

    def get_physics_process_delta_time(self):
        t = self.__dict__["_tree"]
        return t._pdt if t is not None else 0.0

    def can_process(self):
        t = self.__dict__["_tree"]
        if t is None:
            return False
        return t._can_process(self)

    def _eff_pmode(self):
        n = self
        while n is not None:
            m = n.__dict__["_pmode"]
            if m != 0:
                return m
            n = n.__dict__["_parent"]
        return PROCESS_PAUSABLE

    # ---- tree
    def is_inside_tree(self):
        return self.__dict__["_tree"] is not None

    def get_tree(self):
        t = self.__dict__["_tree"]
        if t is None:
            raise GDError("Cannot get the SceneTree: the node '%s' is not inside the tree." % self.__dict__["_name"]) if config.strict else None
        return t

    def is_node_ready(self):
        return self.__dict__["_ready_done"]

    def request_ready(self):
        self.__dict__["_ready_done"] = False

    def get_parent(self):
        return self.__dict__["_parent"]

    def get_child_count(self, include_internal=False):
        return len(self.__dict__["_children"])

    def get_children(self, include_internal=False):
        from .containers import Array
        return Array(self.__dict__["_children"])

    def get_child(self, idx, include_internal=False):
        ch = self.__dict__["_children"]
        i = int(idx)
        if i < 0:
            i += len(ch)
        if i < 0 or i >= len(ch):
            raise GDError("Index p_index = %d is out of bounds (data.children.size() = %d)." % (idx, len(ch)))
        return ch[i]

    def get_index(self, include_internal=False):
        p = self.__dict__["_parent"]
        return p.__dict__["_children"].index(self) if p is not None else -1

    def is_ancestor_of(self, node):
        n = node.__dict__["_parent"] if node is not None else None
        while n is not None:
            if n is self:
                return True
            n = n.__dict__["_parent"]
        return False

    def is_greater_than(self, node):
        return _order_key(self) > _order_key(node)

    def _validate_child_name(self, child, readable):
        cd = child.__dict__
        name = cd["_name"]
        sibs = self.__dict__["_children"]
        taken = {c.__dict__["_name"] for c in sibs if c is not child}
        base = child._gd_native if name == "" else name
        if name == "":
            if readable:
                name = _unique_serialized(base, taken)
            else:
                _hrcr[0] += 1
                name = "@%s@%d" % (base, _hrcr[0] + 1)
        elif name in taken:
            if readable:
                name = _unique_serialized(name, taken)
            else:
                _hrcr[0] += 1
                name = "@%s@%d" % (name, _hrcr[0] + 1)
        cd["_name"] = name

    def add_child(self, node, force_readable_name=False, internal=0):
        if node is None:
            raise GDError("Cannot add a null child node.") if config.strict else None
        if getattr(node, "_freed", False):
            raise GDError("Attempted to add a previously freed node as a child.")
        if node is self:
            raise GDError("Can't add child '%s' to itself." % node.__dict__["_name"])
        nd = node.__dict__
        if nd["_parent"] is not None:
            raise GDError("Can't add child '%s' to '%s', already has a parent '%s'." % (
                nd["_name"], self.__dict__["_name"], nd["_parent"].__dict__["_name"]))
        if node.is_ancestor_of(self):
            raise GDError("Can't add child '%s' to '%s': it is an ancestor of it." % (nd["_name"], self.__dict__["_name"]))
        if self.__dict__.get("_blocked"):
            raise GDError("Parent node is busy setting up children, `add_child()` failed. Consider using `add_child.call_deferred(child)` instead.")
        self._validate_child_name(node, bool(force_readable_name))
        self.__dict__["_children"].append(node)
        nd["_parent"] = self
        node._gd_notify(NOTIFICATION_PARENTED)
        t = self.__dict__["_tree"]
        if t is not None:
            node._gd_set_tree(t)
        self._gd_notify(NOTIFICATION_CHILD_ORDER_CHANGED)
        self.child_order_changed.emit()

    def add_sibling(self, sibling, force_readable_name=False):
        p = self.__dict__["_parent"]
        if p is None:
            raise GDError("Parent is null.")
        p.add_child(sibling, force_readable_name)
        p.move_child(sibling, self.get_index() + 1)

    def remove_child(self, node):
        if node is None:
            raise GDError("Cannot remove a null child node.")
        nd = node.__dict__
        if nd["_parent"] is not self:
            raise GDError("Cannot remove child node '%s' as it is not a child of this node." % getattr(node, "_name", "?"))
        if self.__dict__.get("_blocked"):
            raise GDError("Parent node is busy adding/removing children, `remove_child()` can't be called at this time.")
        if nd["_tree"] is not None:
            node._gd_exit_tree()
        self.__dict__["_children"].remove(node)
        nd["_parent"] = None
        nd["_tree_prev"] = None
        node._gd_notify(NOTIFICATION_UNPARENTED)
        # drop owner links that point to a node outside the removed subtree (as Godot does for the removed branch)
        self._gd_notify(NOTIFICATION_CHILD_ORDER_CHANGED)
        self.child_order_changed.emit()

    def move_child(self, child_node, to_index):
        ch = self.__dict__["_children"]
        if child_node.__dict__["_parent"] is not self:
            raise GDError("Cannot move a child that is not a child of this node.")
        n = len(ch)
        i = int(to_index)
        if i < 0:
            i += n
        if i < 0 or i >= n:
            raise GDError("Index to_index = %d is out of bounds (data.children.size() = %d)." % (to_index, n))
        ch.remove(child_node)
        ch.insert(i, child_node)
        t = self.__dict__["_tree"]
        if t is not None:
            t._proc_dirty = True
        self._gd_notify(NOTIFICATION_CHILD_ORDER_CHANGED)
        self.child_order_changed.emit()

    def reparent(self, new_parent, keep_global_transform=True):
        p = self.__dict__["_parent"]
        if p is None:
            raise GDError("Node needs a parent to be reparented.")
        keep = None
        if keep_global_transform and hasattr(self, "get_global_transform") and hasattr(self, "set_global_transform"):
            try:
                keep = self.global_transform
            except Exception:
                keep = None
        p.remove_child(self)
        new_parent.add_child(self)
        if keep is not None:
            try:
                self.global_transform = keep
            except Exception:
                pass

    def replace_by(self, node, keep_groups=False):
        p = self.__dict__["_parent"]
        idx = self.get_index()
        p.remove_child(self)
        p.add_child(node)
        p.move_child(node, idx)

    # ---- enter / exit tree
    def _gd_set_tree(self, tree):
        d = self.__dict__
        d["_tree"] = tree
        self._gd_propagate_enter(tree)
        self._gd_propagate_ready()

    def _gd_propagate_enter(self, tree):
        d = self.__dict__
        d["_tree"] = tree
        d["_inside"] = True
        tree._proc_dirty = True
        for g in d["_groups"]:
            tree._group_add(g, self)
        f = getattr(type(self), "_process", None)
        if f is not None:
            d["_proc"] = True
        f = getattr(type(self), "_physics_process", None)
        if f is not None:
            d["_phys"] = True
        if getattr(type(self), "_input", None) is not None:
            d["_inp"] = True
        if getattr(type(self), "_unhandled_input", None) is not None:
            d["_uinp"] = True
        d["_blocked"] = d.get("_blocked", 0)
        self._gd_call_virtual("_enter_tree")
        self._gd_notify(NOTIFICATION_ENTER_TREE, virtuals=False)
        self.tree_entered.emit()
        p = d["_parent"]
        if p is not None:
            p.child_entered_tree.emit(self)
        tree.node_added.emit(self)
        for c in list(d["_children"]):
            if c.__dict__["_tree"] is not tree:
                c._gd_propagate_enter(tree)

    def _gd_propagate_ready(self):
        d = self.__dict__
        for c in list(d["_children"]):
            if c.__dict__["_tree"] is d["_tree"] and not c.__dict__["_ready_done"]:
                c._gd_propagate_ready()
        self._gd_notify(NOTIFICATION_POST_ENTER_TREE)
        if not d["_ready_done"]:
            d["_ready_done"] = True
            on = getattr(self, "_gd_onready", None)
            if on is not None:
                r = on()
                if type(r) is GeneratorType:
                    start_coroutine(r)
            self._gd_call_virtual("_ready")
            self._gd_notify(NOTIFICATION_READY, virtuals=False)
            self.ready.emit()

    def _gd_exit_tree(self):
        d = self.__dict__
        tree = d["_tree"]
        for c in reversed(list(d["_children"])):
            if c.__dict__["_tree"] is not None:
                c._gd_exit_tree()
        self.tree_exiting.emit()
        self._gd_call_virtual("_exit_tree")
        self._gd_notify(NOTIFICATION_EXIT_TREE, virtuals=False)
        for g in d["_groups"]:
            tree._group_remove(g, self)
        tree.node_removed.emit(self)
        d["_tree"] = None
        d["_inside"] = False
        tree._proc_dirty = True
        self.tree_exited.emit()

    def _gd_call_virtual(self, name, *args):
        f = getattr(type(self), name, None)
        if f is not None:
            r = f(self, *args)
            if type(r) is GeneratorType:
                start_coroutine(r)
            return r
        return None

    def _gd_notify(self, what, virtuals=True):
        f = getattr(type(self), "_notification", None)
        if f is not None:
            r = f(self, what)
            if type(r) is GeneratorType:
                start_coroutine(r)

    def notification(self, what, reversed=False):
        self._gd_notify(what)

    def propagate_notification(self, what):
        self._gd_notify(what)
        for c in list(self.__dict__["_children"]):
            c.propagate_notification(what)

    def propagate_call(self, method, args=(), parent_first=False):
        def run(n):
            f = getattr(n, pyname(method), None)
            if f is not None and callable(f):
                f(*list(args))
        if parent_first:
            run(self)
        for c in list(self.__dict__["_children"]):
            c.propagate_call(method, args, parent_first)
        if not parent_first:
            run(self)

    # ---- freeing
    def queue_free(self):
        d = self.__dict__
        if d["_queued_free"]:
            return
        d["_queued_free"] = True
        _delete_queue.append(self)

    def is_queued_for_deletion(self):
        return self.__dict__.get("_queued_free", False)

    def cancel_free(self):
        self.__dict__["_queued_free"] = False

    def _gd_on_free(self):
        d = self.__dict__
        p = d["_parent"]
        if d["_tree"] is not None and p is None:
            self._gd_exit_tree()
        if p is not None:
            if p.__dict__.get("_blocked"):
                pass
            p.remove_child(self)
        for c in list(d["_children"]):
            if not getattr(c, "_freed", False):
                c._gd_on_free_from_parent()
                _obj._mark_freed(c)
        d["_children"] = []

    def _gd_on_free_from_parent(self):
        d = self.__dict__
        if d["_tree"] is not None:
            self._gd_exit_tree()
        d["_parent"] = None
        for c in list(d["_children"]):
            if not getattr(c, "_freed", False):
                c._gd_on_free_from_parent()
                _obj._mark_freed(c)
        d["_children"] = []

    # ---- paths
    def get_path(self):
        d = self.__dict__
        if d["_tree"] is None:
            raise GDError("Cannot get path of node as it is not in a scene tree.")
        parts = []
        n = self
        while n is not None:
            parts.append(n.__dict__["_name"])
            n = n.__dict__["_parent"]
        return _NP("/" + "/".join(reversed(parts)))

    def get_path_to(self, node, use_unique_path=False):
        if node is self:
            return _NP(".")
        a = _chain(self)
        b = _chain(node)
        if a[0] is not b[0]:
            raise GDError("Nodes are not in the same tree.")
        i = 0
        while i < len(a) and i < len(b) and a[i] is b[i]:
            i += 1
        ups = [".."] * (len(a) - i)
        downs = [n.__dict__["_name"] for n in b[i:]]
        return _NP("/".join(ups + downs))

    def get_node_or_null(self, path):
        p = str(path)
        if p == "":
            return None
        d = self.__dict__
        cur = self
        parts = p.split("/")
        i = 0
        if p[0] == "/":
            t = d["_tree"]
            if t is None:
                return None
            parts = parts[1:]
            if not parts:
                return None
            root = t.root
            if parts[0] != root.__dict__["_name"]:
                return None
            cur = root
            parts = parts[1:]
        for part in parts:
            if part == "" or part == ".":
                continue
            if part == "..":
                cur = cur.__dict__["_parent"]
                if cur is None:
                    return None
                continue
            if part[0] == "%":
                cur = cur._find_unique(part[1:])
                if cur is None:
                    return None
                continue
            nxt = None
            for c in cur.__dict__["_children"]:
                if c.__dict__["_name"] == part:
                    nxt = c
                    break
            if nxt is None:
                return None
            cur = nxt
        return cur

    def _find_unique(self, name):
        d = self.__dict__
        owner = d["_owner"] if d["_owner"] is not None else self
        u = owner.__dict__.get("_uniq_names")
        if u:
            n = u.get(name)
            if n is not None and not getattr(n, "_freed", False):
                return n
        return None

    def get_node(self, path):
        n = self.get_node_or_null(path)
        if n is None:
            where = self.get_path() if self.__dict__["_tree"] is not None else self.__dict__["_name"]
            raise GDError('Node not found: "%s" (relative to "%s").' % (path, where))
        return n

    def has_node(self, path):
        return self.get_node_or_null(path) is not None

    def get_node_and_resource(self, path):
        from .containers import Array
        return Array([self.get_node_or_null(str(path).split(":")[0]), None, _NP("")])

    def find_child(self, pattern, recursive=True, owned=True):
        import fnmatch
        for c in self.__dict__["_children"]:
            if fnmatch.fnmatchcase(c.__dict__["_name"], str(pattern)) and (not owned or c.__dict__["_owner"] is not None):
                return c
            if recursive:
                r = c.find_child(pattern, True, owned)
                if r is not None:
                    return r
        return None

    def find_children(self, pattern, type="", recursive=True, owned=True):
        import fnmatch
        from .containers import Array
        out = Array()

        def rec(n):
            for c in n.__dict__["_children"]:
                if (fnmatch.fnmatchcase(c.__dict__["_name"], str(pattern)) and (not type or c.is_class(str(type)))
                        and (not owned or c.__dict__["_owner"] is not None)):
                    out.append(c)
                if recursive:
                    rec(c)
        rec(self)
        return out

    def find_parent(self, pattern):
        import fnmatch
        n = self.__dict__["_parent"]
        while n is not None:
            if fnmatch.fnmatchcase(n.__dict__["_name"], str(pattern)):
                return n
            n = n.__dict__["_parent"]
        return None

    # ---- groups
    def add_to_group(self, group, persistent=False):
        g = str(group)
        d = self.__dict__
        if g in d["_groups"]:
            return
        d["_groups"].add(g)
        if d["_tree"] is not None:
            d["_tree"]._group_add(g, self)

    def remove_from_group(self, group):
        g = str(group)
        d = self.__dict__
        if g not in d["_groups"]:
            return
        d["_groups"].discard(g)
        if d["_tree"] is not None:
            d["_tree"]._group_remove(g, self)

    def is_in_group(self, group):
        return str(group) in self.__dict__["_groups"]

    def get_groups(self):
        from .containers import Array
        return Array(sorted(self.__dict__["_groups"]))

    # ---- misc node API
    def get_viewport(self):
        n = self
        while n is not None:
            if isinstance(n, cls("Viewport")):
                return n
            n = n.__dict__["_parent"]
        t = self.__dict__["_tree"]
        return t.root if t is not None else None

    def get_window(self):
        n = self
        W = cls("Window")
        while n is not None:
            if isinstance(n, W):
                return n
            n = n.__dict__["_parent"]
        t = self.__dict__["_tree"]
        return t.root if t is not None else None

    def create_tween(self):
        t = self.__dict__["_tree"]
        if t is None:
            raise GDError("Can't create a Tween when the node is not in the tree.") if config.strict else None
        tw = t.create_tween()
        tw._bind(self)
        return tw

    def print_tree(self):
        print(self.get_tree_string())

    def print_tree_pretty(self):
        print(self.get_tree_string_pretty())

    def get_tree_string(self):
        out = []

        def rec(n, prefix):
            out.append(prefix + (str(n.get_path_to(self)) if n is not self else "."))
            for c in n.__dict__["_children"]:
                rec(c, prefix)
        rec(self, "")
        return "\n".join(out) + "\n"

    def get_tree_string_pretty(self):
        out = []

        def rec(n, prefix, last):
            out.append(prefix + ("┖╴" if last else "┠╴") + n.__dict__["_name"] if prefix is not None else n.__dict__["_name"])
            ch = n.__dict__["_children"]
            for i, c in enumerate(ch):
                rec(c, (prefix or "") + ("   " if last else "┃  "), i == len(ch) - 1)
        out.append(self.__dict__["_name"])
        ch = self.__dict__["_children"]
        for i, c in enumerate(ch):
            rec(c, "", i == len(ch) - 1)
        return "\n".join(out) + "\n"

    def duplicate(self, flags=15):
        new = type(self)()
        nd = new.__dict__
        sd = self.__dict__
        nd["_name"] = sd["_name"]
        for k, v in sd.items():
            if k[0] != "_" and not isinstance(v, Signal):
                try:
                    nd[k] = _dup_value(v)
                except Exception:
                    pass
        for c in sd["_children"]:
            nc = c.duplicate(flags)
            new.add_child(nc)
        for g in sd["_groups"]:
            nd["_groups"].add(g)
        return new

    def set_multiplayer_authority(self, id, recursive=True):
        pass

    def is_multiplayer_authority(self):
        return True

    def rpc(self, method, *args):
        raise GDError("rpc() is not supported by gdsim.")

    def to_string(self):
        return "%s:<%s#%d>" % (self.__dict__["_name"], type(self)._gd_native, self.__dict__["_gd_id"])

    def __repr__(self):
        return "<%s %s>" % (type(self).__name__, self.__dict__.get("_name"))


def _dup_value(v):
    from .containers import Array, Dictionary
    if isinstance(v, (Array, Dictionary)):
        return v.duplicate(False)
    return v


def _SN(s):
    from .string import StringName
    return StringName(s)


def _NP(s):
    from .string import NodePath
    return NodePath(s)


def _unique_serialized(base, taken):
    name = base
    if name not in taken:
        return name
    # strip trailing digits, then append the lowest free number >= 2
    b = base.rstrip("0123456789")
    n = 2
    while True:
        cand = "%s%d" % (b, n)
        if cand not in taken:
            return cand
        n += 1


def _chain(n):
    out = []
    while n is not None:
        out.append(n)
        n = n.__dict__["_parent"]
    out.reverse()
    return out


def _order_key(n):
    key = []
    while n is not None:
        p = n.__dict__["_parent"]
        key.append(p.__dict__["_children"].index(n) if p is not None else 0)
        n = p
    key.reverse()
    return key


register("Node", Node)


# ----------------------------------------------------------------------------------------------------------------
# SceneTreeTimer, Timer
# ----------------------------------------------------------------------------------------------------------------
_RefCounted = cls("RefCounted")


class SceneTreeTimer(_RefCounted):
    _gd_native = "SceneTreeTimer"

    def _gd_construct(self):
        _RefCounted._gd_construct(self)
        d = self.__dict__
        d["_left"] = 0.0
        d["_always"] = True
        d["_phys"] = False
        d["_ignore_ts"] = False

    @property
    def time_left(self):
        return self.__dict__["_left"]

    @time_left.setter
    def time_left(self, v):
        self.__dict__["_left"] = float(v)

    def set_time_left(self, t):
        self.__dict__["_left"] = float(t)

    def get_time_left(self):
        return self.__dict__["_left"]


register("SceneTreeTimer", SceneTreeTimer)


class Timer(Node):
    _gd_native = "Timer"

    def _gd_construct(self):
        Node._gd_construct(self)
        d = self.__dict__
        d["_running"] = False
        d["_left"] = 0.0
        d["_wait"] = 1.0
        d["_one_shot"] = False
        d["_autostart"] = False
        d["_paused"] = False
        d["_pcb"] = 1

    @property
    def wait_time(self):
        return self.__dict__["_wait"]

    @wait_time.setter
    def wait_time(self, v):
        self.set_wait_time(v)

    def set_wait_time(self, t):
        t = float(t)
        if t <= 0:
            raise GDError("Time should be greater than zero.")
        self.__dict__["_wait"] = t

    def get_wait_time(self):
        return self.__dict__["_wait"]

    @property
    def one_shot(self):
        return self.__dict__["_one_shot"]

    @one_shot.setter
    def one_shot(self, v):
        self.__dict__["_one_shot"] = bool(v)

    def set_one_shot(self, v):
        self.__dict__["_one_shot"] = bool(v)

    def is_one_shot(self):
        return self.__dict__["_one_shot"]

    @property
    def autostart(self):
        return self.__dict__["_autostart"]

    @autostart.setter
    def autostart(self, v):
        self.__dict__["_autostart"] = bool(v)

    def set_autostart(self, v):
        self.__dict__["_autostart"] = bool(v)

    def has_autostart(self):
        return self.__dict__["_autostart"]

    @property
    def paused(self):
        return self.__dict__["_paused"]

    @paused.setter
    def paused(self, v):
        self.__dict__["_paused"] = bool(v)

    def set_paused(self, v):
        self.__dict__["_paused"] = bool(v)

    def is_paused(self):
        return self.__dict__["_paused"]

    @property
    def process_callback(self):
        return self.__dict__["_pcb"]

    @process_callback.setter
    def process_callback(self, v):
        self.__dict__["_pcb"] = int(v)

    def set_timer_process_callback(self, v):
        self.__dict__["_pcb"] = int(v)

    def get_timer_process_callback(self):
        return self.__dict__["_pcb"]

    @property
    def time_left(self):
        return self.__dict__["_left"] if self.__dict__["_running"] else 0.0

    def get_time_left(self):
        return self.time_left

    def is_stopped(self):
        return not self.__dict__["_running"]

    def start(self, time_sec=-1.0):
        d = self.__dict__
        if d["_tree"] is None:
            raise GDError("Timer was not added to the SceneTree. Either add it or set autostart to true.") if config.strict else None
        if time_sec > 0:
            d["_wait"] = float(time_sec)
        d["_left"] = d["_wait"]
        d["_running"] = True
        d["_tree"]._timers_nodes.add(self)

    def stop(self):
        d = self.__dict__
        d["_running"] = False
        d["_left"] = 0.0
        if d["_tree"] is not None:
            d["_tree"]._timers_nodes.discard(self)

    def _gd_ready_hook(self):
        if self.__dict__["_autostart"]:
            self.start()

    def _gd_propagate_ready(self):
        Node._gd_propagate_ready(self)
        if self.__dict__["_autostart"] and not self.__dict__["_running"]:
            self.start()

    def _gd_exit_tree(self):
        t = self.__dict__["_tree"]
        Node._gd_exit_tree(self)
        if t is not None:
            t._timers_nodes.discard(self)

    def _gd_tick(self, dt):
        d = self.__dict__
        if not d["_running"] or d["_paused"]:
            return
        d["_left"] -= dt
        n = 0
        while d["_running"] and d["_left"] <= 0 and n < 1000:
            n += 1
            if d["_one_shot"]:
                d["_running"] = False
                d["_left"] = 0.0
                if d["_tree"] is not None:
                    d["_tree"]._timers_nodes.discard(self)
                self.timeout.emit()
                break
            d["_left"] += d["_wait"]
            self.timeout.emit()


register("Timer", Timer)


# ----------------------------------------------------------------------------------------------------------------
# Viewport / Window / CanvasLayer
# ----------------------------------------------------------------------------------------------------------------
class Viewport(Node):
    _gd_native = "Viewport"

    def _gd_construct(self):
        Node._gd_construct(self)
        d = self.__dict__
        d["_handled"] = False
        d["_camera3d"] = None
        d["_camera2d"] = None
        d["_vsize"] = None

    def _size(self):
        v = self.__dict__.get("_vsize")
        if v is None:
            from . import singletons
            v = singletons.window_size()
        return v

    def get_visible_rect(self):
        s = self._size()
        return _vec("Rect2")(0.0, 0.0, float(s.x), float(s.y))

    def get_camera_3d(self):
        c = self.__dict__["_camera3d"]
        if c is not None and getattr(c, "_freed", False):
            self.__dict__["_camera3d"] = None
            return None
        return c

    def get_camera_2d(self):
        return self.__dict__["_camera2d"]

    def set_input_as_handled(self):
        self.__dict__["_handled"] = True

    def is_input_handled(self):
        return self.__dict__["_handled"]

    def get_mouse_position(self):
        from . import singletons
        return singletons.get("Input")._mouse_pos

    def warp_mouse(self, position):
        from . import singletons
        singletons.get("Input")._mouse_pos = position

    def get_final_transform(self):
        from .xform import Transform2D
        return Transform2D()

    def get_screen_transform(self):
        return self.get_final_transform()

    def gui_get_focus_owner(self):
        return None

    def gui_release_focus(self):
        pass

    def get_texture(self):
        return None

    def get_window_id(self):
        return 0

    def find_world_3d(self):
        return None

    def get_stretch_transform(self):
        return self.get_final_transform()


register("Viewport", Viewport)


class SubViewport(Viewport):
    _gd_native = "SubViewport"

    @property
    def size(self):
        return self.__dict__.get("_vsize") or _vec("Vector2i")(512, 512)

    @size.setter
    def size(self, v):
        self.__dict__["_vsize"] = v
        self.size_changed.emit()

    def get_size(self):
        return self.size

    def set_size(self, v):
        self.size = v


register("SubViewport", SubViewport)


class Window(Viewport):
    _gd_native = "Window"

    @property
    def size(self):
        return self._size()

    @size.setter
    def size(self, v):
        self.__dict__["_vsize"] = v
        self.size_changed.emit()

    def get_size(self):
        return self.size

    def set_size(self, v):
        self.size = v

    def get_visible_rect(self):
        return Viewport.get_visible_rect(self)

    def get_contents_minimum_size(self):
        return _vec("Vector2i")(0, 0)

    def grab_focus(self):
        pass

    def has_focus(self):
        return True


register("Window", Window)


class CanvasLayer(Node):
    _gd_native = "CanvasLayer"


register("CanvasLayer", CanvasLayer)


# ----------------------------------------------------------------------------------------------------------------
# Tween
# ----------------------------------------------------------------------------------------------------------------
def _ease_in(trans, t):
    if trans == 0:
        return t
    if trans == 1:
        return 1 - math.cos(t * math.pi / 2)
    if trans == 2:
        return t ** 5
    if trans == 3:
        return t ** 4
    if trans == 4:
        return t * t
    if trans == 5:
        return 0.0 if t == 0 else 2 ** (10 * (t - 1))
    if trans == 6:
        if t == 0 or t == 1:
            return t
        p = 0.3
        s = p / 4
        t -= 1
        return -(2 ** (10 * t)) * math.sin((t - s) * (2 * math.pi) / p)
    if trans == 7:
        return t ** 3
    if trans == 8:
        return 1 - math.sqrt(max(0.0, 1 - t * t))
    if trans == 9:
        return 1 - _bounce_out(1 - t)
    if trans == 10:
        s = 1.70158
        return t * t * ((s + 1) * t - s)
    if trans == 11:
        return _spring_in(t)
    return t


def _bounce_out(t):
    if t < 1 / 2.75:
        return 7.5625 * t * t
    if t < 2 / 2.75:
        t -= 1.5 / 2.75
        return 7.5625 * t * t + 0.75
    if t < 2.5 / 2.75:
        t -= 2.25 / 2.75
        return 7.5625 * t * t + 0.9375
    t -= 2.625 / 2.75
    return 7.5625 * t * t + 0.984375


def _spring_out(t):
    s = 1 - t
    b = (math.sin(t * math.pi * (0.2 + 2.5 * t ** 3)) * s ** 2.2 + t) * (1 + (1.2 * s))
    return b


def _spring_in(t):
    return 1 - _spring_out(1 - t)


def _ease(trans, ease, t):
    if t <= 0:
        return 0.0
    if t >= 1:
        return 1.0
    if trans == 0:
        return t
    if ease == 0:
        return _ease_in(trans, t)
    if ease == 1:
        return 1 - _ease_in(trans, 1 - t)
    if ease == 2:
        if t < 0.5:
            return _ease_in(trans, t * 2) / 2
        return 1 - _ease_in(trans, (1 - t) * 2) / 2
    # out-in
    if t < 0.5:
        return (1 - _ease_in(trans, 1 - t * 2)) / 2
    return _ease_in(trans, t * 2 - 1) / 2 + 0.5


def _interp(a, b, t):
    if type(a) is int and type(b) is int:
        return int(a + (b - a) * t)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return a + (b - a) * t
    if hasattr(a, "lerp") and type(a) is type(b):
        try:
            return a.lerp(b, t)
        except Exception:
            pass
    if hasattr(a, "slerp") and type(a) is type(b):
        return a.slerp(b, t)
    return b if t >= 1 else a


class Tweener(RefCounted):
    _gd_native = "Tweener"
    _gd_signals = {"finished": 0}


_Tweener = register("Tweener", Tweener)


class _TweenerBase(_Tweener):
    def _gd_construct(self):
        _Tweener._gd_construct(self)
        d = self.__dict__
        d["_delay"] = 0.0
        d["_trans"] = None
        d["_ease"] = None
        d["_tween"] = None
        d["_t"] = 0.0
        d["_started"] = False
        d["_done"] = False

    def set_delay(self, delay):
        self.__dict__["_delay"] = float(delay)
        return self

    def set_trans(self, trans):
        self.__dict__["_trans"] = int(trans)
        return self

    def set_ease(self, ease):
        self.__dict__["_ease"] = int(ease)
        return self

    def _dur(self):
        return 0.0

    def _total(self):
        return self.__dict__["_delay"] + self._dur()

    def _begin(self):
        pass

    def _apply(self, t):
        pass

    def _step(self, dt):
        """Advance by dt; returns leftover time (>= 0) once finished, or None if still running."""
        d = self.__dict__
        if d["_done"]:
            return dt
        if not d["_started"]:
            d["_started"] = True
            self._begin()
        d["_t"] += dt
        total = self._total()
        if d["_t"] >= total:
            leftover = d["_t"] - total
            self._apply(1.0)
            d["_done"] = True
            self.finished.emit()
            return leftover
        el = d["_t"] - d["_delay"]
        if el > 0:
            self._apply(el / self._dur())
        return None

    def _reset(self):
        d = self.__dict__
        d["_t"] = 0.0
        d["_started"] = False
        d["_done"] = False


class PropertyTweener(_TweenerBase):
    _gd_native = "PropertyTweener"

    def _gd_construct(self):
        _TweenerBase._gd_construct(self)
        d = self.__dict__
        d["_obj"] = None
        d["_path"] = ""
        d["_final"] = None
        d["_dur_"] = 0.0
        d["_from"] = None
        d["_has_from"] = False
        d["_from_cur"] = False
        d["_rel"] = False
        d["_init"] = None

    def _dur(self):
        return self.__dict__["_dur_"]

    def from_(self, value):
        d = self.__dict__
        d["_from"] = value
        d["_has_from"] = True
        return self

    def from_current(self):
        self.__dict__["_from_cur"] = True
        return self

    def as_relative(self):
        self.__dict__["_rel"] = True
        return self

    def set_custom_interpolator(self, interpolator_method):
        return self

    def _begin(self):
        d = self.__dict__
        o = d["_obj"]
        if getattr(o, "_freed", False):
            return
        cur = o.get_indexed(d["_path"])
        d["_init"] = d["_from"] if d["_has_from"] else cur
        if d["_rel"]:
            d["_final_eff"] = _add(d["_init"], d["_final"])
        else:
            d["_final_eff"] = d["_final"]

    def _apply(self, t):
        d = self.__dict__
        o = d["_obj"]
        if getattr(o, "_freed", False):
            return
        tw = d["_tween"]
        trans = d["_trans"] if d["_trans"] is not None else tw._trans
        ease = d["_ease"] if d["_ease"] is not None else tw._ease
        k = _ease(trans, ease, t) if t < 1 else 1.0
        o.set_indexed(d["_path"], _interp(d["_init"], d["_final_eff"], k))


def _add(a, b):
    return a + b


setattr(PropertyTweener, "from", PropertyTweener.from_)
register("PropertyTweener", PropertyTweener)


class IntervalTweener(_TweenerBase):
    _gd_native = "IntervalTweener"

    def _gd_construct(self):
        _TweenerBase._gd_construct(self)
        self.__dict__["_dur_"] = 0.0

    def _dur(self):
        return self.__dict__["_dur_"]


register("IntervalTweener", IntervalTweener)


class CallbackTweener(_TweenerBase):
    _gd_native = "CallbackTweener"

    def _gd_construct(self):
        _TweenerBase._gd_construct(self)
        self.__dict__["_cb"] = None

    def _apply(self, t):
        d = self.__dict__
        if t >= 1.0:
            cb = d["_cb"]
            if cb is not None:
                cb.call()


register("CallbackTweener", CallbackTweener)


class MethodTweener(_TweenerBase):
    _gd_native = "MethodTweener"

    def _gd_construct(self):
        _TweenerBase._gd_construct(self)
        d = self.__dict__
        d["_cb"] = None
        d["_from"] = None
        d["_to"] = None
        d["_dur_"] = 0.0

    def _dur(self):
        return self.__dict__["_dur_"]

    def _apply(self, t):
        d = self.__dict__
        tw = d["_tween"]
        trans = d["_trans"] if d["_trans"] is not None else tw._trans
        ease = d["_ease"] if d["_ease"] is not None else tw._ease
        k = _ease(trans, ease, t) if t < 1 else 1.0
        d["_cb"].call(_interp(d["_from"], d["_to"], k))


register("MethodTweener", MethodTweener)


class Tween(RefCounted):
    _gd_native = "Tween"
    _gd_signals = {"finished": 0, "loop_finished": 1, "step_finished": 1}

    def _gd_construct(self):
        RefCounted._gd_construct(self)
        d = self.__dict__
        d["_steps"] = []
        d["_cur"] = 0
        d["_parallel_all"] = False
        d["_parallel_next"] = False
        d["_trans"] = 0
        d["_ease"] = 2
        d["_loops"] = 1
        d["_loop"] = 0
        d["_speed"] = 1.0
        d["_running"] = True
        d["_valid"] = True
        d["_started"] = False
        d["_finished"] = False
        d["_bound"] = None
        d["_pmode"] = 1          # idle
        d["_pause"] = 0
        d["_ignore_ts"] = False
        d["_elapsed"] = 0.0
        d["_tree"] = None

    def _bind(self, node):
        self.__dict__["_bound"] = node

    @property
    def _trans(self):
        return self.__dict__["_trans"]

    @property
    def _ease(self):
        return self.__dict__["_ease"]

    def bind_node(self, node):
        self._bind(node)
        return self

    def _add(self, tw):
        d = self.__dict__
        if not d["_valid"]:
            raise GDError("Tween invalid. Either finished or created outside scene tree.")
        tw.__dict__["_tween"] = self
        if d["_steps"] and (d["_parallel_next"] or d["_parallel_all"]):
            d["_steps"][-1].append(tw)
        else:
            d["_steps"].append([tw])
        d["_parallel_next"] = False
        return tw

    def tween_property(self, object, property, final_val, duration):
        if object is None or getattr(object, "_freed", False):
            raise GDError("Tween.tween_property: the target object is null or freed.")
        t = PropertyTweener()
        d = t.__dict__
        d["_obj"] = object
        d["_path"] = str(property)
        d["_final"] = final_val
        d["_dur_"] = float(duration)
        if duration < 0:
            raise GDError("Duration cannot be negative.")
        return self._add(t)

    def tween_interval(self, time):
        t = IntervalTweener()
        t.__dict__["_dur_"] = float(time)
        return self._add(t)

    def tween_callback(self, callback):
        t = CallbackTweener()
        t.__dict__["_cb"] = callback
        return self._add(t)

    def tween_method(self, method, from_, to, duration):
        t = MethodTweener()
        d = t.__dict__
        d["_cb"] = method
        d["_from"] = from_
        d["_to"] = to
        d["_dur_"] = float(duration)
        return self._add(t)

    def tween_subtween(self, subtween):
        raise GDError("tween_subtween() is not supported by gdsim.")

    def set_parallel(self, parallel=True):
        self.__dict__["_parallel_all"] = bool(parallel)
        return self

    def parallel(self):
        self.__dict__["_parallel_next"] = True
        return self

    def chain(self):
        self.__dict__["_parallel_next"] = False
        return self

    def set_trans(self, trans):
        self.__dict__["_trans"] = int(trans)
        return self

    def set_ease(self, ease):
        self.__dict__["_ease"] = int(ease)
        return self

    def set_loops(self, loops=0):
        self.__dict__["_loops"] = int(loops)
        return self

    def get_loops_left(self):
        d = self.__dict__
        return -1 if d["_loops"] == 0 else d["_loops"] - d["_loop"]

    def set_speed_scale(self, speed):
        self.__dict__["_speed"] = float(speed)
        return self

    def set_process_mode(self, mode):
        self.__dict__["_pmode"] = int(mode)
        return self

    def set_pause_mode(self, mode):
        self.__dict__["_pause"] = int(mode)
        return self

    def set_ignore_time_scale(self, ignore=True):
        self.__dict__["_ignore_ts"] = bool(ignore)
        return self

    def is_running(self):
        d = self.__dict__
        return d["_running"] and d["_valid"]

    def is_valid(self):
        return self.__dict__["_valid"]

    def play(self):
        self.__dict__["_running"] = True

    def pause(self):
        self.__dict__["_running"] = False

    def stop(self):
        d = self.__dict__
        d["_running"] = False
        d["_cur"] = 0
        d["_loop"] = 0
        d["_elapsed"] = 0.0
        for st in d["_steps"]:
            for tw in st:
                tw._reset()

    def kill(self):
        d = self.__dict__
        d["_valid"] = False
        d["_running"] = False
        t = d["_tree"]
        if t is not None:
            t._tweens.discard(self)

    def get_total_elapsed_time(self):
        return self.__dict__["_elapsed"]

    def custom_step(self, delta):
        d = self.__dict__
        if not d["_valid"]:
            return False
        was = d["_running"]
        d["_running"] = True
        self._advance(float(delta))
        d["_running"] = was
        return d["_valid"]

    def _alive(self):
        b = self.__dict__["_bound"]
        return b is None or not getattr(b, "_freed", False)

    def _advance(self, dt):
        d = self.__dict__
        if not d["_valid"] or not d["_running"]:
            return
        if not self._alive():
            self.kill()
            return
        if not d["_steps"]:
            # an empty tween finishes at once (Godot prints a warning)
            self._finish()
            return
        dt *= d["_speed"]
        d["_elapsed"] += dt
        guard = 0
        while d["_valid"] and d["_running"] and guard < 100000:
            guard += 1
            if d["_cur"] >= len(d["_steps"]):
                d["_loop"] += 1
                self.loop_finished.emit(d["_loop"])
                if d["_loops"] != 0 and d["_loop"] >= d["_loops"]:
                    self._finish()
                    return
                d["_cur"] = 0
                for st in d["_steps"]:
                    for tw in st:
                        tw._reset()
                continue
            step = d["_steps"][d["_cur"]]
            left = None
            all_done = True
            min_left = dt
            for tw in step:
                r = tw._step(dt)
                if r is None:
                    all_done = False
                else:
                    min_left = min(min_left, r) if left is not None else r
                    left = r if left is None else min(left, r)
            if not all_done:
                return
            idx = d["_cur"]
            d["_cur"] += 1
            self.step_finished.emit(idx)
            dt = left if left is not None else 0.0
            if dt <= 0 and d["_cur"] < len(d["_steps"]):
                # the next step still gets its zero-time start (interval of 0 or callback)
                dt = 0.0
            if dt <= 0 and d["_cur"] >= len(d["_steps"]):
                continue

    def _finish(self):
        d = self.__dict__
        d["_valid"] = False
        d["_running"] = False
        d["_finished"] = True
        t = d["_tree"]
        if t is not None:
            t._tweens.discard(self)
        self.finished.emit()


register("Tween", Tween)


# ----------------------------------------------------------------------------------------------------------------
# SceneTree
# ----------------------------------------------------------------------------------------------------------------
_MainLoop = cls("MainLoop")


class SceneTree(_MainLoop):
    _gd_native = "SceneTree"

    def _gd_construct(self):
        _MainLoop._gd_construct(self)
        d = self.__dict__
        d["_frame"] = 0
        d["_pframe"] = 0
        d["_acc"] = 0.0
        d["_dt"] = 0.0
        d["_pdt"] = 0.0
        d["_paused"] = False
        d["_groups_map"] = {}
        d["_timers"] = []
        d["_timers_nodes"] = set()
        d["_tweens"] = set()
        d["_proc_dirty"] = True
        d["_proc_list"] = []
        d["_phys_list"] = []
        d["_in_physics"] = False
        d["_quit"] = False
        d["_current_scene"] = None
        d["_time"] = 0.0
        d["_redraw"] = set()
        d["_root"] = None
        d["_exit_code"] = 0
        root = cls("Window")()
        root.__dict__["_name"] = "root"
        d["_root"] = root

    def _gd_activate(self, reset_time=True):
        root = self.__dict__["_root"]
        if reset_time:
            config.sim_time = 0.0
        # the root enters the tree itself
        root.__dict__["_tree"] = None
        root._gd_set_tree(self)

    # ---- API
    @property
    def root(self):
        return self.__dict__["_root"]

    def get_root(self):
        return self.__dict__["_root"]

    @property
    def paused(self):
        return self.__dict__["_paused"]

    @paused.setter
    def paused(self, v):
        self.set_pause(v)

    def set_pause(self, enable):
        d = self.__dict__
        enable = bool(enable)
        if d["_paused"] == enable:
            return
        d["_paused"] = enable
        what = NOTIFICATION_PAUSED if enable else NOTIFICATION_UNPAUSED
        for n in self._all_nodes():
            n._gd_notify(what)

    def is_paused(self):
        return self.__dict__["_paused"]

    @property
    def current_scene(self):
        return self.__dict__["_current_scene"]

    @current_scene.setter
    def current_scene(self, v):
        self.__dict__["_current_scene"] = v

    def get_current_scene(self):
        return self.__dict__["_current_scene"]

    def set_current_scene(self, node):
        self.__dict__["_current_scene"] = node

    def get_frame(self):
        return self.__dict__["_frame"]

    def get_node_count(self):
        return len(self._all_nodes())

    def quit(self, exit_code=0):
        self.__dict__["_quit"] = True
        self.__dict__["_exit_code"] = exit_code

    def has_group(self, name):
        return bool(self.__dict__["_groups_map"].get(str(name)))

    def _group_add(self, g, node):
        m = self.__dict__["_groups_map"].setdefault(g, [])
        if node not in m:
            m.append(node)

    def _group_remove(self, g, node):
        m = self.__dict__["_groups_map"].get(g)
        if m is not None and node in m:
            m.remove(node)
            if not m:
                del self.__dict__["_groups_map"][g]

    def get_nodes_in_group(self, group):
        from .containers import Array
        m = self.__dict__["_groups_map"].get(str(group), [])
        nodes = sorted(m, key=_order_key)
        return Array(nodes)

    def get_first_node_in_group(self, group):
        a = self.get_nodes_in_group(group)
        return a[0] if a else None

    def call_group(self, group, method, *args):
        for n in self.get_nodes_in_group(group):
            f = getattr(n, pyname(method), None)
            if f is None:
                raise GDError("Invalid call. Nonexistent function '%s' in base '%s'." % (method, n.get_class()))
            f(*args)

    def call_group_flags(self, flags, group, method, *args):
        self.call_group(group, method, *args)

    def notify_group(self, group, notification):
        for n in self.get_nodes_in_group(group):
            n.notification(notification)

    def set_group(self, group, property, value):
        for n in self.get_nodes_in_group(group):
            n.set(property, value)

    def create_timer(self, time_sec, process_always=True, process_in_physics=False, ignore_time_scale=False):
        t = SceneTreeTimer()
        d = t.__dict__
        d["_left"] = float(time_sec)
        d["_always"] = bool(process_always)
        d["_phys"] = bool(process_in_physics)
        d["_ignore_ts"] = bool(ignore_time_scale)
        self.__dict__["_timers"].append(t)
        return t

    def create_tween(self):
        tw = Tween()
        tw.__dict__["_tree"] = self
        self.__dict__["_tweens"].add(tw)
        return tw

    def get_processed_tweens(self):
        from .containers import Array
        return Array(self.__dict__["_tweens"])

    def change_scene_to_packed(self, packed_scene):
        node = packed_scene.instantiate()
        return self._change_scene(node)

    def change_scene_to_file(self, path):
        loader = _obj.loader_module()
        ps = loader.load(path)
        if ps is None:
            return 7
        return self.change_scene_to_packed(ps)

    def change_scene_to_node(self, node):
        return self._change_scene(node)

    def _change_scene(self, node):
        d = self.__dict__
        cur = d["_current_scene"]
        if cur is not None:
            cur.queue_free()
        self.root.add_child(node)
        d["_current_scene"] = node
        return 0

    def reload_current_scene(self):
        cur = self.__dict__["_current_scene"]
        if cur is None:
            return 31
        return 0

    def unload_current_scene(self):
        cur = self.__dict__["_current_scene"]
        if cur is not None:
            cur.free()
            self.__dict__["_current_scene"] = None

    def set_auto_accept_quit(self, v):
        pass

    def set_quit_on_go_back(self, v):
        pass

    def create_multiplayer_poll(self):
        pass

    def set_multiplayer(self, m, root_path=None):
        pass

    def get_multiplayer(self, for_path=None):
        return None

    def set_debug_collisions_hint(self, v):
        pass

    def get_collision_debug_hint(self):
        return False

    # ---- internals
    def _all_nodes(self):
        out = []
        stack = [self.__dict__["_root"]]
        while stack:
            n = stack.pop()
            out.append(n)
            stack.extend(reversed(n.__dict__["_children"]))
        return out

    def _can_process(self, node):
        m = node._eff_pmode()
        if m == PROCESS_DISABLED:
            return False
        paused = self.__dict__["_paused"]
        if m == PROCESS_ALWAYS:
            return True
        if m == PROCESS_WHEN_PAUSED:
            return paused
        return not paused

    def _rebuild(self):
        d = self.__dict__
        proc = []
        phys = []
        order = 0
        stack = [d["_root"]]
        while stack:
            n = stack.pop()
            nd = n.__dict__
            if nd["_proc"]:
                proc.append((nd["_prio"], order, n))
            if nd["_phys"]:
                phys.append((nd["_pprio"], order, n))
            order += 1
            stack.extend(reversed(nd["_children"]))
        proc.sort(key=lambda t: (t[0], t[1]))
        phys.sort(key=lambda t: (t[0], t[1]))
        d["_proc_list"] = [t[2] for t in proc]
        d["_phys_list"] = [t[2] for t in phys]
        d["_proc_dirty"] = False

    def _run_nodes(self, lst, vname, notif, dt):
        for n in list(lst):
            nd = n.__dict__
            if nd["_tree"] is not self or nd.get("_freed"):
                continue
            if getattr(n, "_freed", False):
                continue
            if not self._can_process(n):
                continue
            f = getattr(type(n), vname, None)
            if f is not None:
                r = f(n, dt)
                if type(r) is GeneratorType:
                    start_coroutine(r)
            nf = getattr(type(n), "_notification", None)
            if nf is not None:
                nf(n, notif)

    def _flush(self):
        _obj.flush_deferred()
        self._flush_deletes()

    def _flush_deletes(self):
        while _delete_queue:
            batch = list(_delete_queue)
            del _delete_queue[:]
            for n in batch:
                if getattr(n, "_freed", False):
                    continue
                n.free()

    def step(self, dt=1.0 / 60.0):
        """One frame: physics ticks, process, timers, tweens, deferred calls, deletions."""
        d = self.__dict__
        if d["_quit"]:
            return
        from . import singletons
        eng = singletons.get("Engine")
        ts = eng.time_scale
        pdt = 1.0 / eng.physics_ticks_per_second
        sdt = dt * ts
        d["_frame"] += 1
        d["_dt"] = sdt
        d["_acc"] += sdt
        n = 0
        inp = singletons.get("Input")
        inp._begin_frame(d["_frame"], d["_pframe"] + 1)
        max_steps = eng.max_physics_steps_per_frame
        while d["_acc"] >= pdt - 1e-9 and n < max_steps:
            d["_acc"] -= pdt
            if d["_acc"] < 0:
                d["_acc"] = 0.0
            n += 1
            d["_pframe"] += 1
            d["_in_physics"] = True
            d["_pdt"] = pdt * ts
            self.physics_frame.emit()
            if d["_proc_dirty"]:
                self._rebuild()
            self._run_nodes(d["_phys_list"], "_physics_process", NOTIFICATION_PHYSICS_PROCESS, pdt * ts)
            self._tick_timers(pdt * ts, pdt, True)
            self._tick_tweens(pdt * ts, True)
            self._flush()
            d["_in_physics"] = False
            inp._end_physics()
        if n == max_steps and d["_acc"] >= pdt:
            d["_acc"] = 0.0
        # idle
        self.process_frame.emit()
        if d["_proc_dirty"]:
            self._rebuild()
        self._run_nodes(d["_proc_list"], "_process", NOTIFICATION_PROCESS, sdt)
        self._tick_timers(sdt, dt, False)
        self._tick_tweens(sdt, False)
        self._do_redraw()
        self._flush()
        d["_time"] += dt
        config.sim_time = round((config.sim_time or 0.0) + dt, 9)
        inp._end_frame()
        for t in singletons.pending_ticks():
            t(sdt)

    def advance(self, seconds, dt=1.0 / 60.0):
        left = float(seconds)
        n = 0
        while left > 1e-9 and not self.__dict__["_quit"]:
            s = dt if left >= dt else left
            self.step(s)
            left -= s
            n += 1
        return n

    def flush(self):
        """Flush deferred calls and queued deletions now (for tests that do not step frames)."""
        self._flush()

    def _tick_timers(self, dt_scaled, dt_real, physics):
        d = self.__dict__
        keep = []
        fire = []
        for t in d["_timers"]:
            td = t.__dict__
            if td["_phys"] != physics or (d["_paused"] and not td["_always"]):
                keep.append(t)
                continue
            td["_left"] -= dt_real if td["_ignore_ts"] else dt_scaled
            (fire if td["_left"] <= 0 else keep).append(t)
        d["_timers"] = keep
        for t in fire:
            t.timeout.emit()
        for tn in list(d["_timers_nodes"]):
            if getattr(tn, "_freed", False):
                d["_timers_nodes"].discard(tn)
                continue
            want_phys = tn.__dict__["_pcb"] == 0
            if want_phys == physics and self._can_process(tn):
                tn._gd_tick(dt_scaled)

    def _tick_tweens(self, dt_scaled, physics):
        d = self.__dict__
        for tw in list(d["_tweens"]):
            td = tw.__dict__
            if not td["_valid"]:
                d["_tweens"].discard(tw)
                continue
            if (td["_pmode"] == 0) != physics:
                continue
            b = td["_bound"]
            if b is not None and not getattr(b, "_freed", False):
                if td["_pause"] == 0 and not self._can_process(b):
                    continue
            elif td["_pause"] == 1 and d["_paused"]:
                continue
            tw._advance(dt_scaled if not td["_ignore_ts"] else dt_scaled)

    def _do_redraw(self):
        d = self.__dict__
        if not d["_redraw"]:
            return
        items = sorted(d["_redraw"], key=_order_key)
        d["_redraw"].clear()
        for it in items:
            if getattr(it, "_freed", False) or it.__dict__["_tree"] is not self:
                continue
            it._gd_do_draw()

    def _dispatch_input(self, event):
        d = self.__dict__
        root = d["_root"]
        root.__dict__["_handled"] = False
        nodes = [n for n in self._all_nodes() if n.__dict__["_inp"]]
        for n in reversed(nodes):
            if getattr(n, "_freed", False) or not self._can_process(n):
                continue
            f = getattr(type(n), "_input", None)
            if f is not None:
                f(n, event)
            if root.__dict__["_handled"]:
                return
        nodes = [n for n in self._all_nodes() if n.__dict__["_uinp"]]
        for n in reversed(nodes):
            if getattr(n, "_freed", False) or not self._can_process(n):
                continue
            f = getattr(type(n), "_unhandled_input", None)
            if f is not None:
                f(n, event)
            if root.__dict__["_handled"]:
                return


register("SceneTree", SceneTree)
