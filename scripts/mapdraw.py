# -*- coding: utf-8 -*-
"""轻量制图工具：只依赖 numpy + Pillow，把导出的栅格/矢量画成专题图。

在旧版 mapdraw.py（小组大作业/scripts）基础上扩展：
  * 右侧信息面板布局（图例、关键数字、数据说明放在图框外，不压地图）
  * Paint 绘图原语（圆角框、虚线、箭头、描边文字），fig3/fig4 直接复用
  * font(size, bold=True) 支持微软雅黑粗体
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONTS_REG = [r'C:\Windows\Fonts\msyh.ttc', r'C:\Windows\Fonts\simhei.ttf',
             r'C:\Windows\Fonts\simsun.ttc']
FONTS_BOLD = [r'C:\Windows\Fonts\msyhbd.ttc', r'C:\Windows\Fonts\simhei.ttf']
ZONE_OFFSET = 38000000.0  # 3 度带 38 带的带号前缀，制图时省略

PAPER = (250, 248, 243)
INK = (33, 40, 36)
INK_SOFT = (92, 99, 93)
INK_FAINT = (140, 146, 140)
GREEN = (31, 107, 69)
GREEN_DARK = (18, 74, 48)
ORANGE = (212, 122, 43)
RED = (190, 55, 42)
RULE = (214, 210, 200)
CARD = (255, 254, 250)
CARD_EDGE = (220, 215, 204)


def font(size, bold=False):
    for p in (FONTS_BOLD if bold else FONTS_REG):
        try:
            return ImageFont.truetype(p, int(round(size)))
        except Exception:
            continue
    return ImageFont.load_default()


def ramp(stops, vmin, vmax):
    """分段线性色带：stops=[(0..1, (r,g,b)), ...] -> 数组到 RGB 的函数。"""
    pos = np.array([s[0] for s in stops], float)
    cols = np.array([s[1] for s in stops], float)

    def f(arr):
        a = np.asarray(arr, dtype=np.float32)
        v = (np.clip(a, vmin, vmax) - vmin) / float(vmax - vmin)
        out = np.zeros(a.shape + (3,), np.uint8)
        for k in range(3):
            out[..., k] = np.interp(v, pos, cols[:, k]).astype(np.uint8)
        return out
    return f


def lut(mapping, default=(255, 255, 255)):
    def f(arr):
        out = np.zeros(arr.shape + (3,), np.uint8)
        out[:] = default
        a = arr.astype(np.int32)
        for k, c in mapping.items():
            out[a == k] = c
        return out
    return f


def solid(arr, color):
    return np.broadcast_to(np.array(color, np.uint8), arr.shape + (3,)).copy()


class Paint(object):
    """以输出像素为坐标的绘图面板（内部按 ss 超采样，最后缩回）。"""

    def __init__(self, W, H, ss=2, bg=PAPER):
        self.ss = ss
        self.W = int(W)
        self.H = int(H)
        self.img = Image.new('RGB', (self.W * ss, self.H * ss), bg)
        self.draw = ImageDraw.Draw(self.img)

    # ---------- 基本量 ----------
    def f(self, size, bold=False):
        return font(size * self.ss, bold)

    def tw(self, s, size=20, bold=False):
        return self.draw.textlength(s, font=self.f(size, bold)) / float(self.ss)

    def line_h(self, size):
        return size * 1.45

    # ---------- 文本 ----------
    def text(self, x, y, s, size=20, color=INK, bold=False, anchor='la',
             stroke=0, stroke_fill=None):
        kw = {}
        if stroke:
            kw['stroke_width'] = max(1, int(round(stroke * self.ss)))
            kw['stroke_fill'] = stroke_fill if stroke_fill is not None else color
        self.draw.text((x * self.ss, y * self.ss), s, font=self.f(size, bold),
                       fill=color, anchor=anchor, **kw)

    # ---------- 线段 ----------
    def line(self, pts, color, width=2, joint='curve'):
        p = [(x * self.ss, y * self.ss) for x, y in pts]
        self.draw.line(p, fill=color, width=max(1, int(round(width * self.ss))), joint=joint)

    def dash_line(self, pts, color, width=2, dash=10, gap=7):
        """沿折线画虚线；pts 为输出像素坐标。"""
        on = True
        remain = float(dash)
        for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
            dx, dy = x1 - x0, y1 - y0
            L = (dx * dx + dy * dy) ** 0.5
            if L <= 1e-6:
                continue
            ux, uy = dx / L, dy / L
            pos = 0.0
            while pos < L - 1e-6:
                step = min(remain, L - pos)
                if on:
                    self.line([(x0 + ux * pos, y0 + uy * pos),
                               (x0 + ux * (pos + step), y0 + uy * (pos + step))], color, width)
                pos += step
                remain -= step
                if remain <= 1e-6:
                    on = not on
                    remain = float(dash if on else gap)

    # ---------- 形状 ----------
    def rect(self, x0, y0, x1, y1, fill=None, outline=None, width=1):
        kw = {}
        if fill is not None:
            kw['fill'] = fill
        if outline is not None:
            kw['outline'] = outline
            kw['width'] = max(1, int(round(width * self.ss)))
        self.draw.rectangle([x0 * self.ss, y0 * self.ss, x1 * self.ss, y1 * self.ss], **kw)

    def rrect(self, x0, y0, x1, y1, r=16, fill=None, outline=None, width=1):
        kw = {}
        if fill is not None:
            kw['fill'] = fill
        if outline is not None:
            kw['outline'] = outline
            kw['width'] = max(1, int(round(width * self.ss)))
        self.draw.rounded_rectangle([x0 * self.ss, y0 * self.ss, x1 * self.ss, y1 * self.ss],
                                    radius=r * self.ss, **kw)

    def circle(self, cx, cy, r, fill=None, outline=None, width=1):
        kw = {}
        if fill is not None:
            kw['fill'] = fill
        if outline is not None:
            kw['outline'] = outline
            kw['width'] = max(1, int(round(width * self.ss)))
        self.draw.ellipse([(cx - r) * self.ss, (cy - r) * self.ss,
                           (cx + r) * self.ss, (cy + r) * self.ss], **kw)

    def polygon(self, pts, fill=None, outline=None, width=1):
        kw = {}
        if fill is not None:
            kw['fill'] = fill
        if outline is not None:
            kw['outline'] = outline
            kw['width'] = max(1, int(round(width * self.ss)))
        self.draw.polygon([(x * self.ss, y * self.ss) for x, y in pts], **kw)

    # ---------- 箭头 ----------
    def arrow(self, pts, color, width=4, head=14):
        pts = [(float(x), float(y)) for x, y in pts]
        (xa, ya), (xb, yb) = pts[-2], pts[-1]
        dx, dy = xb - xa, yb - ya
        L = (dx * dx + dy * dy) ** 0.5
        if L < 1e-6:
            return
        ux, uy = dx / L, dy / L
        base = (xb - ux * head, yb - uy * head)
        self.line(pts[:-1] + [base], color, width)
        px, py = -uy, ux
        wings = head * 0.52
        self.polygon([(xb, yb), (base[0] + px * wings, base[1] + py * wings),
                      (base[0] - px * wings, base[1] - py * wings)], fill=color)

    # ---------- 图片 ----------
    def gradient(self, x0, y0, x1, y1, colorfn, vmin, vmax):
        """在 (x0,y0)-(x1,y1) 内画水平色带，colorfn 为 ramp() 的返回值。"""
        n = max(2, int((x1 - x0) * self.ss))
        vals = np.linspace(vmin, vmax, n).reshape(1, n).astype(np.float32)
        rgb = colorfn(vals)
        im = Image.fromarray(np.ascontiguousarray(rgb)).resize(
            (int((x1 - x0) * self.ss), int((y1 - y0) * self.ss)), Image.BILINEAR)
        self.img.paste(im, (int(x0 * self.ss), int(y0 * self.ss)))

    def save(self, path):
        out = self.img.resize((self.W, self.H), Image.LANCZOS)
        out.save(path)
        return path


class Canvas(Paint):
    """带地理坐标的专题图画布：左侧地图框 + 右侧信息面板。"""

    def __init__(self, meta, width=1440, ss=2, ml=64, mt=152, mb=72,
                 panel_w=360, gap=36, mr=40, bg=PAPER):
        self.meta = meta
        self.ss = ss
        self.xmin, self.xmax = meta['xmin'], meta['xmax']
        self.ymin, self.ymax = meta['ymin'], meta['ymax']
        self.scale = float(width) / (self.xmax - self.xmin)   # 输出像素 / 米
        self.mw = int(width)
        self.mh = int(round((self.ymax - self.ymin) * self.scale))
        self.ml, self.mt, self.mb = ml, mt, mb
        self.panel_w = panel_w
        self.gap = gap
        right = (gap + panel_w if panel_w else 0)
        self.W = int(self.mw + ml + right + mr)
        self.H = int(self.mh + mt + mb)
        self.panel_x0 = ml + self.mw + gap
        self.panel_x1 = self.panel_x0 + panel_w
        Paint.__init__(self, self.W, self.H, ss=ss, bg=bg)

    # ---------- 坐标 ----------
    def px(self, x, y):
        return (self.ml + (x - self.xmin) * self.scale,
                self.mt + (self.ymax - y) * self.scale)

    def m2px(self, d):
        return d * self.scale

    def map_box(self):
        return (self.ml, self.mt, self.ml + self.mw, self.mt + self.mh)

    # ---------- 栅格 ----------
    def add_raster(self, arr, rgb, alpha=255):
        a = np.asarray(arr, dtype=np.float32)
        mask = (a > -9000) & np.isfinite(a)
        im = Image.fromarray(np.ascontiguousarray(rgb)).convert('RGBA')
        if im.size != (arr.shape[1], arr.shape[0]):
            im = im.resize((arr.shape[1], arr.shape[0]))
        al = np.where(mask, alpha, 0).astype(np.uint8)
        im.putalpha(Image.fromarray(al))
        im = im.resize((self.mw * self.ss, self.mh * self.ss), Image.NEAREST)
        self.img.paste(im, (int(self.ml * self.ss), int(self.mt * self.ss)), im)

    # ---------- 矢量（地理坐标） ----------
    def add_polys(self, rings, fill=None, edge=None, width=1.0, alpha=255):
        w = max(1, int(round(width * self.ss)))
        if alpha >= 255:
            draw = self.draw
        else:
            layer = Image.new('RGBA', self.img.size, (0, 0, 0, 0))
            draw = ImageDraw.Draw(layer)
            fill = tuple(list(fill[:3]) + [alpha]) if fill else None
        for ring in rings:
            if len(ring) < 3:
                continue
            pts = [(x * self.ss, y * self.ss) for x, y in (self.px(a, b) for a, b in ring)]
            if fill is not None:
                draw.polygon(pts, fill=fill)
            if edge is not None:
                draw.line(pts + [pts[0]], fill=edge, width=w, joint='curve')
        if alpha < 255:
            self.img = Image.alpha_composite(self.img.convert('RGBA'), layer).convert('RGB')
            self.draw = ImageDraw.Draw(self.img)

    def add_lines(self, lines, color, width=1.0):
        w = max(1, int(round(width * self.ss)))
        for ln in lines:
            if len(ln) < 2:
                continue
            pts = [(x * self.ss, y * self.ss) for x, y in (self.px(a, b) for a, b in ln)]
            self.draw.line(pts, fill=color, width=w, joint='curve')

    def add_points(self, pts, r=6, fill=(200, 0, 0), edge=(255, 255, 255), width=1.5):
        for x, y in pts:
            cx, cy = self.px(x, y)
            rr = r * self.ss / 2.0
            self.draw.ellipse([cx * self.ss - rr, cy * self.ss - rr,
                               cx * self.ss + rr, cy * self.ss + rr],
                              fill=fill, outline=edge, width=max(1, int(width * self.ss)))

    def gtext(self, x, y, s, size=18, color=INK, bold=False, anchor='mm',
              stroke=0, stroke_fill=None):
        """用地理坐标落一个文字标签。"""
        cx, cy = self.px(x, y)
        self.text(cx, cy, s, size=size, color=color, bold=bold, anchor=anchor,
                  stroke=stroke, stroke_fill=stroke_fill)

    # ---------- 图廓 ----------
    def frame(self, tick_km=1, color=(74, 80, 74), width=1.4, label_size=18):
        x0, y0, x1, y1 = self.map_box()
        self.rect(x0, y0, x1, y1, outline=color, width=width)
        step = tick_km * 1000.0
        for x in np.arange(np.ceil(self.xmin / step) * step, self.xmax + 1, step):
            if x > self.xmax:
                continue
            cx = self.ml + (x - self.xmin) * self.scale
            self.line([(cx, y1), (cx, y1 + 7)], color, 1.2)
            self.text(cx, y1 + 10, '%.0f' % ((x - ZONE_OFFSET) / 1000.0), label_size,
                      color, anchor='ma')
        for y in np.arange(np.ceil(self.ymin / step) * step, self.ymax + 1, step):
            if y > self.ymax:
                continue
            cy = self.mt + (self.ymax - y) * self.scale
            self.line([(x0 - 7, cy), (x0, cy)], color, 1.2)
            self.text(x0 - 11, cy, '%.0f' % (y / 1000.0), label_size, color, anchor='rm')
        self.text((x0 + x1) / 2.0, y1 + 40, 'X/km（带号38省略）', 18, color, anchor='ma')
        self.text(x0 - 2, y0 - 32, 'Y/km', 18, color, anchor='la')

    # ---------- 整饰 ----------
    def scalebar(self, x, y, length_m=1000, color=(44, 50, 44), plate=True, size=18):
        """x,y 为比例尺条左上角的输出像素位置。"""
        L = self.m2px(length_m)
        fsz = size
        labs = [('0', 0.0, 'lb'), ('%.1f' % (length_m / 2000.0), 0.5, 'mb'),
                ('%.1fkm' % (length_m / 1000.0), 1.0, 'rb')]
        if plate:
            pl_x0, pl_y0 = x - 16, y - fsz - 20
            pl_x1, pl_y1 = x + L + 18, y + 20
            self.rrect(pl_x0, pl_y0, pl_x1, pl_y1, r=10, fill=(253, 252, 248),
                       outline=(178, 182, 174), width=1.2)
        nseg = 4
        seg = L / nseg
        for i in range(nseg):
            xa = x + seg * i
            self.rect(xa, y, xa + seg, y + 8, fill=(color if i % 2 == 0 else (252, 251, 247)),
                      outline=color, width=1.2)
        for lab, frac, anc in labs:
            px = x + L * frac
            if anc == 'rb':
                px += 2
            self.text(px, y - 6, lab, fsz, color, anchor=anc)

    def north(self, cx, cy, r=38, color=(44, 50, 44), plate=True):
        if plate:
            self.circle(cx, cy, r, fill=(253, 252, 248), outline=(178, 182, 174), width=1.2)
        s = r * 0.72
        tip = (cx, cy - s)
        left = (cx - s * 0.44, cy + s * 0.72)
        mid = (cx, cy + s * 0.32)
        right = (cx + s * 0.44, cy + s * 0.72)
        self.polygon([tip, left, mid], fill=color)
        self.polygon([tip, mid, right], fill=(110, 116, 110))
        self.text(cx, cy - r - 6, 'N', 19, color, bold=True, anchor='mb',
                  stroke=3, stroke_fill=(250, 248, 243))

    def panel_rule(self, y, x0=None, x1=None, color=RULE, width=1.4):
        x0 = self.panel_x0 if x0 is None else x0
        x1 = self.panel_x1 if x1 is None else x1
        self.line([(x0, y), (x1, y)], color, width)
