# -*- coding: utf-8 -*-
"""公园绿地服务分区（绿地区划 demo）4 张中文图件。

用法：python scripts/figs.py [1 2 3 4]
数据：data/out（meta.json、*.npy、*.csv、vec/osm_park.json）
输出：figs/fig1_study_area.png … figs/fig4_flow.png
"""
import csv
import json
import os
import sys
from decimal import Decimal, ROUND_HALF_UP

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mapdraw as md
from mapdraw import (PAPER, INK, INK_SOFT, INK_FAINT, GREEN, GREEN_DARK, ORANGE, RED,
                     RULE, CARD, CARD_EDGE)

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, 'data', 'out')
FIG = os.path.join(BASE, 'figs')
os.makedirs(FIG, exist_ok=True)

META = json.load(open(os.path.join(OUT, 'meta.json'), encoding='utf-8'))
SUMM = json.load(open(os.path.join(OUT, 'summary.json'), encoding='utf-8'))
PARKS = json.load(open(os.path.join(OUT, 'vec', 'osm_park.json'), encoding='utf-8'))
BLIND = list(csv.DictReader(open(os.path.join(OUT, 'blind_patches.csv'), encoding='utf-8-sig')))
ZONE = list(csv.DictReader(open(os.path.join(OUT, 'zone_area.csv'), encoding='utf-8-sig')))
SENS = list(csv.DictReader(open(os.path.join(OUT, 'sensitivity.csv'), encoding='utf-8-sig')))


def load(name):
    return np.load(os.path.join(OUT, name + '.npy'))


# ------------------------------------------------------------------ 配色
WATER = (164, 203, 232)
SEA = (178, 212, 237)
BUILT = (232, 203, 183)         # 图1 建成区（WorldCover 2021）浅暖色
PARK = (24, 96, 60)             # 公园绿地深绿
PARK_EDGE = (12, 62, 39)

Z_COVER = (193, 222, 163)       # 已覆盖建成区 ≤500m
Z_GENERAL = (247, 186, 92)      # 一般补绿区 500–800m
Z_PRIORITY = (203, 60, 46)      # 优先补绿区 >800m

# DEM 分层设色（0–330m）
DEM_COL = md.ramp([(0.00, (186, 211, 168)), (0.10, (172, 200, 148)), (0.26, (214, 211, 156)),
                   (0.44, (224, 195, 142)), (0.62, (205, 164, 120)), (0.82, (177, 132, 104)),
                   (1.00, (188, 160, 146))], 0, 330)
DEM_MAX = 330


def fmt(v, nd=1):
    q = Decimal(1).scaleb(-nd)
    return str(Decimal(str(float(v))).quantize(q, rounding=ROUND_HALF_UP))


# ------------------------------------------------------------------ 底图
def terrain_base(c, shade=0.38):
    dem = load('dem_xz')
    hs = load('hillshd_xz').astype(np.float32)
    hs = np.where(hs < -9000, 1.0, hs / 255.0)
    rgb = DEM_COL(dem).astype(np.float32)
    k = shade + (1.0 - shade) * hs
    rgb = np.clip(rgb * k[..., None], 0, 255).astype(np.uint8)
    c.add_raster(dem, rgb, 255)


def grey_relief(c):
    hs = load('hillshd_xz').astype(np.float32)
    hs = np.where(hs < -9000, 1.0, hs / 255.0)
    dem = load('dem_xz')
    v = (198 + 44 * hs).astype(np.uint8)
    rgb = np.repeat(v[..., None], 3, axis=2)
    c.add_raster(dem, rgb, 255)


def sea_layer(c):
    dem = load('dem_xz')
    wc = load('wc_xz')
    m = np.where((dem < -9000) | (wc == 0), 1.0, -9999.0)
    c.add_raster(m, md.solid(m, SEA), 255)


def water_layer(c):
    wc = load('wc_xz')
    m = np.where(wc == 80, 1.0, -9999.0)
    c.add_raster(m, md.solid(m, WATER), 255)


def built_layer(c, alpha=215, color=BUILT):
    wc = load('wc_xz')
    m = np.where(wc == 50, 1.0, -9999.0)
    c.add_raster(m, md.solid(m, color), alpha)


def park_layer(c, fill=PARK, edge=PARK_EDGE, width=1.0, alpha=255):
    rings = []
    for f in PARKS['features']:
        rings.extend(f['geom'])
    c.add_polys(rings, fill=fill, edge=edge, width=width, alpha=alpha)


# ------------------------------------------------------------------ 面板小部件
def panel_card(c, bg=CARD):
    c.rrect(c.panel_x0 - 20, c.mt - 6, c.panel_x1 + 20, c.mt + c.mh + 6, r=18,
            fill=bg, outline=CARD_EDGE, width=1.4)


def section_title(c, y, s, size=24):
    c.text(c.panel_x0, y, s, size, INK, bold=True, anchor='la')
    return y + size * 1.62


def legend_rows(c, x, y, entries, size=20, row=48, sw=30, label_gap=16):
    """entries: (label, color, kind) kind in fill / line / dot / hollow."""
    for label, col, kind in entries:
        if kind == 'fill':
            c.rrect(x, y + 7, x + sw, y + 7 + sw * 0.78, r=4, fill=col,
                    outline=(126, 132, 124), width=1)
        elif kind == 'line':
            c.line([(x, y + 19), (x + sw, y + 19)], col, 3)
        elif kind == 'dot':
            c.circle(x + sw / 2, y + 19, 8, fill=col, outline=(255, 255, 255), width=2)
        elif kind == 'hollow':
            c.rrect(x, y + 7, x + sw, y + 7 + sw * 0.78, r=4, fill=None,
                    outline=col, width=2)
        c.text(x + sw + label_gap, y + 19, label, size, INK, anchor='lm')
        y += row
    return y


def check_width(c, s, size, maxw, bold=False, what=''):
    w = c.tw(s, size, bold)
    if w > maxw:
        print('  [WARN] text too wide (%.0f > %.0f): %s %r' % (w, maxw, what, s))
    return w


def stat_grid(c, x, y, items, col_w=182, row_h=106, num_size=33, cap_size=17,
              num_color=INK):
    for i, (num, cap) in enumerate(items):
        cx = x + (i % 2) * col_w
        cy = y + (i // 2) * row_h
        c.text(cx, cy, num, num_size, num_color, bold=True, anchor='la')
        c.text(cx, cy + num_size * 1.5, cap, cap_size, INK_SOFT, anchor='la')


def panel_footer(c, lines, size=16, line_h=25, color=INK_FAINT, heading=None):
    """把数据来源文字锚在面板底部。"""
    bottom = c.mt + c.mh - 12
    n = len(lines) + (1 if heading else 0)
    top = bottom - n * line_h
    y = top
    if heading:
        c.text(c.panel_x0, y, heading, size + 1, INK_SOFT, bold=True, anchor='la')
        y += line_h
    for s in lines:
        c.text(c.panel_x0, y, s, size, color, anchor='la')
        y += line_h
    return top


def stacked_bar(c, x, y, w, h, parts, edge=(140, 143, 135)):
    """100% 堆叠条：parts=[(frac, color), ...]。"""
    xx = x
    for frac, col in parts:
        ww = w * frac
        c.rect(xx, y, xx + ww, y + h, fill=col)
        xx += ww
    c.rect(x, y, x + w, y + h, outline=edge, width=1)


def card(c, x0, y0, x1, y1, fill=CARD, outline=CARD_EDGE, r=16, shadow=True):
    if shadow:
        c.rrect(x0 + 2, y0 + 4, x1 + 2, y1 + 4, r=r, fill=(236, 232, 222))
    c.rrect(x0, y0, x1, y1, r=r, fill=fill, outline=outline, width=1.6)


# ================================================================== 图1
def fig1():
    c = md.Canvas(META, width=1440, ml=64, mt=172, mb=72, panel_w=360, gap=36, mr=40)
    terrain_base(c)
    sea_layer(c)
    built_layer(c, alpha=215)
    water_layer(c)
    park_layer(c, fill=(24, 100, 62), edge=(12, 66, 41), width=1.0)

    c.frame()
    c.scalebar(c.ml + 22, c.mt + c.mh - 34, 1000, plate=True, size=18)
    c.north(c.ml + c.mw - 62, c.mt + 86, r=36)

    # ---- 公园名称（最大且互不拥挤的 6 处） ----
    labels = [
        ('海天公园', 38456103, 2467040, 'lm', 12, 0),
        ('名亭公园', 38457710, 2464980, 'lm', 10, 0),
        ('梅华城市公园', 38452520, 2465012, 'lm', 12, 0),
        ('海滨公园', 38457059, 2462870, 'lm', 10, 0),
        ('白莲洞公园', 38454081, 2461260, 'rm', -12, 0),
        ('珠海度假村', 38455914, 2460420, 'rm', -12, 0),
    ]
    for s, x, y, anc, dx, dy in labels:
        cx, cy = c.px(x, y)
        c.text(cx + dx, cy + dy, s, 19, (14, 58, 37), bold=True, anchor=anc,
               stroke=3.5, stroke_fill=(250, 248, 242))

    # ---- 标题 ----
    c.text(c.ml, 26, '研究区现状：山海之间的香洲主城区', 44, INK, bold=True, anchor='la')
    sub = 'Copernicus DEM 30m  ·  ESA WorldCover 2021  ·  OSM 2026-12-14  ·  公园84处  ·  30m栅格'
    c.text(c.ml, 94, sub, 21, INK_SOFT, anchor='la')
    check_width(c, sub, 21, c.W - 2 * c.ml, what='fig1 subtitle')

    # ---- 面板 ----
    panel_card(c)
    px0 = c.panel_x0
    y = section_title(c, c.mt + 10, '图例')
    y = legend_rows(c, px0, y, [
        ('公园绿地（OSM，84处）', (24, 100, 62), 'fill'),
        ('建成区（WorldCover 2021）', BUILT, 'fill'),
        ('水体 / 东侧海面', WATER, 'fill'),
    ], size=20, row=48)
    # 高程色带
    y += 4
    c.text(px0, y, '高程/m（分层设色）', 20, INK, anchor='la')
    y += 36
    bx0, bx1 = px0, px0 + 244
    c.gradient(bx0, y, bx1, y + 17, DEM_COL, 0, DEM_MAX)
    c.rect(bx0, y, bx1, y + 17, outline=(120, 126, 118), width=1)
    for v in (0, 100, 200, 300):
        tx = bx0 + (bx1 - bx0) * v / float(DEM_MAX)
        c.line([(tx, y + 17), (tx, y + 23)], (100, 106, 100), 1.2)
        c.text(tx, y + 26, str(v), 15, INK_SOFT, anchor='ma')
    y += 26 + 24 + 18
    c.panel_rule(y)
    y += 22

    y = section_title(c, y, '关键数字')
    stat_grid(c, px0, y + 4, [
        ('84处', '公园绿地（OSM）'),
        ('229.3ha', '公园绿地（30m栅格）'),
        ('1673.3ha', '建成区（WorldCover）'),
        ('46.16km²', '陆地有效范围'),
    ], col_w=182, row_h=108, num_size=33, cap_size=17)
    y += 4 + 2 * 108
    c.panel_rule(y)
    y += 22

    y = section_title(c, y, '用地构成')
    built_ha = float(SUMM['built_ha'])
    valid_ha = float(SUMM['valid_ha'])
    other_ha = valid_ha - built_ha
    frac = built_ha / valid_ha
    bar_x0, bar_x1 = px0, c.panel_x1
    bar_y = y + 2
    c.rect(bar_x0, bar_y, bar_x0 + (bar_x1 - bar_x0) * frac, bar_y + 22, fill=(222, 176, 150))
    c.rect(bar_x0 + (bar_x1 - bar_x0) * frac, bar_y, bar_x1, bar_y + 22, fill=(206, 204, 192))
    c.rect(bar_x0, bar_y, bar_x1, bar_y + 22, outline=(140, 142, 134), width=1)
    y = bar_y + 34
    c.rrect(px0, y + 6, px0 + 18, y + 24, r=3, fill=(222, 176, 150))
    c.text(px0 + 28, y + 15, '建成区%sha（%.1f%%）' % (fmt(built_ha, 2), frac * 100),
           17, INK, anchor='lm')
    y += 30
    c.rrect(px0, y + 6, px0 + 18, y + 24, r=3, fill=(206, 204, 192))
    c.text(px0 + 28, y + 15, '其他用地%sha（%.1f%%）' % (fmt(other_ha, 2), (1 - frac) * 100),
           17, INK, anchor='lm')
    y += 34
    c.text(px0, y, '按有效陆地%sha计' % fmt(valid_ha, 2), 15, INK_FAINT, anchor='la')
    y += 34
    c.panel_rule(y)
    y += 22

    y = section_title(c, y, '研究区窗口')
    for s in ['经度：113°32′–113°37′E',
              '纬度：22°14′–22°19′N',
              '网格：289列 × 310行，30m像元',
              '有效陆地：46.16km²']:
        c.text(px0, y, s, 17, INK_SOFT, anchor='la')
        y += 28
    y += 6
    c.panel_rule(y)
    y += 22

    # 高程分布：只用有效陆地像元
    dem = load('dem_xz')
    dv = dem[dem > -9000]
    edges = np.arange(0, 341, 20.0)
    hist, _ = np.histogram(np.clip(dv, 0, 339.999), bins=edges)
    pct = hist / float(dv.size) * 100.0
    bar_cols = DEM_COL(((edges[:-1] + edges[1:]) / 2.0).astype(np.float32))
    t0 = y
    y = section_title(c, y, '高程分布', 22)
    c.text(c.panel_x1, t0 + 4, '占陆地像元比例', 15, INK_FAINT, anchor='ra')
    hmax = 84
    hy0 = y + 22
    hbase = hy0 + hmax
    hx0, hx1 = px0, c.panel_x1
    n = len(pct)
    slot = (hx1 - hx0) / float(n)
    for i, p in enumerate(pct):
        bh = hmax * p / pct.max()
        xa = hx0 + i * slot + 2
        c.rect(xa, hbase - bh, xa + slot - 4, hbase, fill=tuple(int(v) for v in bar_cols[i]))
    c.line([(hx0, hbase), (hx1, hbase)], (104, 110, 104), 1.3)
    c.text(hx0 + 0.5 * slot, hy0 - 4, '%.1f%%' % pct[0], 14, INK_SOFT, anchor='mb')
    for v in (0, 100, 200, 300):
        tx = hx0 + (hx1 - hx0) * v / 340.0
        c.line([(tx, hbase), (tx, hbase + 5)], (104, 110, 104), 1.2)
        lab = ('%dm' % v) if v == 300 else str(v)
        c.text(tx, hbase + 8, lab, 14, INK_SOFT, anchor='ma')
    low100 = float((dv < 100).mean() * 100.0)
    cap1 = '中位高程26.4m · 最高325.7m'
    cap2 = '%.1f%%的陆地低于100m' % low100
    c.text(px0, hbase + 36, cap1, 15, INK_FAINT, anchor='la')
    c.text(px0, hbase + 58, cap2, 15, INK_FAINT, anchor='la')
    check_width(c, cap1, 15, 360, what='fig1 elevation caption')
    y = hbase + 58 + 24
    print('  fig1 panel content ends at y=%d, footer top at %d'
          % (y, c.mt + c.mh - 12 - 6 * 25))

    panel_footer(c, [
        'Copernicus DEM 30m',
        'ESA WorldCover 2021',
        'OpenStreetMap 2026-12-14',
        '坐标系：CGCS2000 3度带 GK38',
        'EPSG:4526  ·  30m像元',
    ], size=16, line_h=25, heading='数据与坐标')

    return c.save(os.path.join(FIG, 'fig1_study_area.png'))


# ================================================================== 图2
def fig2():
    c = md.Canvas(META, width=1440, ml=64, mt=172, mb=72, panel_w=360, gap=36, mr=40)
    grey_relief(c)
    sea_layer(c)

    zone = load('service_zone')
    z = np.where(np.isin(zone, [2, 3, 4]), zone, -9999).astype(np.int16)
    cmap = md.lut({2: Z_COVER, 3: Z_GENERAL, 4: Z_PRIORITY})
    c.add_raster(z, cmap(z), 236)
    water_layer(c)
    park_layer(c, fill=(22, 95, 60), edge=(10, 60, 38), width=1.0)

    c.frame()
    # 比例尺放底部偏左（避开 B05），指北针右上
    c.scalebar(c.ml + 0.30 * c.mw, c.mt + c.mh - 34, 1000, plate=True, size=18)
    c.north(c.ml + c.mw - 62, c.mt + 86, r=36)

    # ---- 盲区 Top5 标注 ----
    top5 = BLIND[:5]
    offsets = {  # 标签框中心相对圆点的输出像素偏移
        'B01': (-12, -76),
        'B02': (-18, -72),
        'B03': (62, -46),
        'B04': (-68, -42),
        'B05': (66, 2),
    }
    for r in top5:
        pid = r['patch']
        cx, cy = c.px(float(r['center_x']), float(r['center_y']))
        c.circle(cx, cy, 9.5, fill=(255, 255, 255))
        c.circle(cx, cy, 6.2, fill=RED)
        lab = '%s %sha' % (pid, fmt(r['area_ha'], 1))
        fs = 17
        w = c.tw(lab, fs, True)
        ph, pw = 30, w + 20
        dx, dy = offsets.get(pid, (40, -30))
        bx, by = cx + dx, cy + dy
        # 连接线：从圆点接到标签框靠近圆点的一侧
        ex = bx - pw / 2 + 2 if dx > 0 else bx + pw / 2 - 2
        c.line([(cx, cy), (ex, by)], (150, 44, 34), 1.6)
        c.rrect(bx - pw / 2, by - ph / 2, bx + pw / 2, by + ph / 2, r=8,
                fill=(173, 45, 35), outline=(255, 255, 255), width=1.4)
        c.text(bx, by - 1, lab, fs, (255, 255, 255), bold=True, anchor='mm')

    # ---- 标题 ----
    c.text(c.ml, 26, '公园绿地500m服务分区', 44, INK, bold=True, anchor='la')
    sub = ('建成区500m覆盖率%s%%  ｜  盲区%sha  ｜  %d个斑块'
           % (fmt(SUMM['coverage_500_pct'], 1), fmt(SUMM['built_gt_500_ha'], 1),
              int(SUMM['blind_patches'])))
    c.text(c.ml, 94, sub, 21, INK_SOFT, anchor='la')
    check_width(c, sub, 21, c.W - 2 * c.ml, what='fig2 subtitle')

    # ---- 面板 ----
    panel_card(c)
    px0 = c.panel_x0
    y = c.mt + 12
    c.text(px0, y, '建成区500m覆盖率', 19, INK_SOFT, anchor='la')
    y += 30
    c.text(px0, y, '%s%%' % fmt(SUMM['coverage_500_pct'], 1), 62, GREEN, bold=True, anchor='la')
    y += 86
    c.text(px0, y, '已覆盖%sha / 建成区%sha' % (fmt(SUMM['built_le_500_ha'], 2),
                                               fmt(SUMM['built_ha'], 2)), 16, INK_SOFT, anchor='la')
    y += 36
    c.panel_rule(y)
    y += 22

    y = section_title(c, y, '图例')
    y = legend_rows(c, px0, y, [
        ('已覆盖建成区（≤500m）', Z_COVER, 'fill'),
        ('一般补绿区（500–800m）', Z_GENERAL, 'fill'),
        ('优先补绿区（>800m）', Z_PRIORITY, 'fill'),
        ('公园绿地（OSM，84处）', (22, 95, 60), 'fill'),
        ('盲区Top5斑块', RED, 'dot'),
    ], size=20, row=46)
    y += 6
    c.panel_rule(y)
    y += 22

    y = section_title(c, y, '盲区Top5')
    c.text(px0, y - 4, '按斑块面积排序；同色圆点为图上标注位置', 15, INK_FAINT, anchor='la')
    y += 28
    maxa = max(float(r['area_ha']) for r in top5)
    for i, r in enumerate(top5):
        a = float(r['area_ha'])
        c.text(px0, y + 12, r['patch'], 19, (150, 44, 34), bold=True, anchor='lm')
        bx0 = px0 + 58
        bw = 150
        c.rrect(bx0, y + 4, bx0 + bw, y + 21, r=5, fill=(239, 235, 226))
        c.rrect(bx0, y + 4, bx0 + max(6, bw * a / maxa), y + 21, r=5, fill=(200, 78, 62))
        c.text(px0 + 360, y + 12, '%sha' % fmt(a, 2), 18, INK, anchor='rm')
        y += 34
    top5_ha = sum(float(r['area_ha']) for r in top5)
    top5_pct = top5_ha / float(SUMM['built_gt_500_ha']) * 100
    c.text(px0, y + 4, 'Top5合计%sha，占盲区%.1f%%' % (fmt(top5_ha, 2), top5_pct), 16, INK_SOFT, anchor='la')
    c.text(px0, y + 30, 'Top10占盲区%s%%；最大斑块B01占%.1f%%'
           % (fmt(SUMM['top10_share_pct'], 1), float(SUMM['top1_ha']) / float(SUMM['built_gt_500_ha']) * 100),
           16, INK_SOFT, anchor='la')
    y += 72
    c.panel_rule(y)
    y += 22

    # 建成区按服务等级构成
    y = section_title(c, y, '建成区构成', 22)
    parts = [(float(SUMM['coverage_500_pct']) / 100.0, Z_COVER),
             (float(SUMM['general_500_800_ha']) / float(SUMM['built_ha']), Z_GENERAL),
             (float(SUMM['priority_gt_800_ha']) / float(SUMM['built_ha']), Z_PRIORITY)]
    stacked_bar(c, px0, y, 360, 22, parts)
    y += 32
    c.text(px0, y, '已覆盖85.6%  ·  一般补绿13.2%  ·  优先补绿1.2%', 16, INK_SOFT, anchor='la')
    y += 32
    c.panel_rule(y)
    y += 22

    # ---- 方法 ----
    y = section_title(c, y, '方法', 22)
    for s in ['OSM公园绿地像元为源，',
              '计算每个30m像元到最近公园的',
              '欧氏距离；以建成区为掩膜，',
              '按500m、800m两级阈值分级。']:
        c.text(px0, y, s, 16, INK_SOFT, anchor='la')
        y += 26
    y += 4
    c.panel_rule(y)
    y += 22
    y = section_title(c, y, '口径', 22)
    for s in ['盲区＝距公园>500m的建成区',
              '241.02ha＝220.77ha＋20.25ha',
              '＝一般补绿区＋优先补绿区']:
        c.text(px0, y, s, 16, INK_SOFT, anchor='la')
        y += 26
    print('  fig2 panel content ends at y=%d, footer top at %d'
          % (y, c.mt + c.mh - 12 - 5 * 25))

    panel_footer(c, [
        'ESA WorldCover 2021',
        'OpenStreetMap 2026-12-14',
        '坐标系：CGCS2000 3度带 GK38',
        'EPSG:4526  ·  30m像元',
    ], size=16, line_h=25, heading='数据与坐标')

    return c.save(os.path.join(FIG, 'fig2_service_zones.png'))


# ================================================================== 图3
def fig3():
    W, H = 1900, 1060
    c = md.Paint(W, H, ss=2, bg=PAPER)
    c.text(100, 42, '服务半径改一改，覆盖率怎么变', 44, INK, bold=True, anchor='la')
    sub = '到最近公园绿地取欧氏距离，按半径阈值统计建成区覆盖率（ESA WorldCover 2021，建成区1673.28ha）'
    c.text(100, 106, sub, 22, INK_SOFT, anchor='la')
    check_width(c, sub, 22, W - 200, what='fig3 subtitle')

    L, R, T, B = 170, 1750, 252, 852
    rows = [r for r in SENS if float(r['radius_m']) <= 1000.0]
    xs = [float(r['radius_m']) for r in rows]
    ys = [float(r['coverage_pct']) for r in rows]
    val = {int(float(r['radius_m'])): float(r['coverage_pct']) for r in rows}

    def X(r):
        return L + (r - 100.0) / 900.0 * (R - L)

    def Y(p):
        return B - p / 100.0 * (B - T)

    # 曲线下的浅色填充
    pts = [(X(x), Y(y)) for x, y in zip(xs, ys)]
    c.polygon(pts + [(X(xs[-1]), B), (X(xs[0]), B)], fill=(226, 238, 222))

    # 网格
    for p in range(0, 101, 20):
        col = (193, 190, 181) if p in (0, 100) else (223, 220, 211)
        c.line([(L, Y(p)), (R, Y(p))], col, 1.5 if p in (0, 100) else 1.1)
        c.text(L - 14, Y(p), ('%d%%' % p) if p in (0, 100) else str(p), 19, INK_SOFT, anchor='rm')
    for xv in xs:
        c.line([(X(xv), T), (X(xv), B)], (236, 234, 226), 1.0)
    # 坐标轴
    c.line([(L, B), (R, B)], (110, 116, 110), 1.6)
    c.text(L - 4, T - 36, '建成区覆盖率 / %', 19, INK_SOFT, anchor='la')

    # 折线
    c.line(pts, GREEN, 4.6)
    for x, y in zip(xs, ys):
        if int(x) == 500:
            continue
        c.circle(X(x), Y(y), 7.5, fill=(255, 254, 250), outline=GREEN, width=3)

    # 500m 重点
    y500 = Y(val[500])
    x500 = X(500)
    c.dash_line([(x500, B), (x500, y500)], (212, 150, 88), 2.2, dash=9, gap=7)
    c.circle(x500, y500, 12, fill=ORANGE, outline=(255, 254, 250), width=3.5)
    lab = '500m %s%%' % fmt(val[500], 1)
    fs = 27
    tw = c.tw(lab, fs, True)
    bh, bp = 48, 17
    bxr = x500 - 26
    bxl = bxr - tw - 2 * bp
    byb = y500 - 32
    byt = byb - bh
    c.line([(bxr, byb), (x500 - 12, y500 - 9)], ORANGE, 2.2)
    c.rrect(bxl, byt, bxr, byb, r=10, fill=ORANGE)
    c.text((bxl + bxr) / 2.0, (byt + byb) / 2.0 - 1, lab, fs, (255, 255, 255), bold=True, anchor='mm')

    # 其余三个特征点标注
    c.text(X(300) + 17, Y(val[300]) + 12, '300m %s%%' % fmt(val[300], 1), 22, INK, bold=True, anchor='la')
    c.text(X(800), Y(val[800]) + 18, '800m %s%%' % fmt(val[800], 1), 22, INK, bold=True, anchor='ma')
    c.text(R, Y(val[1000]) + 18, '1000m %s%%' % fmt(val[1000], 1), 22, INK, bold=True, anchor='ra')

    # x 轴刻度
    for xv in xs:
        c.line([(X(xv), B), (X(xv), B + 7)], (110, 116, 110), 1.3)
        hot = int(xv) == 500
        c.text(X(xv), B + 14, '%d' % int(xv), 19, ORANGE if hot else INK_SOFT,
               bold=hot, anchor='ma')
    c.text(X(500) + 24, B + 17, '现行阈值', 15, ORANGE, anchor='la')
    c.text((L + R) / 2.0, B + 58, '服务半径 / m', 20, INK_SOFT, anchor='ma')

    # 右下角结论卡片
    d1 = val[800] - val[500]
    d2 = val[1000] - val[800]
    l1, l2 = '500→800m：覆盖率再升%s个百分点' % fmt(d1, 1), '800→1000m：只再升%s个百分点' % fmt(d2, 1)
    bw = max(c.tw(l1, 20), c.tw(l2, 20), c.tw('边际提升在收窄', 24, True)) + 48
    bx1, by0 = 1744, 524
    bx0, by1 = bx1 - bw, by0 + 152
    c.rrect(bx0 + 2, by0 + 4, bx1 + 2, by1 + 4, r=14, fill=(214, 226, 210))
    c.rrect(bx0, by0, bx1, by1, r=14, fill=(255, 254, 250), outline=CARD_EDGE, width=1.5)
    c.rrect(bx0 + 22, by0 + 24, bx0 + 28, by0 + 50, r=3, fill=ORANGE)
    c.text(bx0 + 42, by0 + 20, '边际提升在收窄', 24, INK, bold=True, anchor='la')
    c.text(bx0 + 24, by0 + 68, l1, 20, INK_SOFT, anchor='la')
    c.text(bx0 + 24, by0 + 104, l2, 20, INK_SOFT, anchor='la')

    # 底部说明
    c.line([(100, 950), (1800, 950)], RULE, 1.3)
    f1 = ('数据：ESA WorldCover 2021建成区 · OpenStreetMap公园绿地（2026-12-14）  ｜  '
          '30m栅格 · 欧氏距离  ｜  sensitivity.csv')
    f2 = '注：覆盖率＝已覆盖建成区面积 / 建成区总面积（1673.28ha）；横轴为到最近公园绿地的欧氏距离阈值。'
    c.text(100, 972, f1, 17, INK_FAINT, anchor='la')
    c.text(100, 1002, f2, 17, INK_FAINT, anchor='la')
    check_width(c, f1, 17, W - 200, what='fig3 footer1')
    check_width(c, f2, 17, W - 200, what='fig3 footer2')
    return c.save(os.path.join(FIG, 'fig3_sensitivity.png'))


# ================================================================== 图4
def fig4():
    W, H = 1900, 960
    c = md.Paint(W, H, ss=2, bg=PAPER)
    c.text(70, 34, '公园绿地服务分区：方法流程', 42, INK, bold=True, anchor='la')
    sub = 'ESA WorldCover 2021建成区  ·  OSM公园绿地  ·  欧氏距离  ·  30m栅格'
    c.text(70, 98, sub, 21, INK_SOFT, anchor='la')
    check_width(c, sub, 21, W - 140, what='fig4 subtitle')

    def phase(x, x1, num, label):
        c.text(x, 158, num, 21, GREEN, bold=True, anchor='la')
        w = c.tw(num, 21, True)
        c.text(x + w + 12, 158, label, 21, INK, bold=True, anchor='la')
        c.line([(x, 192), (x1, 192)], RULE, 1.3)

    # 列坐标
    A0, A1 = 70, 470
    B0, B1 = 570, 1010
    C0, C1 = 1110, 1830
    T0, T1 = 206, 690
    phase(A0, A1, '01', '数据输入')
    phase(B0, B1, '02', '距离计算')
    phase(C0, C1, '03', '阈值分区')

    # ---------------- 卡片 A1：OSM 公园 ----------------
    a1b = 438
    card(c, A0, T0, A1, a1b)
    c.text(A0 + 26, 228, 'OSM公园绿地', 28, INK, bold=True, anchor='la')
    c.text(A0 + 26, 280, '84处', 42, GREEN, bold=True, anchor='la')
    c.text(A0 + 26, 350, '30m栅格化后229.3ha', 20, INK_SOFT, anchor='la')
    c.text(A0 + 26, 384, '公园面230.57ha（裁剪后）', 17, INK_FAINT, anchor='la')

    # ---------------- 卡片 A2：WorldCover ----------------
    a2t = 458
    card(c, A0, a2t, A1, T1)
    c.text(A0 + 26, 480, 'WorldCover 2021', 27, INK, bold=True, anchor='la')
    c.text(A0 + 26, 532, '1673.3ha', 40, (152, 96, 62), bold=True, anchor='la')
    c.text(A0 + 26, 600, '建成区（地类50）', 20, INK_SOFT, anchor='la')
    c.text(A0 + 26, 632, '作为分区的统计掩膜', 17, INK_FAINT, anchor='la')

    # ---------------- 卡片 B：欧氏距离 ----------------
    card(c, B0, T0, B1, T1)
    c.text(B0 + 26, 230, '欧氏距离', 30, INK, bold=True, anchor='la')
    c.text(B0 + 26, 278, 'Euclidean Distance', 18, INK_FAINT, anchor='la')
    c.line([(B0 + 26, 314), (B1 - 26, 314)], RULE, 1.2)
    for i, s in enumerate(['以公园绿地像元为源，', '计算每个30m像元到最近', '公园绿地的直线距离（m）。']):
        c.text(B0 + 26, 334 + i * 37, s, 21, INK, anchor='la')

    # 同心圆示意：绿 / 橙 / 红 对应三级服务圈
    ccx, ccy = (B0 + B1) / 2.0, 556
    c.circle(ccx, ccy, 66, fill=(242, 205, 195))
    c.circle(ccx, ccy, 46, fill=(250, 222, 183))
    c.circle(ccx, ccy, 26, fill=(214, 232, 196))
    c.circle(ccx, ccy, 6, fill=GREEN_DARK)
    c.text(ccx, ccy + 82, '服务圈示意：500m / 800m', 15, INK_FAINT, anchor='ma')

    # ---------------- 卡片 C：阈值分区 ----------------
    card(c, C0, T0, C1, T1)
    c.text(C0 + 26, 230, '按距离阈值分区', 30, INK, bold=True, anchor='la')
    c.text(C0 + 26, 276, '只对建成区像元分级，得到三类服务区', 18, INK_SOFT, anchor='la')

    rows = [
        ('已覆盖建成区', '距公园≤500m', '%s%%' % fmt(SUMM['coverage_500_pct'], 1),
         '已覆盖%sha' % fmt(SUMM['built_le_500_ha'], 2), GREEN,
         (233, 242, 221), (196, 216, 176)),
        ('一般补绿区', '距公园500–800m', '%sha' % fmt(SUMM['general_500_800_ha'], 1),
         '占建成区13.2%', ORANGE, (252, 236, 209), (236, 197, 140)),
        ('优先补绿区', '距公园>800m', '%sha' % fmt(SUMM['priority_gt_800_ha'], 1),
         '占建成区1.2%', RED, (248, 220, 214), (226, 164, 150)),
    ]
    row_y = 314
    row_h, row_gap = 100, 12
    for name, th, val, sub2, col, fill, edge in rows:
        y0, y1 = row_y, row_y + row_h
        c.rrect(C0 + 26, y0, C1 - 26, y1, r=12, fill=fill, outline=edge, width=1.2)
        c.rrect(C0 + 26, y0 + 12, C0 + 36, y1 - 12, r=5, fill=col)
        c.text(C0 + 52, y0 + 14, name, 26, INK, bold=True, anchor='la')
        c.text(C0 + 52, y0 + 54, th, 18, INK_SOFT, anchor='la')
        c.text(C1 - 46, y0 + 12, val, 34, col, bold=True, anchor='ra')
        c.text(C1 - 46, y0 + 56, sub2, 18, INK_SOFT, anchor='ra')
        row_y += row_h + row_gap

    # ---------------- 箭头 ----------------
    acol = (76, 93, 81)
    c.arrow([(A1, 300), (B0, 300)], acol, width=4, head=16)
    c.arrow([(B1, 300), (C0, 300)], acol, width=4, head=16)
    c.arrow([(A1, 560), (540, 560), (540, 716), (1470, 716), (1470, T1)], acol, width=3.6, head=15)
    c.text((A1 + B0) / 2.0, 292, '栅格化', 15, INK_FAINT, anchor='mb')
    c.text((B1 + C0) / 2.0, 292, '阈值分级', 15, INK_FAINT, anchor='mb')
    c.text(760, 722, '建成区作为统计掩膜', 17, INK_SOFT, anchor='la')

    # ---------------- 底部盲区条 ----------------
    band_y0, band_y1 = 750, 868
    c.rrect(70, band_y0, 1830, band_y1, r=18, fill=(22, 78, 52))
    ty = (band_y0 + band_y1) / 2.0
    x = 100
    c.text(x, ty, '盲区（>500m）', 21, (190, 214, 199), anchor='lm')
    x += c.tw('盲区（>500m）', 21) + 12
    c.text(x, ty - 2, '241.0ha', 41, (255, 255, 255), bold=True, anchor='lm')
    x += c.tw('241.0ha', 41, True) + 22
    c.text(x, ty, '73个连通斑块', 24, (255, 255, 255), bold=True, anchor='lm')
    x += c.tw('73个连通斑块', 24, True) + 22
    c.text(x, ty, 'Top10占86.9%', 24, (255, 255, 255), bold=True, anchor='lm')
    c.text(1800, ty, '盲区＝一般补绿区＋优先补绿区', 18, (190, 214, 199), anchor='rm')

    # ---------------- 页脚 ----------------
    fy = ('数据：ESA WorldCover 2021 · OpenStreetMap（2026-12-14）  ｜  '
          '分析单元：30m栅格  ｜  CGCS2000 3度带 GK38（EPSG:4526）')
    c.text(70, 902, fy, 17, INK_FAINT, anchor='la')
    check_width(c, fy, 17, W - 140, what='fig4 footer')
    return c.save(os.path.join(FIG, 'fig4_flow.png'))


if __name__ == '__main__':
    want = sys.argv[1:] or ['1', '2', '3', '4']
    funcs = {'1': fig1, '2': fig2, '3': fig3, '4': fig4}
    for k in want:
        print(funcs[k]())
