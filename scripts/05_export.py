# -*- coding: utf-8 -*-
"""05 导出制图用矢量：公园绿地多边形（坐标+属性）-> data/out/vec/osm_park.json。"""
from __future__ import print_function
import arcpy, os, json

base = os.path.abspath('.')
out = os.path.join(base, 'data', 'out', 'vec')
if not os.path.isdir(out):
    os.makedirs(out)
gdb = os.path.join(base, 'data', 'work', 'green.gdb')
fc = os.path.join(gdb, 'osm_park_xz')

feats = []
cur = arcpy.da.SearchCursor(fc, ['SHAPE@', 'osm_id', 'name', 'area_ha'])
for shape, oid, name, area in cur:
    parts = []
    for i in range(shape.partCount):
        part = shape.getPart(i)
        pts = []
        p = part.next()
        while p:
            pts.append([round(p.X, 2), round(p.Y, 2)])
            p = part.next()
        if len(pts) > 2:
            parts.append(pts)
    feats.append({'osm_id': oid, 'name': name or u'', 'area_ha': round(area or 0, 2), 'geom': parts})
del cur
json.dump({'count': len(feats), 'features': feats}, open(os.path.join(out, 'osm_park.json'), 'w'))
print('exported parks', len(feats))
