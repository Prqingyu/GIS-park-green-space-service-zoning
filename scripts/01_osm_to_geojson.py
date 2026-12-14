# -*- coding: utf-8 -*-
"""01 OSM 绿地要素 -> GeoJSON（WGS84 经纬度，保留 name/kind）。

输入：data/raw/osm_green_xiangzhou_20261214.json       （nwr，tags+geom，way 几何完整）
      data/raw/osm_relations_xiangzhou_20261214.json   （3 个 multipolygon relation 的成员几何）
输出：data/work/osm_green_xz.geojson
      data/out/osm_green_summary.txt
运行：内置 Python 3.12
"""
import json, math, os, sys, collections

base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
raw = os.path.join(base, 'data', 'raw')
work = os.path.join(base, 'data', 'work')
out = os.path.join(base, 'data', 'out')
for d in (work, out):
    if not os.path.isdir(d):
        os.makedirs(d)

js = json.load(open(os.path.join(raw, 'osm_green_xiangzhou_20261214.json'), encoding='utf-8'))
rels = json.load(open(os.path.join(raw, 'osm_relations_xiangzhou_20261214.json'), encoding='utf-8'))['elements']
rel_geom = {e['id']: e for e in rels if e.get('members')}


def stitch(members):
    """把 relation 的成员 way 首尾拼成闭合环；返回 [(lon,lat),...] 列表。"""
    segs = []
    for m in members:
        g = m.get('geometry') or []
        if len(g) < 2:
            continue
        pts = [(round(p['lon'], 7), round(p['lat'], 7)) for p in g]
        segs.append(pts)
    rings = []
    while segs:
        cur = segs.pop(0)
        while cur[0] != cur[-1]:
            hit = None
            for i, s in enumerate(segs):
                if s[0] == cur[-1]:
                    hit = (i, s[1:]); break
                if s[-1] == cur[-1]:
                    hit = (i, s[-2::-1]); break
            if hit is None:
                break
            cur = cur + hit[1]
            segs.pop(hit[0])
        if cur[0] == cur[-1] and len(cur) >= 4:
            rings.append(cur)
    return rings


def shoelace_km2(ring):
    lat0 = sum(p[1] for p in ring) / len(ring)
    kx = 111.320 * math.cos(math.radians(lat0))
    ky = 110.540
    s = 0.0
    for i in range(len(ring) - 1):
        x1, y1 = ring[i][0] * kx, ring[i][1] * ky
        x2, y2 = ring[i + 1][0] * kx, ring[i + 1][1] * ky
        s += x1 * y2 - x2 * y1
    return abs(s) / 2.0


def classify(t):
    if t.get('leisure') in ('park', 'garden', 'recreation_ground'):
        return 'park'
    if t.get('leisure') == 'nature_reserve':
        return 'eco'
    if t.get('natural') in ('wood', 'scrub', 'grassland', 'heath'):
        return 'eco'
    if t.get('landuse') == 'forest':
        return 'eco'
    if t.get('boundary') == 'protected_area':
        return 'eco'
    if t.get('landuse') in ('grass', 'meadow', 'village_green', 'allotments', 'orchard', 'recreation_ground'):
        return 'other_green'
    return None


feats = []
areas = collections.defaultdict(float)
counts = collections.Counter()
skipped = collections.Counter()
for e in js['elements']:
    t = e.get('tags', {})
    kind = classify(t)
    if kind is None:
        continue
    if e['type'] == 'node':
        skipped['node'] += 1
        continue
    rings = []
    if e['type'] == 'way':
        g = e.get('geometry') or []
        pts = [(round(p['lon'], 7), round(p['lat'], 7)) for p in g]
        if len(pts) >= 4 and pts[0] == pts[-1]:
            rings = [pts]
        else:
            skipped['open way'] += 1
    elif e['type'] == 'relation':
        r = rel_geom.get(e['id'])
        if not r:
            skipped['relation without geom'] += 1
            continue
        outers = stitch([m for m in r['members'] if m.get('role') in ('outer', '')])
        inners = stitch([m for m in r['members'] if m.get('role') == 'inner'])
        # 只为 outer 建面；inner 单独记数（demo 中不挖洞，说明里注明）
        rings = outers
        if inners:
            skipped['inner rings ignored'] += len(inners)
        print('relation', e['id'], t.get('name'), 'outers', len(outers), 'inners', len(inners))
    if not rings:
        continue
    a = sum(shoelace_km2(r) for r in rings)
    feats.append({
        'type': 'Feature',
        'properties': {
            'osm_type': e['type'], 'osm_id': e['id'], 'kind': kind,
            'class': (t.get('leisure') or t.get('landuse') or t.get('natural') or t.get('boundary') or ''),
            'name': t.get('name') or '',
        },
        'geometry': {'type': 'MultiPolygon', 'coordinates': [[r] for r in rings]},
    })
    counts[kind] += 1
    areas[kind] += a

gj = {'type': 'FeatureCollection', 'features': feats}
json.dump(gj, open(os.path.join(work, 'osm_green_xz.geojson'), 'w', encoding='utf-8'), ensure_ascii=False)
print('features', len(feats), 'counts', dict(counts))
for k in sorted(areas):
    print('  %-12s %4d features  %.2f km2' % (k, counts[k], areas[k]))
print('skipped', dict(skipped))

lines = []
lines.append('OSM 绿地要素整理（来源：OpenStreetMap，Overpass 下载 2026-12-14）')
lines.append('研究区 bbox: 22.2333333,113.5333333,22.3166667,113.6166667')
lines.append('分类规则：leisure=park/garden/recreation_ground -> park；')
lines.append('          leisure=nature_reserve | natural=wood/scrub/grassland/heath | landuse=forest | boundary=protected_area -> eco；')
lines.append('          landuse=grass/meadow/village_green/allotments/orchard -> other_green')
lines.append('')
for k in ('park', 'eco', 'other_green'):
    lines.append('%-12s 要素数=%d  面积（按经纬度近似）=%.3f km2' % (k, counts[k], areas[k]))
lines.append('')
lines.append('被跳过的：%s' % dict(skipped))
lines.append('说明：relation 只取 outer 环（inner 环未挖洞）；2 个 node 无面几何跳过。')
open(os.path.join(out, 'osm_green_summary.txt'), 'w', encoding='utf-8').write('\n'.join(lines))
print('summary ->', os.path.join(out, 'osm_green_summary.txt'))
