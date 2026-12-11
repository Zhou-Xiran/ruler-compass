#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
尺规作图（缩放 / 平移 / 分级吸附 / 圆规量取 / 交点自动 / 撤销重做 / 无数据展示）
"""

import tkinter as tk
import math
import copy

# ======================================================================
# 一、几何运算
# ======================================================================

def line_coeff(a, b):
    A = b[1] - a[1]
    B = a[0] - b[0]
    C = b[0] * a[1] - a[0] * b[1]
    return A, B, C


def line_line(a1, a2, b1, b2):
    A1, B1, C1 = line_coeff(a1, a2)
    A2, B2, C2 = line_coeff(b1, b2)
    d = A1 * B2 - A2 * B1
    if abs(d) < 1e-12:
        return []
    x = (B1 * C2 - B2 * C1) / d
    y = (C1 * A2 - C2 * A1) / d
    return [(x, y)]


def line_circle(p1, p2, c, r):
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    A = dx * dx + dy * dy
    if A < 1e-18:
        return []
    fx, fy = p1[0] - c[0], p1[1] - c[1]
    B = 2 * (fx * dx + fy * dy)
    C = fx * fx + fy * fy - r * r
    disc = B * B - 4 * A * C
    if disc < -1e-9:
        return []
    disc = max(disc, 0.0)
    s = math.sqrt(disc)
    t1 = (-B - s) / (2 * A)
    t2 = (-B + s) / (2 * A)
    pts = [(p1[0] + t1 * dx, p1[1] + t1 * dy)]
    if abs(t1 - t2) > 1e-9:
        pts.append((p1[0] + t2 * dx, p1[1] + t2 * dy))
    return pts


def circle_circle(c1, r1, c2, r2):
    dx, dy = c2[0] - c1[0], c2[1] - c1[1]
    d2 = dx * dx + dy * dy
    d = math.sqrt(d2)
    if d < 1e-12:
        return []
    if d > r1 + r2 + 1e-9 or d < abs(r1 - r2) - 1e-9:
        return []
    a = (r1 * r1 - r2 * r2 + d2) / (2 * d)
    h2 = max(r1 * r1 - a * a, 0.0)
    h = math.sqrt(h2)
    xm = c1[0] + a * dx / d
    ym = c1[1] + a * dy / d
    if h < 1e-9:
        return [(xm, ym)]
    return [(xm - h * dy / d, ym + h * dx / d),
            (xm + h * dy / d, ym - h * dx / d)]


# ======================================================================
# 二、图元
# ======================================================================

class Point:
    def __init__(self, x, y, kind='free', data=None):
        self.x = float(x)
        self.y = float(y)
        self.kind = kind
        self.data = data
        self.valid = True

    def pos(self):
        return (self.x, self.y)


class Line:
    def __init__(self, a, b):
        self.a, self.b = a, b
        self.valid = True

    def dist(self, px, py):
        ax, ay = self.a.x, self.a.y
        bx, by = self.b.x, self.b.y
        dx, dy = bx - ax, by - ay
        L = math.hypot(dx, dy)
        if L < 1e-12:
            return 1e18
        return abs((px - ax) * dy - (py - ay) * dx) / L


class Circle:
    """
    圆。半径定义两种模式，均由显式字段存储，便于 deepcopy：
      · 固化：r_fixed 非 None
      · 动态：r_pt_a / r_pt_b 是点；缺失的一侧用 r_a_xy / r_b_xy 坐标兜底
    动态模式下半径 = 当前 |AB|，点移动圆跟随。
    """

    def __init__(self, center, r_fixed=None,
                 r_pt_a=None, r_a_xy=None,
                 r_pt_b=None, r_b_xy=None):
        self.c = center
        self.r_fixed = r_fixed
        self.r_pt_a = r_pt_a
        self.r_a_xy = r_a_xy
        self.r_pt_b = r_pt_b
        self.r_b_xy = r_b_xy
        self.deps = [p for p in (r_pt_a, r_pt_b) if p is not None]
        self.valid = True

    def radius(self):
        if self.r_fixed is not None:
            return self.r_fixed
        try:
            if self.r_pt_a is not None:
                ax, ay = self.r_pt_a.x, self.r_pt_a.y
            elif self.r_a_xy is not None:
                ax, ay = self.r_a_xy
            else:
                return 0.0
            if self.r_pt_b is not None:
                bx, by = self.r_pt_b.x, self.r_pt_b.y
            elif self.r_b_xy is not None:
                bx, by = self.r_b_xy
            else:
                return 0.0
            return math.hypot(bx - ax, by - ay)
        except Exception:
            return 0.0

    def dist(self, px, py):
        return abs(math.hypot(px - self.c.x, py - self.c.y) - self.radius())


def curve_intersect(c1, c2):
    if isinstance(c1, Line) and isinstance(c2, Line):
        return line_line(c1.a.pos(), c1.b.pos(), c2.a.pos(), c2.b.pos())
    if isinstance(c1, Line) and isinstance(c2, Circle):
        return line_circle(c1.a.pos(), c1.b.pos(), c2.c.pos(), c2.radius())
    if isinstance(c1, Circle) and isinstance(c2, Line):
        return line_circle(c2.a.pos(), c2.b.pos(), c1.c.pos(), c1.radius())
    return circle_circle(c1.c.pos(), c1.radius(), c2.c.pos(), c2.radius())


# ======================================================================
# 三、视图变换
# ======================================================================

class View:
    def __init__(self):
        self.scale = 1.0
        self.offset_x = 0.0
        self.offset_y = 0.0
        self.min_scale = 0.02
        self.max_scale = 200.0

    def world_to_screen(self, x, y):
        return (x * self.scale + self.offset_x,
                y * self.scale + self.offset_y)

    def screen_to_world(self, sx, sy):
        return ((sx - self.offset_x) / self.scale,
                (sy - self.offset_y) / self.scale)

    def zoom_at(self, sx, sy, factor):
        wx, wy = self.screen_to_world(sx, sy)
        ns = max(self.min_scale, min(self.max_scale, self.scale * factor))
        if abs(ns - self.scale) < 1e-12:
            return
        self.scale = ns
        self.offset_x = sx - wx * self.scale
        self.offset_y = sy - wy * self.scale

    def pan(self, dx, dy):
        self.offset_x += dx
        self.offset_y += dy

    def reset(self, w, h):
        self.scale = 1.0
        self.offset_x = w / 2.0
        self.offset_y = h / 2.0


# ======================================================================
# 四、界面
# ======================================================================

NAMES = {
    'point': '点', 'line': '直线', 'compass': '圆规',
    'move': '移动', 'erase': '删除', 'view': '视图',
}

HINTS = {
    'point': '点击放置自由点',
    'line': '依次点击两点作直线',
    'compass': '',
    'move': '拖动自由点',
    'erase': '点击要删除的对象',
    'view': '拖动平移，滚轮缩放',
}

BG        = '#16161c'
FG_CURVE  = '#e6e6f0'
C_FREE    = '#4fc3f7'
C_ISECT   = '#ffb74d'
C_PENDING = '#ff5252'
C_COMPASS = '#81c784'

C_SNAP_PT = '#ffeb3b'
C_SNAP_CV = '#ff9800'

POINT_RADIUS_PX   = 4.5
HIT_POINT_PX      = 12
HIT_CURVE_PX      = 8
SNAP_POINT_PX     = 18
SNAP_CURVE_PX     = 8
LINE_EXTEND_PX    = 20000
MAX_UNDO          = 50


class App:
    def __init__(self, root):
        self.root = root
        root.title('尺规作图')
        root.configure(bg=BG)

        self.points = []
        self.curves = []
        self.tool = 'point'
        self.pending = []
        self.drag = None
        self._drag_saved = None
        self.pan_last = None
        self.hover = None

        # 撤销 / 重做
        self.undo_stack = []
        self.redo_stack = []

        # 圆规
        self.compass_stage = 0
        self.compass_start = None
        self.compass_end = None
        self.compass_point_a = None
        self.compass_point_b = None
        self.compass_r = None

        self.view = View()
        self.view_inited = False

        self.snap_enabled = True
        self.shift_pressed = False

        self._build_ui()
        self.set_tool('point')

        root.bind_all('<Escape>', lambda e: self.reset_pending())
        root.bind_all('<KeyPress>', self.on_key_press)
        root.bind_all('<KeyRelease>', self.on_key_release)
        root.bind_all('<Control-z>', lambda e: self.undo())
        root.bind_all('<Control-Z>', lambda e: self.redo())
        root.bind_all('<Control-y>', lambda e: self.redo())

    # ---------------- 界面 ----------------
    def _build_ui(self):
        tb = tk.Frame(self.root, bg='#22222a')
        tb.pack(side='top', fill='x')

        self.buttons = {}
        for text, key in [('点', 'point'), ('直线', 'line'),
                          ('圆规', 'compass'),
                          ('移动', 'move'), ('删除', 'erase'),
                          ('视图', 'view')]:
            b = tk.Button(tb, text=text, width=5, relief='flat',
                          bg='#33333f', fg='#e0e0e8',
                          activebackground='#4a4a60',
                          command=lambda k=key: self.set_tool(k))
            b.pack(side='left', padx=2, pady=5)
            self.buttons[key] = b

        self.snap_btn = tk.Button(tb, text='吸附', width=6, relief='flat',
                                  bg='#2f5d9e', fg='#e0e0e8',
                                  activebackground='#4a4a60',
                                  command=self.toggle_snap)
        self.snap_btn.pack(side='left', padx=6, pady=5)

        # 右侧按钮（pack 顺序：先 pack 在最右）
        tk.Button(tb, text='清空', width=6, relief='flat',
                  bg='#4a2a2a', fg='#ffd0d0',
                  activebackground='#6a3a3a',
                  command=self.clear_all).pack(side='right', padx=3, pady=5)

        tk.Button(tb, text='重置视图', width=8, relief='flat',
                  bg='#2a3a4a', fg='#d0e0f0',
                  activebackground='#3a4a5a',
                  command=self.reset_view).pack(side='right', padx=3, pady=5)

        self.redo_btn = tk.Button(tb, text='重做', width=5, relief='flat',
                                  bg='#2a3a3a', fg='#c0d0c0',
                                  activebackground='#3a4a3a',
                                  command=self.redo)
        self.redo_btn.pack(side='right', padx=3, pady=5)

        self.undo_btn = tk.Button(tb, text='撤销', width=5, relief='flat',
                                  bg='#2a3a3a', fg='#c0d0c0',
                                  activebackground='#3a4a3a',
                                  command=self.undo)
        self.undo_btn.pack(side='right', padx=3, pady=5)

        self.status = tk.Label(self.root, text='', bg='#22222a', fg='#9aa0b0',
                               anchor='w', padx=8, pady=4)
        self.status.pack(side='bottom', fill='x')

        self.canvas = tk.Canvas(self.root, bg=BG, highlightthickness=0,
                                cursor='crosshair')
        self.canvas.pack(side='top', fill='both', expand=True)

        c = self.canvas
        c.bind('<Button-1>', self.on_button1)
        c.bind('<B1-Motion>', self.on_motion)
        c.bind('<ButtonRelease-1>', self.on_release)
        c.bind('<Button-2>', self.on_mb_press)
        c.bind('<B2-Motion>', self.on_mb_motion)
        c.bind('<ButtonRelease-2>', self.on_mb_release)
        c.bind('<MouseWheel>', self.on_wheel)
        c.bind('<Button-4>', lambda e: self.on_wheel_linux(e, 1.12))
        c.bind('<Button-5>', lambda e: self.on_wheel_linux(e, 1/1.12))
        c.bind('<Motion>', self.on_hover)
        c.bind('<Button-3>', lambda e: self.reset_pending())
        c.bind('<Leave>', self.on_leave)
        c.bind('<Configure>', self.on_configure)

    def on_configure(self, e):
        if not self.view_inited:
            self.view.offset_x = e.width / 2.0
            self.view.offset_y = e.height / 2.0
            self.view_inited = True
        self.redraw()

    # ---------------- 撤销 / 重做 ----------------
    def _capture_state(self):
        return copy.deepcopy({
            'points': self.points,
            'curves': self.curves,
        })

    def _state_changed(self, saved):
        if saved is None:
            return False
        if len(saved['points']) != len(self.points):
            return True
        if len(saved['curves']) != len(self.curves):
            return True
        for a, b in zip(saved['points'], self.points):
            if abs(a.x - b.x) > 1e-9 or abs(a.y - b.y) > 1e-9:
                return True
        return False

    def _commit_undo(self, saved):
        if not self._state_changed(saved):
            return
        self.undo_stack.append(saved)
        if len(self.undo_stack) > MAX_UNDO:
            self.undo_stack.pop(0)
        self.redo_stack.clear()

    def _apply_state(self, state):
        self.points = state['points']
        self.curves = state['curves']
        self.pending = []
        self._reset_compass()
        self.hover = None
        self.drag = None
        self._drag_saved = None
        self.redraw()

    def undo(self):
        if not self.undo_stack:
            return
        self.redo_stack.append(self._capture_state())
        self._apply_state(self.undo_stack.pop())

    def redo(self):
        if not self.redo_stack:
            return
        self.undo_stack.append(self._capture_state())
        self._apply_state(self.redo_stack.pop())

    # ---------------- 工具状态 ----------------
    def set_tool(self, key):
        if key == 'compass' and self.tool == 'compass' and self.compass_stage == 2:
            self._reset_compass()

        self.tool = key
        self.pending = []
        self.drag = None
        self._drag_saved = None
        self.pan_last = None
        self.hover = None

        for k, b in self.buttons.items():
            b.configure(bg='#2f5d9e' if k == key else '#33333f')

        if key == 'view':
            self.canvas.configure(cursor='fleur')
        elif key == 'move':
            self.canvas.configure(cursor='hand2')
        else:
            self.canvas.configure(cursor='crosshair')

        self.update_status()
        self.redraw()

    def _reset_compass(self):
        self.compass_stage = 0
        self.compass_start = None
        self.compass_end = None
        self.compass_point_a = None
        self.compass_point_b = None
        self.compass_r = None

    def reset_view(self):
        w = self.canvas.winfo_width() or 980
        h = self.canvas.winfo_height() or 700
        self.view.reset(w, h)
        self.redraw()

    def reset_pending(self):
        self.pending = []
        self._reset_compass()
        self.hover = None
        self.redraw()

    def clear_all(self):
        if not self.points and not self.curves:
            return
        saved = self._capture_state()
        self.points = []
        self.curves = []
        self.pending = []
        self._reset_compass()
        self.redraw()
        self._commit_undo(saved)

    def toggle_snap(self):
        self.snap_enabled = not self.snap_enabled
        self.snap_btn.configure(
            bg='#2f5d9e' if self.snap_enabled else '#33333f')
        self.hover = None
        self.redraw()

    def on_key_press(self, e):
        if e.keysym in ('Shift_L', 'Shift_R') and not self.shift_pressed:
            self.shift_pressed = True
            self.hover = None
            self.redraw()

    def on_key_release(self, e):
        if e.keysym in ('Shift_L', 'Shift_R') and self.shift_pressed:
            self.shift_pressed = False
            self.hover = None
            self.redraw()

    def update_status(self):
        t = self.tool
        if t == 'compass':
            if self.compass_stage == 0:
                hint = '点击量取张角起点'
            elif self.compass_stage == 1:
                hint = '点击量取张角终点'
            else:
                hint = '点击画圆（Esc 重新量取）'
        else:
            hint = HINTS[t]
        self.status.configure(text='{}　|　{}'.format(NAMES[t], hint))

    # ---------------- 查找 ----------------
    def nearest_point(self, sx, sy, r=HIT_POINT_PX):
        best, bd = None, r * r
        for p in self.points:
            if not p.valid:
                continue
            px, py = self.view.world_to_screen(p.x, p.y)
            d = (px - sx) ** 2 + (py - sy) ** 2
            if d < bd:
                best, bd = p, d
        return best

    def nearest_curve(self, sx, sy, r=HIT_CURVE_PX):
        wx, wy = self.view.screen_to_world(sx, sy)
        thr = r / self.view.scale
        best, bd = None, thr
        for c in self.curves:
            if not c.valid:
                continue
            d = c.dist(wx, wy)
            if d < bd:
                best, bd = c, d
        return best

    def add_free_point(self, wx, wy):
        p = Point(wx, wy)
        self.points.append(p)
        return p

    # ---------------- 分级吸附 ----------------
    def get_snap_target(self, sx, sy):
        if not self.snap_enabled or self.shift_pressed:
            return sx, sy, None
        v = self.view

        p = self.nearest_point(sx, sy, SNAP_POINT_PX)
        if p is not None:
            px, py = v.world_to_screen(p.x, p.y)
            return px, py, ('point', p)

        wx, wy = v.screen_to_world(sx, sy)
        thr_world = SNAP_CURVE_PX / v.scale
        nearby = [c for c in self.curves
                  if c.valid and c.dist(wx, wy) < thr_world * 1.5]

        if nearby:
            best_d, best = thr_world, None
            for c in nearby:
                d = c.dist(wx, wy)
                if d < best_d:
                    if isinstance(c, Line):
                        ax, ay = c.a.x, c.a.y
                        bx, by = c.b.x, c.b.y
                        dx, dy = bx - ax, by - ay
                        L2 = dx * dx + dy * dy
                        if L2 < 1e-18:
                            continue
                        u = ((wx - ax) * dx + (wy - ay) * dy) / L2
                        pxw, pyw = ax + u * dx, ay + u * dy
                        param = u
                    else:
                        cx, cy = c.c.x, c.c.y
                        rad = c.radius()
                        if rad < 1e-9:
                            continue
                        theta = math.atan2(wy - cy, wx - cx)
                        pxw = cx + rad * math.cos(theta)
                        pyw = cy + rad * math.sin(theta)
                        param = theta
                    best_d = d
                    best = (pxw, pyw, ('on_curve', c, param))
            if best is not None:
                pxw, pyw, info = best
                px, py = v.world_to_screen(pxw, pyw)
                return px, py, info

        return sx, sy, None

    def get_or_create_point_at(self, sx, sy):
        if self.snap_enabled and not self.shift_pressed:
            sx, sy, info = self.get_snap_target(sx, sy)
        else:
            info = None

        if info is None:
            wx, wy = self.view.screen_to_world(sx, sy)
            return self.add_free_point(wx, wy)

        kind = info[0]
        if kind == 'point':
            return info[1]

        if kind == 'on_curve':
            _, c, param = info
            if isinstance(c, Line):
                ax, ay = c.a.x, c.a.y
                bx, by = c.b.x, c.b.y
                wx = ax + param * (bx - ax)
                wy = ay + param * (by - ay)
            else:
                cx, cy = c.c.x, c.c.y
                rad = c.radius()
                wx = cx + rad * math.cos(param)
                wy = cy + rad * math.sin(param)
            for p in self.points:
                if p.valid and abs(p.x - wx) < 1e-6 and abs(p.y - wy) < 1e-6:
                    return p
            p = Point(wx, wy, 'on_curve', (c, param))
            self.points.append(p)
            return p

        wx, wy = self.view.screen_to_world(sx, sy)
        return self.add_free_point(wx, wy)

    # ---------------- 鼠标 ----------------
    def on_button1(self, e):
        if self.tool == 'move':
            p = self.nearest_point(e.x, e.y)
            if p is not None and p.kind == 'free':
                self.drag = p
                self._drag_saved = self._capture_state()
        elif self.tool == 'view':
            self.pan_last = (e.x, e.y)
            self.canvas.configure(cursor='fleur')
        else:
            self.click(e.x, e.y)

    def on_motion(self, e):
        if self.tool == 'view' and self.pan_last is not None:
            dx = e.x - self.pan_last[0]
            dy = e.y - self.pan_last[1]
            self.view.pan(dx, dy)
            self.pan_last = (e.x, e.y)
            self.redraw()
            return
        if self.drag is not None:
            wx, wy = self.view.screen_to_world(e.x, e.y)
            self.drag.x = wx
            self.drag.y = wy
            self.redraw()

    def on_release(self, e):
        if self.drag is not None and self._drag_saved is not None:
            self._commit_undo(self._drag_saved)
            self._drag_saved = None
        self.drag = None
        if self.tool == 'view':
            self.pan_last = None

    def on_mb_press(self, e):
        self.pan_last = (e.x, e.y)
        self.canvas.configure(cursor='fleur')

    def on_mb_motion(self, e):
        if self.pan_last is not None:
            dx = e.x - self.pan_last[0]
            dy = e.y - self.pan_last[1]
            self.view.pan(dx, dy)
            self.pan_last = (e.x, e.y)
            self.redraw()

    def on_mb_release(self, e):
        self.pan_last = None
        if self.tool == 'view':
            self.canvas.configure(cursor='fleur')
        elif self.tool == 'move':
            self.canvas.configure(cursor='hand2')
        else:
            self.canvas.configure(cursor='crosshair')

    def on_wheel(self, e):
        factor = 1.12 if e.delta > 0 else 1 / 1.12
        self.view.zoom_at(e.x, e.y, factor)
        self.redraw()

    def on_wheel_linux(self, e, factor):
        self.view.zoom_at(e.x, e.y, factor)
        self.redraw()

    def on_hover(self, e):
        if self.tool in ('move', 'erase', 'view'):
            if self.hover is not None:
                self.hover = None
                self.redraw()
            return

        if self.snap_enabled and not self.shift_pressed:
            sx, sy, info = self.get_snap_target(e.x, e.y)
        else:
            sx, sy, info = e.x, e.y, None

        new_hover = (sx, sy, info)
        if self.hover is None:
            self.hover = new_hover
            self.redraw()
            return
        if (abs(self.hover[0] - sx) > 1
                or abs(self.hover[1] - sy) > 1
                or self.hover[2] != info):
            self.hover = new_hover
            self.redraw()

    def on_leave(self, e):
        if self.hover is not None:
            self.hover = None
            self.redraw()

    # ---------------- 点击 ----------------
    def click(self, sx, sy):
        saved = self._capture_state()

        if self.snap_enabled and not self.shift_pressed:
            sx, sy, _info = self.get_snap_target(sx, sy)

        t = self.tool

        if t == 'point':
            self.get_or_create_point_at(sx, sy)

        elif t == 'line':
            p = self.get_or_create_point_at(sx, sy)
            if self.pending and self.pending[0] is p:
                self.redraw()
                return
            self.pending.append(p)
            if len(self.pending) == 2:
                a, b = self.pending
                self.curves.append(Line(a, b))
                self.pending = []

        elif t == 'compass':
            self.click_compass(sx, sy)

        elif t == 'erase':
            self.erase_at(sx, sy)

        self.redraw()
        self._commit_undo(saved)

    def click_compass(self, sx, sy):
        if self.compass_stage == 2:
            if self.compass_r is None or self.compass_r < 1e-9:
                return
            center = self.get_or_create_point_at(sx, sy)
            a = self.compass_point_a
            b = self.compass_point_b

            if a is None and b is None:
                # 两端都是临时位置 → 固化半径
                self.curves.append(Circle(center, r_fixed=self.compass_r))
            else:
                # 至少一端是已有点 → 动态半径；缺的一端用坐标兜底
                self.curves.append(Circle(
                    center,
                    r_pt_a=a,
                    r_a_xy=None if a is not None else self.compass_start,
                    r_pt_b=b,
                    r_b_xy=None if b is not None else self.compass_end,
                ))
            return

        wx, wy = self.view.screen_to_world(sx, sy)
        snap_pt = None
        if self.snap_enabled and not self.shift_pressed:
            _, _, info = self.get_snap_target(sx, sy)
            if info is not None and info[0] == 'point':
                snap_pt = info[1]
                wx, wy = snap_pt.x, snap_pt.y

        if self.compass_stage == 0:
            self.compass_start = (wx, wy)
            self.compass_point_a = snap_pt
            self.compass_stage = 1
        else:
            ax, ay = self.compass_start
            r = math.hypot(wx - ax, wy - ay)
            if r < 1e-9:
                return
            self.compass_end = (wx, wy)
            self.compass_point_b = snap_pt
            self.compass_r = r
            self.compass_stage = 2

    def erase_at(self, sx, sy):
        p = self.nearest_point(sx, sy)
        if p is not None:
            self.points.remove(p)
            self.pending = []
            self.cleanup()
            return
        c = self.nearest_curve(sx, sy)
        if c is not None:
            self.curves.remove(c)
            self.pending = []
            self.cleanup()

    # ---------------- 清理 ----------------
    def cleanup(self):
        while True:
            ps = set(self.points)
            new_curves = [c for c in self.curves if self._curve_ok(c, ps)]
            cs = set(new_curves)
            new_points = []
            for p in self.points:
                if p.kind == 'free':
                    new_points.append(p)
                elif p.kind == 'isect':
                    if p.data[0] in cs and p.data[1] in cs:
                        new_points.append(p)
                elif p.kind == 'on_curve':
                    if p.data[0] in cs:
                        new_points.append(p)
            if (len(new_curves) == len(self.curves)
                    and len(new_points) == len(self.points)):
                break
            self.curves = new_curves
            self.points = new_points

        if (self.compass_stage == 2
                and self.compass_point_a is not None
                and self.compass_point_a not in set(self.points)):
            self.compass_point_a = None
        if (self.compass_stage == 2
                and self.compass_point_b is not None
                and self.compass_point_b not in set(self.points)):
            self.compass_point_b = None

    @staticmethod
    def _curve_ok(c, ps):
        if isinstance(c, Line):
            return c.a in ps and c.b in ps
        return c.c in ps and all(d in ps for d in c.deps)

    def _curve_points_valid(self, c):
        if isinstance(c, Line):
            return c.a.valid and c.b.valid
        return c.c.valid and all(d.valid for d in c.deps)

    # ---------------- 自动交点 ----------------
    def ensure_auto_intersections(self):
        ps = set(self.points)
        existing = set()
        for p in self.points:
            if p.kind == 'isect':
                c1, c2, idx = p.data
                existing.add((id(c1), id(c2), idx))

        new_points = []
        n = len(self.curves)
        for i in range(n):
            c1 = self.curves[i]
            if not self._curve_ok(c1, ps):
                continue
            if not self._curve_points_valid(c1):
                continue
            for j in range(i + 1, n):
                c2 = self.curves[j]
                if not self._curve_ok(c2, ps):
                    continue
                if not self._curve_points_valid(c2):
                    continue
                pts = curve_intersect(c1, c2)
                for idx, (x, y) in enumerate(pts):
                    key = (id(c1), id(c2), idx)
                    if key in existing:
                        continue
                    dup = False
                    for p in self.points:
                        if (p.valid
                                and abs(p.x - x) < 1e-6
                                and abs(p.y - y) < 1e-6):
                            dup = True
                            break
                    if dup:
                        continue
                    new_points.append(Point(x, y, 'isect', (c1, c2, idx)))
                    existing.add(key)
        if new_points:
            self.points.extend(new_points)

    # ---------------- 依赖更新 ----------------
    def update_point_on_curve(self, p):
        c, param = p.data
        if isinstance(c, Line):
            ax, ay = c.a.x, c.a.y
            bx, by = c.b.x, c.b.y
            p.x = ax + param * (bx - ax)
            p.y = ay + param * (by - ay)
        else:
            cx, cy = c.c.x, c.c.y
            rad = c.radius()
            p.x = cx + rad * math.cos(param)
            p.y = cy + rad * math.sin(param)

    def update_derived(self):
        self.ensure_auto_intersections()

        max_iter = max(12, len(self.points) + 3)
        for _ in range(max_iter):
            changed = False
            ps = set(self.points)

            for c in self.curves:
                exist = self._curve_ok(c, ps)
                nv = exist and self._curve_points_valid(c)
                if c.valid != nv:
                    c.valid = nv
                    changed = True

            for p in self.points:
                if p.kind == 'isect':
                    c1, c2, idx = p.data
                    if c1.valid and c2.valid:
                        pts = curve_intersect(c1, c2)
                        if idx < len(pts):
                            nx, ny = pts[idx]
                            if (abs(p.x - nx) > 1e-9
                                    or abs(p.y - ny) > 1e-9):
                                p.x, p.y = nx, ny
                                changed = True
                            if not p.valid:
                                p.valid = True
                                changed = True
                        else:
                            if p.valid:
                                p.valid = False
                                changed = True
                    else:
                        if p.valid:
                            p.valid = False
                            changed = True

                elif p.kind == 'on_curve':
                    c, param = p.data
                    if c.valid:
                        old = (p.x, p.y)
                        self.update_point_on_curve(p)
                        if old != (p.x, p.y):
                            changed = True
                        if not p.valid:
                            p.valid = True
                            changed = True
                    else:
                        if p.valid:
                            p.valid = False
                            changed = True

            if not changed:
                break

    # ---------------- 绘制 ----------------
    def redraw(self):
        self.update_derived()
        cv = self.canvas
        cv.delete('all')
        v = self.view

        for cur in self.curves:
            if not cur.valid:
                continue
            if isinstance(cur, Line):
                sx1, sy1 = v.world_to_screen(cur.a.x, cur.a.y)
                sx2, sy2 = v.world_to_screen(cur.b.x, cur.b.y)
                dx, dy = sx2 - sx1, sy2 - sy1
                L = math.hypot(dx, dy)
                if L < 1e-9:
                    continue
                k = LINE_EXTEND_PX
                cv.create_line(sx1 - dx / L * k, sy1 - dy / L * k,
                               sx1 + dx / L * k, sy1 + dy / L * k,
                               fill=FG_CURVE, width=1.5)
            else:
                sr = cur.radius() * v.scale
                if sr < 0.4 or sr > 1e5:
                    continue
                cx, cy = v.world_to_screen(cur.c.x, cur.c.y)
                cv.create_oval(cx - sr, cy - sr, cx + sr, cy + sr,
                               outline=FG_CURVE, width=1.5)

        for obj in self.pending:
            if isinstance(obj, Point):
                if not obj.valid:
                    continue
                sx, sy = v.world_to_screen(obj.x, obj.y)
                cv.create_oval(sx - 8, sy - 8, sx + 8, sy + 8,
                               outline=C_PENDING, width=2)
            elif isinstance(obj, Line):
                if not obj.valid:
                    continue
                sx1, sy1 = v.world_to_screen(obj.a.x, obj.a.y)
                sx2, sy2 = v.world_to_screen(obj.b.x, obj.b.y)
                dx, dy = sx2 - sx1, sy2 - sy1
                L = math.hypot(dx, dy)
                if L > 1e-9:
                    k = LINE_EXTEND_PX
                    cv.create_line(sx1 - dx / L * k, sy1 - dy / L * k,
                                   sx1 + dx / L * k, sy1 + dy / L * k,
                                   fill=C_PENDING, width=2)
            else:
                if not obj.valid:
                    continue
                sr = obj.radius() * v.scale
                cx, cy = v.world_to_screen(obj.c.x, obj.c.y)
                cv.create_oval(cx - sr - 3, cy - sr - 3,
                               cx + sr + 3, cy + sr + 3,
                               outline=C_PENDING, width=2)

        if (self.tool == 'compass'
                and self.compass_stage == 1
                and self.compass_start is not None):
            ax, ay = v.world_to_screen(self.compass_start[0],
                                       self.compass_start[1])
            cv.create_oval(ax - 5, ay - 5, ax + 5, ay + 5,
                           outline=C_COMPASS, width=1.5)
            if self.hover is not None:
                hx, hy = self.hover[0], self.hover[1]
                cv.create_line(ax, ay, hx, hy,
                               fill=C_COMPASS, dash=(4, 3), width=1)

        if self.tool == 'compass' and self.compass_stage == 2 \
                and self.hover is not None:
            if self.compass_r is not None:
                a = self.compass_point_a
                b = self.compass_point_b
                if a is not None and b is not None:
                    r_cur = math.hypot(b.x - a.x, b.y - a.y)
                elif a is not None:
                    r_cur = math.hypot(self.compass_end[0] - a.x,
                                       self.compass_end[1] - a.y)
                elif b is not None:
                    r_cur = math.hypot(b.x - self.compass_start[0],
                                       b.y - self.compass_start[1])
                else:
                    r_cur = self.compass_r
                sr = r_cur * v.scale
                hx, hy = self.hover[0], self.hover[1]
                if 0.4 < sr < 1e5:
                    cv.create_oval(hx - sr, hy - sr, hx + sr, hy + sr,
                                   outline=C_COMPASS, dash=(3, 4), width=1)

        for p in self.points:
            if not p.valid:
                continue
            sx, sy = v.world_to_screen(p.x, p.y)
            r = POINT_RADIUS_PX
            color = C_FREE if p.kind == 'free' else C_ISECT
            cv.create_oval(sx - r, sy - r, sx + r, sy + r,
                           fill=color, outline='')

        if self.hover is not None and self.hover[2] is not None:
            hx, hy, info = self.hover
            kind = info[0]
            if kind == 'point':
                cv.create_oval(hx - 12, hy - 12, hx + 12, hy + 12,
                               outline=C_SNAP_PT, width=2.5)
                cv.create_line(hx - 15, hy, hx - 5, hy,
                               fill=C_SNAP_PT, width=2)
                cv.create_line(hx + 5, hy, hx + 15, hy,
                               fill=C_SNAP_PT, width=2)
                cv.create_line(hx, hy - 15, hx, hy - 5,
                               fill=C_SNAP_PT, width=2)
                cv.create_line(hx, hy + 5, hx, hy + 15,
                               fill=C_SNAP_PT, width=2)
            elif kind == 'on_curve':
                cv.create_rectangle(hx - 6, hy - 6, hx + 6, hy + 6,
                                    outline=C_SNAP_CV, width=2)
                cv.create_oval(hx - 2, hy - 2, hx + 2, hy + 2,
                               fill=C_SNAP_CV, outline='')

        self._update_undo_buttons()
        self.update_status()

    def _update_undo_buttons(self):
        self.undo_btn.configure(
            state='normal' if self.undo_stack else 'disabled',
            fg='#c0d0c0' if self.undo_stack else '#555555')
        self.redo_btn.configure(
            state='normal' if self.redo_stack else 'disabled',
            fg='#c0d0c0' if self.redo_stack else '#555555')


def main():
    root = tk.Tk()
    root.geometry('980x700')
    App(root)
    root.mainloop()


if __name__ == '__main__':
    main()