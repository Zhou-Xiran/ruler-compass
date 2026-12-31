#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
尺规作图（Unix/Linux 版：缩放 / 平移 / 分级吸附 / 圆规量取 / 交点自动 / 撤销重做 / 线段高亮 / 相对分辨率自适应 / 打开保存导出 / 拖动自由半径圆周改半径 / 稳定交点 / 直线视口裁剪 / 大圆可见弧 / 全屏背景覆盖防残留）
"""

import tkinter as tk
from tkinter import filedialog, messagebox
import math
import copy
import os
import json
import subprocess
import shutil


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
    scale = max(A * max(r * r, 1.0), 1.0)
    tol = 1e-10 * scale
    if disc < -tol:
        return []
    if disc <= tol:
        t = -B / (2 * A)
        return [(p1[0] + t * dx, p1[1] + t * dy)]
    s = math.sqrt(disc)
    t1 = (-B - s) / (2 * A)
    t2 = (-B + s) / (2 * A)
    return [(p1[0] + t1 * dx, p1[1] + t1 * dy),
            (p1[0] + t2 * dx, p1[1] + t2 * dy)]


def circle_circle(c1, r1, c2, r2):
    dx, dy = c2[0] - c1[0], c2[1] - c1[1]
    d2 = dx * dx + dy * dy
    d = math.sqrt(d2)
    if d < 1e-12:
        return []
    eps = 1e-10 * max(r1, r2, d, 1.0)
    if d > r1 + r2 + eps:
        return []
    if d < abs(r1 - r2) - eps:
        return []
    a = (r1 * r1 - r2 * r2 + d2) / (2 * d)
    h2 = r1 * r1 - a * a
    h_thr2 = 1e-12 * max(r1 * r1, 1.0)
    xm = c1[0] + a * dx / d
    ym = c1[1] + a * dy / d
    if h2 <= h_thr2:
        return [(xm, ym)]
    h = math.sqrt(h2)
    return [(xm - h * dy / d, ym + h * dx / d),
            (xm + h * dy / d, ym - h * dx / d)]


def clip_line_rect(x1, y1, x2, y2, xmin, ymin, xmax, ymax):
    dx = x2 - x1
    dy = y2 - y1
    if abs(dx) < 1e-12 and abs(dy) < 1e-12:
        return None
    t0, t1 = 0.0, 1.0
    p = [-dx, dx, -dy, dy]
    q = [x1 - xmin, xmax - x1, y1 - ymin, ymax - y1]
    for pi, qi in zip(p, q):
        if abs(pi) < 1e-12:
            if qi < 0:
                return None
        else:
            t = qi / pi
            if pi < 0:
                if t > t1:
                    return None
                if t > t0:
                    t0 = t
            else:
                if t < t0:
                    return None
                if t < t1:
                    t1 = t
    if t0 > t1:
        return None
    return (x1 + t0 * dx, y1 + t0 * dy,
            x1 + t1 * dx, y1 + t1 * dy)


def clip_infinite_line_rect(x1, y1, x2, y2, xmin, ymin, xmax, ymax):
    dx = x2 - x1
    dy = y2 - y1
    if abs(dx) < 1e-12 and abs(dy) < 1e-12:
        return None
    t0 = -math.inf
    t1 = math.inf
    p = [-dx, dx, -dy, dy]
    q = [x1 - xmin, xmax - x1, y1 - ymin, ymax - y1]
    for pi, qi in zip(p, q):
        if abs(pi) < 1e-12:
            if qi < 0:
                return None
        else:
            t = qi / pi
            if pi < 0:
                if t > t0:
                    t0 = t
            else:
                if t < t1:
                    t1 = t
    if t0 > t1:
        return None
    return (x1 + t0 * dx, y1 + t0 * dy,
            x1 + t1 * dx, y1 + t1 * dy)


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

    def radius_is_free(self):
        return self.r_fixed is not None and not self.deps

    def set_radius(self, r):
        if not self.radius_is_free():
            return
        self.r_fixed = float(r)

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
# 三、窗口最大化、系统文件对话框、视图
# ======================================================================

def maximize_window(root):
    root.update_idletasks()
    sw = max(1, root.winfo_screenwidth())
    sh = max(1, root.winfo_screenheight())

    w = min(sw, max(800, int(sw * 0.85)))
    h = min(sh, max(560, int(sh * 0.85)))
    x = max(0, (sw - w) // 2)
    y = max(0, (sh - h) // 2)
    root.geometry(f'{w}x{h}+{x}+{y}')
    root.update_idletasks()

    def _try_zoom():
        try:
            root.attributes('-zoomed', True)
        except Exception:
            pass

    def _verify():
        try:
            root.update_idletasks()
            cw = root.winfo_width()
            ch = root.winfo_height()
            if cw < sw * 0.9 or ch < sh * 0.85:
                root.geometry(f'{sw}x{sh}+0+0')
        except Exception:
            pass

    root.after(50, _try_zoom)
    root.after(200, _verify)


def _dialog_tool():
    de = os.environ.get('XDG_CURRENT_DESKTOP', '').upper()
    is_kde = 'KDE' in de or 'PLASMA' in de
    if is_kde:
        if shutil.which('kdialog'):
            return 'kdialog'
        if shutil.which('zenity'):
            return 'zenity'
    else:
        if shutil.which('zenity'):
            return 'zenity'
        if shutil.which('kdialog'):
            return 'kdialog'
    return None


def _kdialog_filter(filetypes):
    return '|'.join(f'{label} ({pat}) {pat}' for label, pat in filetypes)


def pick_open_file(title, filetypes, initialfile=None):
    if initialfile:
        start = os.path.dirname(os.path.abspath(os.path.expanduser(initialfile)))
    else:
        start = os.getcwd()
    if not os.path.isdir(start):
        start = os.getcwd()

    tool = _dialog_tool()
    if tool == 'zenity':
        cmd = ['zenity', '--file-selection', f'--title={title}',
               '--modal', f'--filename={start}/']
        for label, pat in filetypes:
            cmd.append(f'--file-filter={label} ({pat}) | {pat}')
        r = subprocess.run(cmd, capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None

    if tool == 'kdialog':
        r = subprocess.run(
            ['kdialog', '--getopenfilename', start,
             _kdialog_filter(filetypes), '--title', title],
            capture_output=True, text=True
        )
        return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None

    return filedialog.askopenfilename(title=title, filetypes=filetypes) or None


def pick_save_file(title, default_ext, filetypes, initialfile=None):
    if initialfile:
        start_dir = os.path.dirname(os.path.abspath(os.path.expanduser(initialfile)))
        default_name = os.path.basename(initialfile)
    else:
        start_dir = os.getcwd()
        default_name = f'未命名{default_ext}'
    if not os.path.isdir(start_dir):
        start_dir = os.getcwd()

    tool = _dialog_tool()
    p = None

    if tool == 'zenity':
        cmd = ['zenity', '--file-selection', '--save', '--confirm-overwrite',
               f'--title={title}',
               f'--filename={os.path.join(start_dir, default_name)}', '--modal']
        for label, pat in filetypes:
            cmd.append(f'--file-filter={label} ({pat}) | {pat}')
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode == 0:
            p = r.stdout.strip()

    elif tool == 'kdialog':
        r = subprocess.run(
            ['kdialog', '--getsavefilename',
             os.path.join(start_dir, default_name),
             _kdialog_filter(filetypes), '--title', title],
            capture_output=True, text=True
        )
        if r.returncode == 0:
            p = r.stdout.strip()

    else:
        p = filedialog.asksaveasfilename(
            title=title, defaultextension=default_ext,
            filetypes=filetypes, initialfile=default_name
        )

    if p and default_ext and not os.path.splitext(p)[1]:
        p += default_ext
    return p or None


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
# 四、界面与常量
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
    'move': '拖动自由点，或拖动自由半径圆周改变半径（同半径自由圆联动）',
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
C_MOVE_TARGET = '#ffca28'

POINT_RADIUS_PX = 4.5
HIT_POINT_PX    = 12.0
HIT_CURVE_PX    = 8.0
SNAP_POINT_PX   = 18.0
SNAP_CURVE_PX   = 8.0
MAX_UNDO        = 50


class App:
    def __init__(self, root):
        self.root = root
        root.title('尺规作图')
        root.configure(bg=BG)

        self._padded_widgets = []
        self._last_screen_size = (0, 0)
        self._pending_init_view = True
        self.current_file = None
        self._redraw_after_id = None
        self._in_redraw = False

        self.S = 1.0
        self.apply_scale(self._calc_scale())

        self.points = []
        self.curves = []
        self.highlights = []

        self.tool = 'point'
        self.pending = []
        self.drag = None
        self.drag_circle_targets = []
        self.drag_circle_center = None
        self._drag_saved = None
        self.pan_last = None
        self.hover = None

        self.move_hover_point = None
        self.move_hover_circle = None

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
        root.bind_all('<Control-o>', lambda e: self.action_open())
        root.bind_all('<Control-s>', lambda e: self.action_save())
        root.bind_all('<Control-e>', lambda e: self.action_export())

    def _canvas_size(self):
        cv = self.canvas
        W = cv.winfo_width()
        H = cv.winfo_height()
        if W <= 1:
            W = self.root.winfo_width()
        if H <= 1:
            H = self.root.winfo_height()
        if W <= 1:
            W = int(980 * self.S)
        if H <= 1:
            H = int(700 * self.S)
        return W, H

    def request_redraw(self):
        if self._redraw_after_id is None:
            self._redraw_after_id = self.root.after_idle(self._do_redraw)

    def cancel_pending_redraw(self):
        if self._redraw_after_id is not None:
            try:
                self.root.after_cancel(self._redraw_after_id)
            except Exception:
                pass
            self._redraw_after_id = None

    def _do_redraw(self):
        self._redraw_after_id = None
        if not self._in_redraw:
            self.redraw()

    def _after_start(self):
        maximize_window(self.root)
        self.root.after(260, self._init_view_after_max)

    def _init_view_after_max(self):
        self.root.update_idletasks()
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        if w > 10 and h > 10:
            self.view.reset(w, h)
            self.view_inited = True
            self._pending_init_view = False
            self.redraw()

    def update_title(self):
        if self.current_file:
            self.root.title(f'尺规作图 - {os.path.basename(self.current_file)}')
        else:
            self.root.title('尺规作图')

    # ---------------- 相对分辨率缩放 ----------------
    def _calc_scale(self):
        sw = max(1, self.root.winfo_screenwidth())
        sh = max(1, self.root.winfo_screenheight())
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
        self.buttons['line'].bind(
            '<Button-3>',
            lambda e: self.line_menu.tk_popup(e.x_root, e.y_root)
        )

        self.snap_btn = tk.Button(tb, text='吸附', width=6, relief='flat',
                                  bg='#2f5d9e', fg='#e0e0e8',
                                  activebackground='#4a4a60',
                                  command=self.toggle_snap)
        self._pack_padded(self.snap_btn, 'left', 6, 5)

        for text, cmd in [('打开', self.action_open),
                          ('保存', self.action_save),
                          ('导出', self.action_export)]:
            b = tk.Button(tb, text=text, width=5, relief='flat',
                          bg='#33333f', fg='#e0e0e8',
                          activebackground='#4a4a60',
                          command=cmd)
            self._pack_padded(b, 'left', 2, 5)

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
        if self._in_redraw:
            self.request_redraw()
            return

        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        if (sw, sh) != self._last_screen_size:
            self._last_screen_size = (sw, sh)
            new_S = self._calc_scale()
            if abs(new_S - self.S) > 1e-3:
                self.apply_scale(new_S)
            self.root.after(10, lambda: maximize_window(self.root))

        if (self._pending_init_view and e.width > 20 and e.height > 20):
            self.view.reset(e.width, e.height)
            self.view_inited = True
            self._pending_init_view = False

        self.redraw()

    # ---------------- 打开 / 保存 / 导出 ----------------
    def serialize_project(self):
        self.update_derived()
        p_idx = {id(p): i for i, p in enumerate(self.points)}
        c_idx = {id(c): i for i, c in enumerate(self.curves)}

        data = {
            "version": 1,
            "view": {
                "scale": self.view.scale,
                "offset_x": self.view.offset_x,
                "offset_y": self.view.offset_y,
            },
            "points": [],
            "curves": [],
            "highlights": [],
        }

        for p in self.points:
            item = {"kind": p.kind, "x": p.x, "y": p.y}
            if p.kind == 'isect' and p.data:
                c1, c2, idx = p.data
                if id(c1) in c_idx and id(c2) in c_idx:
                    item["c1"] = c_idx[id(c1)]
                    item["c2"] = c_idx[id(c2)]
                    item["idx"] = idx
            elif p.kind == 'on_curve' and p.data:
                c, param = p.data
                if id(c) in c_idx:
                    item["curve"] = c_idx[id(c)]
                    item["param"] = param
            data["points"].append(item)

        for c in self.curves:
            if isinstance(c, Line):
                data["curves"].append({
                    "type": "line",
                    "a": p_idx.get(id(c.a)),
                    "b": p_idx.get(id(c.b)),
                })
            elif isinstance(c, Circle):
                data["curves"].append({
                    "type": "circle",
                    "c": p_idx.get(id(c.c)),
                    "r_fixed": c.r_fixed,
                    "r_pt_a": p_idx.get(id(c.r_pt_a)) if c.r_pt_a is not None else None,
                    "r_a_xy": list(c.r_a_xy) if c.r_a_xy is not None else None,
                    "r_pt_b": p_idx.get(id(c.r_pt_b)) if c.r_pt_b is not None else None,
                    "r_b_xy": list(c.r_b_xy) if c.r_b_xy is not None else None,
                })

        for hl in self.highlights:
            ci = c_idx.get(id(hl.curve))
            p1i = p_idx.get(id(hl.p1))
            p2i = p_idx.get(id(hl.p2))
            if ci is not None and p1i is not None and p2i is not None:
                data["highlights"].append({
                    "curve": ci,
                    "p1": p1i,
                    "p2": p2i,
                    "clockwise": hl.clockwise,
                })
        return data

    def load_project_data(self, data):
        pts_data = data.get("points", [])
        cur_data = data.get("curves", [])
        hl_data = data.get("highlights", [])

        new_points = []
        for pd in pts_data:
            kind = pd.get("kind", "free")
            p = Point(pd.get("x", 0.0), pd.get("y", 0.0), kind=kind, data=None)
            new_points.append(p)

        new_curves = []
        for cd in cur_data:
            t = cd.get("type")
            if t == "line":
                ai = cd.get("a")
                bi = cd.get("b")
                if (ai is None or bi is None or
                        not (0 <= ai < len(new_points)) or
                        not (0 <= bi < len(new_points))):
                    raise ValueError("直线端点索引无效")
                new_curves.append(Line(new_points[ai], new_points[bi]))
            elif t == "circle":
                ci = cd.get("c")
                if ci is None or not (0 <= ci < len(new_points)):
                    raise ValueError("圆心索引无效")
                r_pt_a = None
                if cd.get("r_pt_a") is not None:
                    ia = cd["r_pt_a"]
                    if not (0 <= ia < len(new_points)):
                        raise ValueError("圆半径点 A 索引无效")
                    r_pt_a = new_points[ia]
                r_pt_b = None
                if cd.get("r_pt_b") is not None:
                    ib = cd["r_pt_b"]
                    if not (0 <= ib < len(new_points)):
                        raise ValueError("圆半径点 B 索引无效")
                    r_pt_b = new_points[ib]
                r_a_xy = tuple(cd["r_a_xy"]) if cd.get("r_a_xy") is not None else None
                r_b_xy = tuple(cd["r_b_xy"]) if cd.get("r_b_xy") is not None else None
                new_curves.append(Circle(
                    new_points[ci],
                    r_fixed=cd.get("r_fixed"),
                    r_pt_a=r_pt_a,
                    r_a_xy=r_a_xy,
                    r_pt_b=r_pt_b,
                    r_b_xy=r_b_xy,
                ))
            else:
                raise ValueError("未知曲线类型")

        for i, pd in enumerate(pts_data):
            p = new_points[i]
            if p.kind == 'isect':
                c1i = pd.get("c1")
                c2i = pd.get("c2")
                idx = pd.get("idx", 0)
                if (c1i is not None and c2i is not None and
                        0 <= c1i < len(new_curves) and
                        0 <= c2i < len(new_curves)):
                    p.data = (new_curves[c1i], new_curves[c2i], idx)
                else:
                    p.kind = 'free'
                    p.data = None
            elif p.kind == 'on_curve':
                ci = pd.get("curve")
                param = pd.get("param", 0.0)
                if ci is not None and 0 <= ci < len(new_curves):
                    p.data = (new_curves[ci], param)
                else:
                    p.kind = 'free'
                    p.data = None

        new_highlights = []
        for hd in hl_data:
            ci = hd.get("curve")
            p1i = hd.get("p1")
            p2i = hd.get("p2")
            if (ci is not None and p1i is not None and p2i is not None and
                    0 <= ci < len(new_curves) and
                    0 <= p1i < len(new_points) and
                    0 <= p2i < len(new_points)):
                new_highlights.append(HighlightSegment(
                    new_curves[ci],
                    new_points[p1i],
                    new_points[p2i],
                    hd.get("clockwise"),
                ))

        self.points = new_points
        self.curves = new_curves
        self.highlights = new_highlights

        self.pending = []
        self._reset_compass()
        self.highlight_stage = 0
        self.highlight_p1 = None
        self.highlight_p2 = None
        self.highlight_candidates = []
        self.highlight_hover_c = None
        self.highlight_hover_pos = None
        self.hover = None
        self.drag = None
        self.drag_circle_targets = []
        self.drag_circle_center = None
        self.move_hover_point = None
        self.move_hover_circle = None
        self._drag_saved = None

        self.undo_stack.clear()
        self.redo_stack.clear()

        vd = data.get("view")
        if isinstance(vd, dict):
            try:
                sc = float(vd.get("scale", self.view.scale))
                self.view.scale = max(self.view.min_scale, min(self.view.max_scale, sc))
                self.view.offset_x = float(vd.get("offset_x", self.view.offset_x))
                self.view.offset_y = float(vd.get("offset_y", self.view.offset_y))
            except Exception:
                pass

        self.view_inited = True
        self._pending_init_view = False
        self.cleanup()
        self.redraw()

    def action_open(self):
        init = self.current_file or os.path.join(os.path.expanduser('~'), '未命名.json')
        path = pick_open_file(
            "打开项目",
            [("尺规作图项目", "*.json"), ("所有文件", "*")],
            init
        )
        if not path:
            return
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            self.load_project_data(data)
            self.current_file = path
            self.update_title()
        except Exception as e:
            messagebox.showerror("打开失败", f"无法打开文件：\n{e}")

    def action_save(self):
        init = self.current_file or os.path.join(os.path.expanduser('~'), '未命名.json')
        path = pick_save_file(
            "保存项目", ".json",
            [("尺规作图项目", "*.json"), ("所有文件", "*")],
            init
        )
        if not path:
            return
        try:
            data = self.serialize_project()
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            self.current_file = path
            self.update_title()
        except Exception as e:
            messagebox.showerror("保存失败", f"无法保存文件：\n{e}")

    def action_export(self):
        if self.current_file:
            init = os.path.splitext(self.current_file)[0] + '.svg'
        else:
            init = os.path.join(os.path.expanduser('~'), '作图.svg')
        path = pick_save_file(
            "导出 SVG", ".svg",
            [("SVG 矢量图", "*.svg")],
            init
        )
        if not path:
            return
        try:
            self.export_svg(path)
        except Exception as e:
            messagebox.showerror("导出失败", f"无法导出文件：\n{e}")

    def export_svg(self, path):
        self.update_derived()
        W, H = self._canvas_size()

        v = self.view
        lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
            f'<rect width="100%" height="100%" fill="{BG}"/>',
        ]

        for cur in self.curves:
            if not cur.valid:
                continue
            if isinstance(cur, Line):
                sx1, sy1 = v.world_to_screen(cur.a.x, cur.a.y)
                sx2, sy2 = v.world_to_screen(cur.b.x, cur.b.y)
                clip = clip_infinite_line_rect(sx1, sy1, sx2, sy2, 0, 0, W, H)
                if clip is None:
                    continue
                x1, y1, x2, y2 = clip
                lines.append(
                    f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
                    f'stroke="{FG_CURVE}" stroke-width="{self.line_width:.3f}"/>'
                )
            else:
                sr = cur.radius() * v.scale
                if sr < 0.4 * self.S or sr > 1e6 * self.S:
                    continue
                cx, cy = v.world_to_screen(cur.c.x, cur.c.y)
                lines.append(
                    f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{sr:.2f}" '
                    f'fill="none" stroke="{FG_CURVE}" stroke-width="{self.line_width:.3f}"/>'
                )

        for hl in self.highlights:
            if not hl.valid or not hl.curve.valid or not hl.p1.valid or not hl.p2.valid:
                continue
            if isinstance(hl.curve, Line):
                sx1, sy1 = v.world_to_screen(hl.p1.x, hl.p1.y)
                sx2, sy2 = v.world_to_screen(hl.p2.x, hl.p2.y)
                clip = clip_line_rect(sx1, sy1, sx2, sy2, 0, 0, W, H)
                if clip is None:
                    continue
                x1, y1, x2, y2 = clip
                lines.append(
                    f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
                    f'stroke="{C_HIGHLIGHT}" stroke-width="{self.highlight_width:.3f}" '
                    f'stroke-linecap="round"/>'
                )
            else:
                sr = hl.curve.radius() * v.scale
                if sr < 0.4 * self.S:
                    continue
                p1x, p1y = v.world_to_screen(hl.p1.x, hl.p1.y)
                p2x, p2y = v.world_to_screen(hl.p2.x, hl.p2.y)
                cxw, cyw = hl.curve.c.x, hl.curve.c.y
                ta1 = -math.degrees(math.atan2(hl.p1.y - cyw, hl.p1.x - cxw))
                ta2 = -math.degrees(math.atan2(hl.p2.y - cyw, hl.p2.x - cxw))
                cw = hl.clockwise
                if cw is None:
                    cw = ((ta2 - ta1) % 360) <= 180
                if cw:
                    delta = (ta2 - ta1) % 360
                    sweep = 0
                else:
                    delta = (ta1 - ta2) % 360
                    sweep = 1
                large = 1 if delta > 180 else 0
                lines.append(
                    f'<path d="M {p1x:.2f} {p1y:.2f} A {sr:.2f} {sr:.2f} 0 {large} {sweep} {p2x:.2f} {p2y:.2f}" '
                    f'fill="none" stroke="{C_HIGHLIGHT}" stroke-width="{self.highlight_width:.3f}" '
                    f'stroke-linecap="round"/>'
                )

        for p in self.points:
            if not p.valid:
                continue
            sx, sy = v.world_to_screen(p.x, p.y)
            color = C_FREE if p.kind == 'free' else C_ISECT
            lines.append(
                f'<circle cx="{sx:.2f}" cy="{sy:.2f}" r="{self.point_radius:.2f}" '
                f'fill="{color}"/>'
            )

        lines.append('</svg>')
        with open(path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))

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
        for a, b in zip(saved['curves'], self.curves):
            if isinstance(a, Circle) and isinstance(b, Circle):
                if abs(a.radius() - b.radius()) > 1e-9:
                    return True
                if (a.r_fixed is None) != (b.r_fixed is None):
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
        self.cancel_pending_redraw()
        self.points = state['points']
        self.curves = state['curves']
        self.highlights = state.get('highlights', [])
        self.drag = None
        self._drag_saved = None
        self.reset_pending(redraw=False)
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
        self.drag_circle_targets = []
        self.drag_circle_center = None
        self._drag_saved = None
        self.pan_last = None

        active_key = 'line' if key == 'line_hl' else key
        for k, b in self.buttons.items():
            b.configure(bg='#2f5d9e' if k == active_key else '#33333f')

        if key == 'view':
            self.canvas.configure(cursor='fleur')
        elif key == 'move':
            self.canvas.configure(cursor='arrow')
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
        w, h = self._canvas_size()
        self.view.reset(w, h)
        self.redraw()

    def reset_pending(self, redraw=True):
        self.pending = []
        self._reset_compass()
        self.highlight_stage = 0
        self.highlight_p1 = None
        self.highlight_p2 = None
        self.highlight_candidates = []
        self.highlight_hover_c = None
        self.highlight_hover_pos = None
        self.hover = None
        self.drag_circle_targets = []
        self.drag_circle_center = None
        self.move_hover_point = None
        self.move_hover_circle = None
        if redraw:
            self.redraw()

    def clear_all(self):
        if not self.points and not self.curves and not self.highlights:
            return
        saved = self._capture_state()
        self.points = []
        self.curves = []
        self.highlights = []
        self.current_file = None
        self.update_title()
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
        elif t == 'move':
            if self.drag is not None:
                hint = '正在移动自由点'
            elif self.drag_circle_targets:
                hint = '正在拖动圆周调整半径（仅自由半径圆联动）'
            elif self.move_hover_point is not None:
                hint = '准备移动自由点'
            elif self.move_hover_circle is not None:
                hint = '准备拖动自由圆周调整半径（同半径自由圆联动）'
            else:
                hint = HINTS['move']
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

    def _find_move_target(self, sx, sy):
        p = self.nearest_point(sx, sy)
        if p is not None and p.kind == 'free':
            return ('point', p, [])

        wx, wy = self.view.screen_to_world(sx, sy)
        best_c = None
        best_d = (self.hit_curve * 1.25) / self.view.scale
        for cur in self.curves:
            if (isinstance(cur, Circle) and cur.valid
                    and cur.radius_is_free()):
                d = cur.dist(wx, wy)
                if d < best_d:
                    best_d = d
                    best_c = cur

        if best_c is not None:
            r0 = best_c.radius()
            tol = max(1e-6, abs(r0) * 1e-6)
            targets = [
                cur for cur in self.curves
                if (isinstance(cur, Circle) and cur.valid
                    and cur.radius_is_free()
                    and abs(cur.radius() - r0) <= tol)
            ]
            return ('circle', best_c, targets)

        return None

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
            target = self._find_move_target(e.x, e.y)
            if target is not None:
                kind, obj, targets = target
                self._drag_saved = self._capture_state()
                if kind == 'point':
                    self.drag = obj
                    self.move_hover_point = obj
                    self.move_hover_circle = None
                else:
                    self.drag_circle_targets = targets
                    self.drag_circle_center = obj.c
                    self.move_hover_point = None
                    self.move_hover_circle = obj
                self.update_status()
                self.redraw()
                return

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
            self.request_redraw()
            return

        if self.drag is not None:
            wx, wy = self.view.screen_to_world(e.x, e.y)
            self.drag.x = wx
            self.drag.y = wy
            self.request_redraw()
            return

        if self.drag_circle_targets and self.drag_circle_center is not None:
            wx, wy = self.view.screen_to_world(e.x, e.y)
            cx = self.drag_circle_center.x
            cy = self.drag_circle_center.y
            new_r = math.hypot(wx - cx, wy - cy)
            if new_r < 1e-6:
                new_r = 1e-6
            changed = False
            for cur in self.drag_circle_targets:
                if abs(cur.radius() - new_r) > 1e-9:
                    cur.set_radius(new_r)
                    changed = True
            if changed:
                self.request_redraw()

    def on_release(self, e):
        if (self.drag is not None or self.drag_circle_targets) and self._drag_saved is not None:
            self._commit_undo(self._drag_saved)
            self._drag_saved = None
        self.drag = None
        self.drag_circle_targets = []
        self.drag_circle_center = None
        if self.tool == 'view':
            self.pan_last = None
        if self.tool == 'move':
            self._update_move_hover(e.x, e.y)
            has_target = (self.move_hover_point is not None
                          or self.move_hover_circle is not None)
            self.canvas.configure(cursor='hand2' if has_target else 'arrow')
        self.update_status()
        self.redraw()

    def on_mb_press(self, e):
        self.pan_last = (e.x, e.y)
        self.canvas.configure(cursor='fleur')

    def on_mb_motion(self, e):
        if self.pan_last is not None:
            dx = e.x - self.pan_last[0]
            dy = e.y - self.pan_last[1]
            self.view.pan(dx, dy)
            self.pan_last = (e.x, e.y)
            self.request_redraw()

    def on_mb_release(self, e):
        self.pan_last = None
        if self.tool == 'view':
            self.canvas.configure(cursor='fleur')
        elif self.tool == 'move':
            self.canvas.configure(cursor='arrow')
        else:
            self.canvas.configure(cursor='crosshair')

    def on_wheel(self, e):
        factor = 1.12 if e.delta > 0 else 1 / 1.12
        self.view.zoom_at(e.x, e.y, factor)
        self.request_redraw()

    def on_wheel_linux(self, e, factor):
        self.view.zoom_at(e.x, e.y, factor)
        self.request_redraw()

    def _update_move_hover(self, sx, sy):
        target = self._find_move_target(sx, sy)
        changed = False
        if target is None:
            if self.move_hover_point is not None or self.move_hover_circle is not None:
                self.move_hover_point = None
                self.move_hover_circle = None
                changed = True
            return changed

        kind, obj, _targets = target
        if kind == 'point':
            if self.move_hover_point is not obj or self.move_hover_circle is not None:
                self.move_hover_point = obj
                self.move_hover_circle = None
                changed = True
        else:
            if self.move_hover_point is not None or self.move_hover_circle is not obj:
                self.move_hover_point = None
                self.move_hover_circle = obj
                changed = True
        return changed

    def on_hover(self, e):
        if self.tool == 'move':
            if self.drag is None and not self.drag_circle_targets:
                changed = self._update_move_hover(e.x, e.y)
                has_target = (self.move_hover_point is not None
                              or self.move_hover_circle is not None)
                self.canvas.configure(cursor='hand2' if has_target else 'arrow')
                if changed:
                    self.update_status()
                    self.request_redraw()
            else:
                self.canvas.configure(cursor='hand2')
            return

        if self.tool in ('erase', 'view'):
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
            self.request_redraw()

        if self.snap_enabled and not self.shift_pressed:
            sx, sy, info = self.get_snap_target(e.x, e.y)
        else:
            sx, sy, info = e.x, e.y, None

        new_hover = (sx, sy, info)
        if self.hover is None:
            self.hover = new_hover
            self.request_redraw()
            return
        if (abs(self.hover[0] - sx) > 1 or
                abs(self.hover[1] - sy) > 1 or
                self.hover[2] != info):
            self.hover = new_hover
            self.request_redraw()

    def on_leave(self, e):
        changed = False
        if self.hover is not None:
            self.hover = None
            changed = True
        if self.move_hover_point is not None or self.move_hover_circle is not None:
            self.move_hover_point = None
            self.move_hover_circle = None
            changed = True
        if changed:
            self.update_status()
            self.request_redraw()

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
                    wx1, wy1 = self.view.screen_to_world(px1, py1)
                    wx2, wy2 = self.view.screen_to_world(px2, py2)
                    d1 = c.dist(wx1, wy1) * self.view.scale
                    d2 = c.dist(wx2, wy2) * self.view.scale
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
                    if p.data and p.data[0] in cs and p.data[1] in cs:
                        new_points.append(p)
                elif p.kind == 'on_curve':
                    if p.data and p.data[0] in cs:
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
            if p.kind == 'isect' and p.data:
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
        if not p.data:
            return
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
                    if p.data:
                        c1, c2, idx = p.data
                        if c1.valid and c2.valid:
                            pts = curve_intersect(c1, c2)
                            if pts:
                                best = min(
                                    pts,
                                    key=lambda q: (q[0] - p.x) ** 2 + (q[1] - p.y) ** 2
                                )
                                nx, ny = best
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
                    if p.data:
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
    def _draw_circle_screen(self, cv, cx, cy, sr, color, width):
        min_r = max(0.5, 0.4 * self.S)
        if sr <= min_r:
            cv.create_oval(cx - min_r, cy - min_r,
                           cx + min_r, cy + min_r,
                           outline=color, width=width)
            return

        if sr <= 8000.0 * self.S:
            cv.create_oval(cx - sr, cy - sr,
                           cx + sr, cy + sr,
                           outline=color, width=width)
            return

        W, H = self._canvas_size()
        pts = []

        for x_edge in (0.0, float(W)):
            dx = x_edge - cx
            if abs(dx) <= sr:
                rem = sr * sr - dx * dx
                if rem >= 0:
                    dy = math.sqrt(rem)
                    for y_edge in (cy - dy, cy + dy):
                        if -1e-6 <= y_edge <= H + 1e-6:
                            pts.append((x_edge, y_edge))

        for y_edge in (0.0, float(H)):
            dy = y_edge - cy
            if abs(dy) <= sr:
                rem = sr * sr - dy * dy
                if rem >= 0:
                    dx = math.sqrt(rem)
                    for x_edge in (cx - dx, cx + dx):
                        if -1e-6 <= x_edge <= W + 1e-6:
                            pts.append((x_edge, y_edge))

        if len(pts) < 2:
            return

        angles = sorted(math.atan2(py - cy, px - cx) for px, py in pts)
        n = len(angles)
        for i in range(n):
            a1 = angles[i]
            a2 = angles[(i + 1) % n]
            if i == n - 1:
                a2 += 2 * math.pi
            if a2 - a1 < 1e-9:
                continue
            am = 0.5 * (a1 + a2)
            mx = cx + sr * math.cos(am)
            my = cy + sr * math.sin(am)
            if -1.0 <= mx <= W + 1.0 and -1.0 <= my <= H + 1.0:
                steps = max(8, int((a2 - a1) * sr / (60.0 * self.S)))
                steps = min(steps, 128)
                poly = []
                for k in range(steps + 1):
                    a = a1 + (a2 - a1) * k / steps
                    poly.append((cx + sr * math.cos(a),
                                 cy + sr * math.sin(a)))
                cv.create_line(poly, fill=color, width=width)

    def _draw_highlight(self, cv, hl, v, color, width, dash=None):
        if not hl.valid:
            return

        if isinstance(hl.curve, Line):
            sx1, sy1 = v.world_to_screen(hl.p1.x, hl.p1.y)
            sx2, sy2 = v.world_to_screen(hl.p2.x, hl.p2.y)
            W, H = self._canvas_size()
            clip = clip_line_rect(sx1, sy1, sx2, sy2, -1, -1, W + 1, H + 1)
            if clip is None:
                return
            x1, y1, x2, y2 = clip
            kw = {'dash': dash} if dash else {}
            cv.create_line(x1, y1, x2, y2, fill=color, width=width,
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
                hl.clockwise = ((ta2 - ta1) % 360) <= 180

            if hl.clockwise:
                start = ta1
                extent = (ta2 - ta1) % 360
            else:
                start = ta2
                extent = (ta1 - ta2) % 360

            start = start % 360
            kw = {'dash': dash} if dash else {}

            if sr > 8000.0 * self.S:
                steps = min(128, max(12, int(abs(extent) / 5)))
                poly = []
                for k in range(steps + 1):
                    ang = math.radians(start + extent * k / steps)
                    poly.append((cx + sr * math.cos(ang),
                                 cy - sr * math.sin(ang)))
                cv.create_line(poly, fill=color, width=width, **kw)
            else:
                cv.create_arc(cx - sr, cy - sr, cx + sr, cy + sr,
                              start=start, extent=extent, style=tk.ARC,
                              outline=color, width=width, **kw)

    def redraw(self):
        if self._in_redraw:
            self.request_redraw()
            return
        self._in_redraw = True
        try:
            self.update_derived()
            cv = self.canvas
            W, H = self._canvas_size()
            cv.delete('all')
            cv.create_rectangle(0, 0, W, H, fill=BG, outline='')

            v = self.view
            S = self.S

            for cur in self.curves:
                if not cur.valid:
                    continue
                if isinstance(cur, Line):
                    sx1, sy1 = v.world_to_screen(cur.a.x, cur.a.y)
                    sx2, sy2 = v.world_to_screen(cur.b.x, cur.b.y)
                    clip = clip_infinite_line_rect(sx1, sy1, sx2, sy2,
                                                   -1, -1, W + 1, H + 1)
                    if clip is None:
                        continue
                    x1, y1, x2, y2 = clip
                    cv.create_line(x1, y1, x2, y2,
                                   fill=FG_CURVE, width=self.line_width)
                else:
                    sr = cur.radius() * v.scale
                    cx, cy = v.world_to_screen(cur.c.x, cur.c.y)
                    self._draw_circle_screen(cv, cx, cy, sr,
                                             FG_CURVE, self.line_width)

            for hl in self.highlights:
                self._draw_highlight(cv, hl, v, C_HIGHLIGHT, self.highlight_width)

            move_point = None
            move_circle = None
            if self.tool == 'move':
                if self.drag is not None:
                    move_point = self.drag
                elif self.drag_circle_targets:
                    move_circle = self.move_hover_circle
                else:
                    move_point = self.move_hover_point
                    move_circle = self.move_hover_circle

            if move_circle is not None and move_circle.valid:
                sr = move_circle.radius() * v.scale
                cx, cy = v.world_to_screen(move_circle.c.x, move_circle.c.y)
                extra = 3 * S
                self._draw_circle_screen(cv, cx, cy, sr + extra,
                                         C_MOVE_TARGET, max(2.0, 3.0 * S))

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

            for obj in self.pending:
                if isinstance(obj, Point) and obj.valid:
                    sx, sy = v.world_to_screen(obj.x, obj.y)
                    r = 8 * S
                    cv.create_oval(sx - r, sy - r, sx + r, sy + r,
                                   outline=C_PENDING, width=self.pending_width)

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
                self._draw_circle_screen(cv, hx, hy, sr,
                                         C_COMPASS, max(1.0, 1.0 * S))

            for p in self.points:
                if not p.valid:
                    continue
                sx, sy = v.world_to_screen(p.x, p.y)
                if not (-50 <= sx <= W + 50 and -50 <= sy <= H + 50):
                    continue
                r = self.point_radius
                color = C_FREE if p.kind == 'free' else C_ISECT
                cv.create_oval(sx - r, sy - r, sx + r, sy + r,
                               fill=color, outline='')

            if move_point is not None and move_point.valid:
                sx, sy = v.world_to_screen(move_point.x, move_point.y)
                r = self.point_radius + 5 * S
                cv.create_oval(sx - r, sy - r, sx + r, sy + r,
                               outline=C_MOVE_TARGET, width=max(2.0, 2.5 * S))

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
        finally:
            self._in_redraw = False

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