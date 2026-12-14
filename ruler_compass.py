#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
尺规作图（缩放 / 平移 / 分级吸附 / 圆规量取 / 交点自动 / 撤销重做 / 线段高亮 / 相对分辨率自适应 / 启动最大化）
"""

import tkinter as tk
import math
import copy
import os
import sys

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


class HighlightSegment:
    def __init__(self, curve, p1, p2, clockwise=None):
        self.curve = curve
        self.p1 = p1
        self.p2 = p2
        self.clockwise = clockwise
        self.valid = True


def curve_intersect(c1, c2):
    if isinstance(c1, Line) and isinstance(c2, Line):
        return line_line(c1.a.pos(), c1.b.pos(), c2.a.pos(), c2.b.pos())
    if isinstance(c1, Line) and isinstance(c2, Circle):
        return line_circle(c1.a.pos(), c1.b.pos(), c2.c.pos(), c2.radius())
    if isinstance(c1, Circle) and isinstance(c2, Line):
        return line_circle(c2.a.pos(), c2.b.pos(), c1.c.pos(), c1.radius())
    return circle_circle(c1.c.pos(), c1.radius(), c2.c.pos(), c2.radius())


# ======================================================================
# 三、窗口最大化与视图
# ======================================================================

def maximize_window(root):
    root.update_idletasks()
    if sys.platform == 'win32':
        try:
            root.state('zoomed')
            return
        except Exception:
            pass
    try:
        root.attributes('-zoomed', True)
        return
    except Exception:
        pass
    try:
        root.state('zoomed')
        return
    except Exception:
        pass
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    root.geometry(f'{sw}x{sh}+0+0')


class View:
    def __init__(self, base_scale=1.0):
        self.base_scale = float(base_scale)
        self.scale = self.base_scale
        self.offset_x = 0.0
        self.offset_y = 0.0
        self.min_scale = 0.02 * self.base_scale
        self.max_scale = 200.0 * self.base_scale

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
        self.scale = self.base_scale
        self.offset_x = w / 2.0
        self.offset_y = h / 2.0


# ======================================================================
# 四、界面
# ======================================================================

NAMES = {
    'point': '点', 'line': '直线', 'line_hl': '直线并高亮',
    'compass': '圆规', 'highlight': '高亮',
    'move': '移动', 'erase': '删除', 'view': '视图',
}

HINTS = {
    'point': '点击放置自由点',
    'line': '依次点击两点作直线（提示：右键此按钮可选“直线并高亮”）',
    'line_hl': '依次点击两点，作直线并高亮两点之间的线段',
    'compass': '',
    'highlight': '依次点击两点，高亮它们之间的线段/弧段',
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
C_HIGHLIGHT = '#00e5ff'

POINT_RADIUS_PX = 4.5
HIT_POINT_PX    = 12.0
HIT_CURVE_PX    = 8.0
SNAP_POINT_PX   = 18.0
SNAP_CURVE_PX   = 8.0
LINE_EXTEND_PX  = 20000.0
MAX_UNDO        = 50


class App:
    def __init__(self, root):
        self.root = root
        root.title('尺规作图')
        root.configure(bg=BG)

        self._padded_widgets = []
        self._last_screen_size = (0, 0)
        self._pending_init_view = True

        self.S = 1.0
        self.apply_scale(self._calc_scale())

        self.points = []
        self.curves = []
        self.highlights = []

        self.tool = 'point'
        self.pending = []
        self.drag = None
        self._drag_saved = None
        self.pan_last = None
        self.hover = None

        self.highlight_stage = 0
        self.highlight_p1 = None
        self.highlight_p2 = None
        self.highlight_candidates = []
        self.highlight_hover_c = None
        self.highlight_hover_pos = None

        self.undo_stack = []
        self.redo_stack = []

        self.compass_stage = 0
        self.compass_start = None
        self.compass_end = None
        self.compass_point_a = None
        self.compass_point_b = None
        self.compass_r = None

        self.view = View(base_scale=self.S)
        self.view_inited = False

        self.snap_enabled = True
        self.shift_pressed = False

        self._build_ui()
        self.set_tool('point')

        self._last_screen_size = (
            root.winfo_screenwidth(),
            root.winfo_screenheight()
        )

        self.root.after(10, self._after_start)

        root.bind_all('<Escape>', lambda e: self.reset_pending())
        root.bind_all('<KeyPress>', self.on_key_press)
        root.bind_all('<KeyRelease>', self.on_key_release)
        root.bind_all('<Control-z>', lambda e: self.undo())
        root.bind_all('<Control-Z>', lambda e: self.redo())
        root.bind_all('<Control-y>', lambda e: self.redo())

    def _after_start(self):
        maximize_window(self.root)
        self.root.update_idletasks()
        w = self.canvas.winfo_width() or self.root.winfo_width()
        h = self.canvas.winfo_height() or self.root.winfo_height()
        if w > 10 and h > 10:
            self.view.reset(w, h)
            self.view_inited = True
            self._pending_init_view = False
        self.redraw()

    # ---------------- 相对分辨率缩放 ----------------
    def _calc_scale(self):
        env = os.environ.get('RULER_COMPASS_SCALE')
        if env:
            try:
                s = float(env)
                if 0.5 <= s <= 4.0:
                    return s
            except ValueError:
                pass

        sw = max(1, self.root.winfo_screenwidth())
        sh = max(1, self.root.winfo_screenheight())
        # 以 1920x1080 为相对基准 1.0，纯按屏幕相对尺寸缩放
        scale = min(sw / 1920.0, sh / 1080.0)
        return max(0.5, min(4.0, scale))

    def apply_scale(self, new_S):
        old_S = getattr(self, 'S', new_S)
        self.S = float(new_S)

        self.point_radius    = POINT_RADIUS_PX * self.S
        self.hit_point       = HIT_POINT_PX * self.S
        self.hit_curve       = HIT_CURVE_PX * self.S
        self.snap_point      = SNAP_POINT_PX * self.S
        self.snap_curve      = SNAP_CURVE_PX * self.S
        self.line_width      = 1.5 * self.S
        self.pending_width   = 2.0 * self.S
        self.highlight_width = 4.0 * self.S

        # 字体/控件相对缩放：以 96/72 为基准再乘 S
        try:
            self.root.tk.call('tk', 'scaling', (96.0 / 72.0) * self.S)
        except Exception:
            pass

        for w, px_b, py_b in getattr(self, '_padded_widgets', []):
            try:
                w.pack_configure(padx=self.px(px_b), pady=self.px(py_b))
            except Exception:
                pass

        if hasattr(self, 'status'):
            try:
                self.status.configure(padx=self.px(8), pady=self.px(4))
            except Exception:
                pass

        if hasattr(self, 'view'):
            ratio = self.S / old_S if old_S > 0 else 1.0
            self.view.base_scale = self.S
            self.view.scale *= ratio
            self.view.min_scale = 0.02 * self.S
            self.view.max_scale = 200.0 * self.S

    def px(self, v):
        return int(round(v * self.S))

    def dash(self, a, b):
        return (max(1, self.px(a)), max(1, self.px(b)))

    # ---------------- UI ----------------
    def _pack_padded(self, widget, side, padx_base, pady_base, **kw):
        widget.pack(side=side, padx=self.px(padx_base),
                    pady=self.px(pady_base), **kw)
        self._padded_widgets.append((widget, padx_base, pady_base))

    def _build_ui(self):
        tb = tk.Frame(self.root, bg='#22222a')
        tb.pack(side='top', fill='x')

        self.buttons = {}
        for text, key in [('点', 'point'), ('直线', 'line'),
                          ('圆规', 'compass'), ('高亮', 'highlight'),
                          ('移动', 'move'), ('删除', 'erase'),
                          ('视图', 'view')]:
            b = tk.Button(tb, text=text, width=5, relief='flat',
                          bg='#33333f', fg='#e0e0e8',
                          activebackground='#4a4a60',
                          command=lambda k=key: self.set_tool(k))
            self._pack_padded(b, 'left', 2, 5)
            self.buttons[key] = b

        self.line_menu = tk.Menu(
            self.root, tearoff=0, bg='#22222a', fg='#e0e0e8',
            activebackground='#4a4a60', activeforeground='#ffffff'
        )
        self.line_menu.add_command(label='作无限长直线',
                                   command=lambda: self.set_tool('line'))
        self.line_menu.add_command(label='作直线并高亮线段',
                                   command=lambda: self.set_tool('line_hl'))

        def show_line_menu(e):
            self.line_menu.tk_popup(e.x_root, e.y_root)

        self.buttons['line'].bind('<Button-3>', show_line_menu)

        self.snap_btn = tk.Button(tb, text='吸附', width=6, relief='flat',
                                  bg='#2f5d9e', fg='#e0e0e8',
                                  activebackground='#4a4a60',
                                  command=self.toggle_snap)
        self._pack_padded(self.snap_btn, 'left', 6, 5)

        b_clear = tk.Button(tb, text='清空', width=6, relief='flat',
                            bg='#4a2a2a', fg='#ffd0d0',
                            activebackground='#6a3a3a',
                            command=self.clear_all)
        self._pack_padded(b_clear, 'right', 3, 5)

        b_reset = tk.Button(tb, text='重置视图', width=8, relief='flat',
                            bg='#2a3a4a', fg='#d0e0f0',
                            activebackground='#3a4a5a',
                            command=self.reset_view)
        self._pack_padded(b_reset, 'right', 3, 5)

        self.redo_btn = tk.Button(tb, text='重做', width=5, relief='flat',
                                  bg='#2a3a3a', fg='#c0d0c0',
                                  activebackground='#3a4a3a',
                                  command=self.redo)
        self._pack_padded(self.redo_btn, 'right', 3, 5)

        self.undo_btn = tk.Button(tb, text='撤销', width=5, relief='flat',
                                  bg='#2a3a3a', fg='#c0d0c0',
                                  activebackground='#3a4a3a',
                                  command=self.undo)
        self._pack_padded(self.undo_btn, 'right', 3, 5)

        self.status = tk.Label(self.root, text='', bg='#22222a', fg='#9aa0b0',
                               anchor='w', padx=self.px(8), pady=self.px(4))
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
        c.bind('<Button-5>', lambda e: self.on_wheel_linux(e, 1 / 1.12))
        c.bind('<Motion>', self.on_hover)
        c.bind('<Button-3>', lambda e: self.reset_pending())
        c.bind('<Leave>', self.on_leave)
        c.bind('<Configure>', self.on_configure)

    def on_configure(self, e):
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        if (sw, sh) != self._last_screen_size:
            self._last_screen_size = (sw, sh)
            new_S = self._calc_scale()
            if abs(new_S - self.S) > 1e-3:
                self.apply_scale(new_S)
            self.root.after(10, lambda: maximize_window(self.root))

        if (self._pending_init_view and e.width > 100 and e.height > 100
                and e.width >= self.root.winfo_width() - 50):
            self.view.reset(e.width, e.height)
            self.view_inited = True
            self._pending_init_view = False

        self.redraw()

    # ---------------- 核心逻辑 ----------------
    def _capture_state(self):
        return copy.deepcopy({
            'points': self.points,
            'curves': self.curves,
            'highlights': self.highlights,
        })

    def _state_changed(self, saved):
        if saved is None:
            return False
        if len(saved['points']) != len(self.points):
            return True
        if len(saved['curves']) != len(self.curves):
            return True
        if len(saved['highlights']) != len(self.highlights):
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
        self.highlights = state.get('highlights', [])
        self.reset_pending()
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

    def set_tool(self, key):
        if key == 'compass' and self.tool == 'compass' and self.compass_stage == 2:
            self._reset_compass()
        self.tool = key
        self.reset_pending()
        self.drag = None
        self._drag_saved = None
        self.pan_last = None

        active_key = 'line' if key == 'line_hl' else key
        for k, b in self.buttons.items():
            b.configure(bg='#2f5d9e' if k == active_key else '#33333f')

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
        w = self.canvas.winfo_width() or self.root.winfo_width() or int(980 * self.S)
        h = self.canvas.winfo_height() or self.root.winfo_height() or int(700 * self.S)
        self.view.reset(w, h)
        self.redraw()

    def reset_pending(self):
        self.pending = []
        self._reset_compass()
        self.highlight_stage = 0
        self.highlight_p1 = None
        self.highlight_p2 = None
        self.highlight_candidates = []
        self.highlight_hover_c = None
        self.highlight_hover_pos = None
        self.hover = None
        self.redraw()

    def clear_all(self):
        if not self.points and not self.curves and not self.highlights:
            return
        saved = self._capture_state()
        self.points = []
        self.curves = []
        self.highlights = []
        self.reset_pending()
        self.redraw()
        self._commit_undo(saved)

    def toggle_snap(self):
        self.snap_enabled = not self.snap_enabled
        self.snap_btn.configure(bg='#2f5d9e' if self.snap_enabled else '#33333f')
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
        elif t == 'highlight':
            if self.highlight_stage == 0:
                hint = '点击起点'
            elif self.highlight_stage == 1:
                hint = '点击终点'
            else:
                hint = '多条曲线经过这两点，请点击你要高亮的那一条'
        else:
            hint = HINTS[t]
        self.status.configure(text='{}　|　{}'.format(NAMES[t], hint))

    # ---------------- 查找 ----------------
    def nearest_point(self, sx, sy, r=None):
        if r is None:
            r = self.hit_point
        best, bd = None, r * r
        for p in self.points:
            if not p.valid:
                continue
            px, py = self.view.world_to_screen(p.x, p.y)
            d = (px - sx) ** 2 + (py - sy) ** 2
            if d < bd:
                best, bd = p, d
        return best

    def nearest_curve(self, sx, sy, r=None):
        if r is None:
            r = self.hit_curve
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

    # ---------------- 吸附 ----------------
    def get_snap_target(self, sx, sy):
        if not self.snap_enabled or self.shift_pressed:
            return sx, sy, None
        v = self.view

        p = self.nearest_point(sx, sy, self.snap_point)
        if p is not None:
            px, py = v.world_to_screen(p.x, p.y)
            return px, py, ('point', p)

        wx, wy = v.screen_to_world(sx, sy)
        thr_world = self.snap_curve / v.scale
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

        if self.tool == 'highlight' and self.highlight_stage == 2:
            wx, wy = self.view.screen_to_world(e.x, e.y)
            self.highlight_hover_pos = (wx, wy)
            best_c = None
            best_d = 15.0 * self.S / self.view.scale
            for c in self.highlight_candidates:
                d = c.dist(wx, wy)
                if d < best_d:
                    best_d = d
                    best_c = c
            if self.highlight_hover_c != best_c:
                self.highlight_hover_c = best_c
            self.redraw()

        if self.snap_enabled and not self.shift_pressed:
            sx, sy, info = self.get_snap_target(e.x, e.y)
        else:
            sx, sy, info = e.x, e.y, None

        new_hover = (sx, sy, info)
        if self.hover is None:
            self.hover = new_hover
            self.redraw()
            return
        if (abs(self.hover[0] - sx) > 1 or
                abs(self.hover[1] - sy) > 1 or
                self.hover[2] != info):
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

        elif t in ('line', 'line_hl'):
            p = self.get_or_create_point_at(sx, sy)
            if self.pending and self.pending[0] is p:
                self.redraw()
                return
            self.pending.append(p)
            if len(self.pending) == 2:
                a, b = self.pending
                new_line = Line(a, b)
                self.curves.append(new_line)
                if t == 'line_hl':
                    self.highlights.append(HighlightSegment(new_line, a, b))
                self.pending = []

        elif t == 'compass':
            self.click_compass(sx, sy)

        elif t == 'highlight':
            self._handle_highlight_click(sx, sy)

        elif t == 'erase':
            self.erase_at(sx, sy)

        self.redraw()
        self._commit_undo(saved)

    def _handle_highlight_click(self, sx, sy):
        if self.highlight_stage == 0:
            p = self.nearest_point(sx, sy)
            if p is not None:
                self.highlight_p1 = p
                self.pending = [p]
                self.highlight_stage = 1

        elif self.highlight_stage == 1:
            p = self.nearest_point(sx, sy)
            if p is not None and p is not self.highlight_p1:
                self.highlight_p2 = p
                self.pending = [self.highlight_p1, p]
                cands = []

                px1, py1 = self.view.world_to_screen(
                    self.highlight_p1.x, self.highlight_p1.y)
                px2, py2 = self.view.world_to_screen(p.x, p.y)
                tol_px = 3.0 * self.S

                for c in self.curves:
                    if not c.valid:
                        continue

                    def pt_curve_dist_screen(ptx, pty, curve):
                        wx, wy = self.view.screen_to_world(ptx, pty)
                        return curve.dist(wx, wy) * self.view.scale

                    d1 = pt_curve_dist_screen(px1, py1, c)
                    d2 = pt_curve_dist_screen(px2, py2, c)

                    if d1 < tol_px and d2 < tol_px:
                        cands.append(c)

                self.highlight_candidates = cands
                if len(cands) == 0:
                    self.pending = [p]
                    self.highlight_p2 = None
                    self.highlight_stage = 1
                    self.status.configure(
                        text='高亮　|　未找到同时经过这两点的曲线，请重新选择终点')
                elif len(cands) == 1:
                    self._commit_highlight(cands[0], None)
                else:
                    self.highlight_stage = 2
                    self.update_status()

        elif self.highlight_stage == 2:
            wx, wy = self.view.screen_to_world(sx, sy)
            best_c = None
            best_d = 20.0 * self.S / self.view.scale
            for c in self.highlight_candidates:
                d = c.dist(wx, wy)
                if d < best_d:
                    best_d = d
                    best_c = c
            if best_c:
                self._commit_highlight(best_c, (wx, wy))
            else:
                self.reset_pending()
                self.status.configure(text='高亮　|　已取消选择')

    def _commit_highlight(self, curve, via_pt):
        p1 = self.highlight_p1
        p2 = self.highlight_p2
        clockwise = None

        if isinstance(curve, Circle):
            cx, cy = curve.c.x, curve.c.y
            ta1 = -math.degrees(math.atan2(p1.y - cy, p1.x - cx))
            ta2 = -math.degrees(math.atan2(p2.y - cy, p2.x - cx))
            if via_pt is not None:
                wx, wy = via_pt
                tap = -math.degrees(math.atan2(wy - cy, wx - cx))
                extent_cw = (ta2 - ta1) % 360
                diff = (tap - ta1) % 360
                clockwise = (diff <= extent_cw)
            else:
                extent_cw = (ta2 - ta1) % 360
                clockwise = (extent_cw <= 180)

        self.highlights.append(HighlightSegment(curve, p1, p2, clockwise))
        self.reset_pending()

    def click_compass(self, sx, sy):
        if self.compass_stage == 2:
            if self.compass_r is None or self.compass_r < 1e-9:
                return
            center = self.get_or_create_point_at(sx, sy)
            a = self.compass_point_a
            b = self.compass_point_b

            if a is None and b is None:
                self.curves.append(Circle(center, r_fixed=self.compass_r))
            else:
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

        wx, wy = self.view.screen_to_world(sx, sy)
        thr = self.hit_curve / self.view.scale
        best_hl = None
        best_d = thr
        for hl in self.highlights:
            if not hl.valid:
                continue
            d = hl.curve.dist(wx, wy)
            if d < best_d:
                best_d = d
                best_hl = hl
        if best_hl is not None:
            self.highlights.remove(best_hl)
            self.pending = []
            return

        best_c = None
        best_d = thr
        for c in self.curves:
            if not c.valid:
                continue
            d = c.dist(wx, wy)
            if d < best_d:
                best_d = d
                best_c = c
        if best_c is not None:
            self.curves.remove(best_c)
            self.pending = []
            self.cleanup()

    # ---------------- 清理与更新 ----------------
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

        cs = set(self.curves)
        ps = set(self.points)
        self.highlights = [
            h for h in self.highlights
            if h.curve in cs and h.p1 in ps and h.p2 in ps
        ]

    @staticmethod
    def _curve_ok(c, ps):
        if isinstance(c, Line):
            return c.a in ps and c.b in ps
        return c.c in ps and all(d in ps for d in c.deps)

    def _curve_points_valid(self, c):
        if isinstance(c, Line):
            return c.a.valid and c.b.valid
        return c.c.valid and all(d.valid for d in c.deps)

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
            if not self._curve_ok(c1, ps) or not self._curve_points_valid(c1):
                continue
            for j in range(i + 1, n):
                c2 = self.curves[j]
                if not self._curve_ok(c2, ps) or not self._curve_points_valid(c2):
                    continue
                pts = curve_intersect(c1, c2)
                for idx, (x, y) in enumerate(pts):
                    key = (id(c1), id(c2), idx)
                    if key in existing:
                        continue
                    dup = False
                    for p in self.points:
                        if (p.valid and abs(p.x - x) < 1e-6
                                and abs(p.y - y) < 1e-6):
                            dup = True
                            break
                    if dup:
                        continue
                    new_points.append(Point(x, y, 'isect', (c1, c2, idx)))
                    existing.add(key)
        if new_points:
            self.points.extend(new_points)

    def update_point_on_curve(self, p):
        c, param = p.data
        if isinstance(c, Line):
            p.x = c.a.x + param * (c.b.x - c.a.x)
            p.y = c.a.y + param * (c.b.y - c.a.y)
        else:
            rad = c.radius()
            p.x = c.c.x + rad * math.cos(param)
            p.y = c.c.y + rad * math.sin(param)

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

            tol_world = 1.0 / max(self.view.scale, 1e-9)
            for hl in self.highlights:
                nv = hl.curve.valid and hl.p1.valid and hl.p2.valid
                if nv:
                    if (hl.curve.dist(hl.p1.x, hl.p1.y) > tol_world
                            or hl.curve.dist(hl.p2.x, hl.p2.y) > tol_world):
                        nv = False
                if hl.valid != nv:
                    hl.valid = nv
                    changed = True

            if not changed:
                break

    # ---------------- 绘制 ----------------
    def _draw_highlight(self, cv, hl, v, color, width, dash=None):
        if not hl.valid:
            return

        if isinstance(hl.curve, Line):
            sx1, sy1 = v.world_to_screen(hl.p1.x, hl.p1.y)
            sx2, sy2 = v.world_to_screen(hl.p2.x, hl.p2.y)
            kw = {'dash': dash} if dash else {}
            cv.create_line(sx1, sy1, sx2, sy2, fill=color, width=width,
                           capstyle='round', **kw)

        elif isinstance(hl.curve, Circle):
            cx, cy = v.world_to_screen(hl.curve.c.x, hl.curve.c.y)
            sr = hl.curve.radius() * v.scale
            if sr < 0.4 * self.S:
                return
            cxw, cyw = hl.curve.c.x, hl.curve.c.y
            ta1 = -math.degrees(math.atan2(hl.p1.y - cyw, hl.p1.x - cxw))
            ta2 = -math.degrees(math.atan2(hl.p2.y - cyw, hl.p2.x - cxw))

            if hl.clockwise is None:
                extent_cw = (ta2 - ta1) % 360
                hl.clockwise = (extent_cw <= 180)

            if hl.clockwise:
                start = ta1
                extent = (ta2 - ta1) % 360
            else:
                start = ta2
                extent = (ta1 - ta2) % 360

            start = start % 360
            kw = {'dash': dash} if dash else {}
            cv.create_arc(cx - sr, cy - sr, cx + sr, cy + sr,
                          start=start, extent=extent, style=tk.ARC,
                          outline=color, width=width, **kw)

    def redraw(self):
        self.update_derived()
        cv = self.canvas
        cv.delete('all')
        v = self.view
        S = self.S

        # 1. 基础曲线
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
                k = LINE_EXTEND_PX * S
                cv.create_line(sx1 - dx / L * k, sy1 - dy / L * k,
                               sx1 + dx / L * k, sy1 + dy / L * k,
                               fill=FG_CURVE, width=self.line_width)
            else:
                sr = cur.radius() * v.scale
                if sr < 0.4 * S or sr > 1e5 * S:
                    continue
                cx, cy = v.world_to_screen(cur.c.x, cur.c.y)
                cv.create_oval(cx - sr, cy - sr, cx + sr, cy + sr,
                               outline=FG_CURVE, width=self.line_width)

        # 2. 已保存高亮段
        for hl in self.highlights:
            self._draw_highlight(cv, hl, v, C_HIGHLIGHT, self.highlight_width)

        # 3. 高亮预览
        if (self.tool == 'highlight' and self.highlight_stage == 2
                and self.highlight_hover_c is not None):
            c = self.highlight_hover_c
            wx, wy = self.highlight_hover_pos
            p1 = self.highlight_p1
            p2 = self.highlight_p2
            clockwise = None
            if isinstance(c, Circle):
                cx, cy = c.c.x, c.c.y
                ta1 = -math.degrees(math.atan2(p1.y - cy, p1.x - cx))
                ta2 = -math.degrees(math.atan2(p2.y - cy, p2.x - cx))
                tap = -math.degrees(math.atan2(wy - cy, wx - cx))
                extent_cw = (ta2 - ta1) % 360
                diff = (tap - ta1) % 360
                clockwise = (diff <= extent_cw)
            preview_hl = HighlightSegment(c, p1, p2, clockwise)
            self._draw_highlight(cv, preview_hl, v, C_HIGHLIGHT,
                                 self.highlight_width, dash=self.dash(4, 4))

        # 4. 待选点红圈
        for obj in self.pending:
            if isinstance(obj, Point) and obj.valid:
                sx, sy = v.world_to_screen(obj.x, obj.y)
                r = 8 * S
                cv.create_oval(sx - r, sy - r, sx + r, sy + r,
                               outline=C_PENDING, width=self.pending_width)

        # 5. 圆规量取反馈
        if (self.tool == 'compass' and self.compass_stage == 1
                and self.compass_start is not None):
            ax, ay = v.world_to_screen(self.compass_start[0],
                                       self.compass_start[1])
            r = 5 * S
            cv.create_oval(ax - r, ay - r, ax + r, ay + r,
                           outline=C_COMPASS, width=max(1.0, 1.5 * S))
            if self.hover is not None:
                hx, hy = self.hover[0], self.hover[1]
                cv.create_line(ax, ay, hx, hy, fill=C_COMPASS,
                               dash=self.dash(4, 3), width=max(1.0, 1.0 * S))

        # 6. 圆规锁定预览
        if (self.tool == 'compass' and self.compass_stage == 2
                and self.hover is not None and self.compass_r is not None):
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
            if 0.4 * S < sr < 1e5 * S:
                cv.create_oval(hx - sr, hy - sr, hx + sr, hy + sr,
                               outline=C_COMPASS, dash=self.dash(3, 4),
                               width=max(1.0, 1.0 * S))

        # 7. 点
        for p in self.points:
            if not p.valid:
                continue
            sx, sy = v.world_to_screen(p.x, p.y)
            r = self.point_radius
            color = C_FREE if p.kind == 'free' else C_ISECT
            cv.create_oval(sx - r, sy - r, sx + r, sy + r,
                           fill=color, outline='')

        # 8. 吸附指示器
        if self.hover is not None and self.hover[2] is not None:
            hx, hy, info = self.hover
            kind = info[0]
            if kind == 'point':
                r12 = 12 * S
                r15 = 15 * S
                r5 = 5 * S
                cv.create_oval(hx - r12, hy - r12, hx + r12, hy + r12,
                               outline=C_SNAP_PT, width=max(1.0, 2.5 * S))
                w = max(1.0, 2.0 * S)
                cv.create_line(hx - r15, hy, hx - r5, hy,
                               fill=C_SNAP_PT, width=w)
                cv.create_line(hx + r5, hy, hx + r15, hy,
                               fill=C_SNAP_PT, width=w)
                cv.create_line(hx, hy - r15, hx, hy - r5,
                               fill=C_SNAP_PT, width=w)
                cv.create_line(hx, hy + r5, hx, hy + r15,
                               fill=C_SNAP_PT, width=w)
            elif kind == 'on_curve':
                r6 = 6 * S
                r2 = 2 * S
                cv.create_rectangle(hx - r6, hy - r6, hx + r6, hy + r6,
                                    outline=C_SNAP_CV, width=max(1.0, 2.0 * S))
                cv.create_oval(hx - r2, hy - r2, hx + r2, hy + r2,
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
    App(root)
    root.mainloop()


if __name__ == '__main__':
    main()