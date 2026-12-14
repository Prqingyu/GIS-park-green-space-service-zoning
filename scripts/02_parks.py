# -*- coding: utf-8 -*-
"""02 把 OSM 绿地 GeoJSON 读入 ArcGIS，投影/裁剪，栅格化公园绿地，并做 Euclidean Distance。

输出（data/work/green.gdb）：
  osm_green_wgs, osm_green_prj, osm_green_xz   OSM 绿地（WGS84 / GK38 / 裁剪到研究区）
  osm_park_xz, osm_eco_xz                      仅公园绿地 / 仅生态绿地（裁剪）
  park_ras (1=公园绿地), dist_park (到最近公园绿地的欧氏距离, m)
  park_area.csv                                裁剪后公园绿地的面积表
运行：ArcGIS Python 2.7
"""
from __future__ import print_function
import arcpy, os, json, time, sys
import numpy as np

t0 = time.time()
arcpy.env.overwriteOutput = True
arcpy.CheckOutExtension('Spatial')

base = os.path.abspath('.')
work = os.path.join(base, 'data', 'work')
gdb = os.path.join(work, 'green.gdb')
out = os.path.join(base, 'data', 'out')
arcpy.env.workspace = gdb
arcpy.env.scratchWorkspace = gdb

WGS = arcpy.SpatialReference(4326)
PRJ = arcpy.SpatialReference(4526)
dem = os.path.join(gdb, 'dem30')
ext = arcpy.Describe(dem).extent
rect = '%f %f %f %f' % (ext.XMin, ext.YMin, ext.XMax, ext.YMax)

gj = json.load(open(os.path.join(work, 'osm_green_xz.geojson'), 'r'))

# ---- 1. GeoJSON -> 要素类（WGS84）----
wgs_fc = os.path.join(gdb, 'osm_green_wgs')
if not arcpy.Exists(wgs_fc):
    arcpy.CreateFeatureclass_management(gdb, 'osm_green_wgs', 'POLYGON', spatial_reference=WGS)
    arcpy.AddField_management(wgs_fc, 'osm_type', 'TEXT', field_length=8)
    arcpy.AddField_management(wgs_fc, 'osm_id', 'LONG')
    arcpy.AddField_management(wgs_fc, 'kind', 'TEXT', field_length=14)
    arcpy.AddField_management(wgs_fc, 'cls', 'TEXT', field_length=24)
    arcpy.AddField_management(wgs_fc, 'name', 'TEXT', field_length=160)
    ins = arcpy.da.InsertCursor(wgs_fc, ['osm_type', 'osm_id', 'kind', 'cls', 'name', 'SHAPE@'])
    bad = 0
    for f in gj['features']:
        p = f['properties']
        g = f['geometry']
        rings = []
        for poly in g['coordinates']:
            for ring in poly:
                arr = arcpy.Array()
                for x, y in ring:
                    arr.add(arcpy.Point(x, y))
                rings.append(arr)
        try:
            geom = arcpy.Polygon(arcpy.Array(rings), WGS)
            if geom.area == 0:
                bad += 1
                continue
            ins.insertRow((p.get('osm_type'), p.get('osm_id'), p.get('kind'), p.get('class'),
                           p.get('name'), geom))
        except Exception as ex:
            bad += 1
            print('bad geometry', p.get('osm_id'), ex)
    del ins
    print('import wgs: %d features, %d bad' % (len(gj['features']) - bad, bad))

# ---- 2. 投影 ----
prj_fc = os.path.join(gdb, 'osm_green_prj')
if not arcpy.Exists(prj_fc):
    arcpy.Project_management(wgs_fc, prj_fc, PRJ)
    print('projected %.1fs' % (time.time() - t0))

# ---- 3. 裁剪到研究区（矢量用 Clip_analysis，需要面要素做裁剪框）----
study_fc = os.path.join(gdb, 'study_area')
if not arcpy.Exists(study_fc):
    arcpy.CreateFeatureclass_management(gdb, 'study_area', 'POLYGON', spatial_reference=PRJ)
    ring = arcpy.Array([arcpy.Point(ext.XMin, ext.YMin), arcpy.Point(ext.XMax, ext.YMin),
                        arcpy.Point(ext.XMax, ext.YMax), arcpy.Point(ext.XMin, ext.YMax),
                        arcpy.Point(ext.XMin, ext.YMin)])
    ins = arcpy.da.InsertCursor(study_fc, ['SHAPE@'])
    ins.insertRow([arcpy.Polygon(ring, PRJ)])
    del ins
xz_fc = os.path.join(gdb, 'osm_green_xz')
if not arcpy.Exists(xz_fc):
    arcpy.Clip_analysis(prj_fc, study_fc, xz_fc)
    print('clipped %.1fs' % (time.time() - t0))

# 计算面积并写 CSV
if not 'area_ha' in [f.name for f in arcpy.ListFields(xz_fc)]:
    arcpy.AddField_management(xz_fc, 'area_ha', 'DOUBLE')
cur = arcpy.UpdateCursor(xz_fc)
for r in cur:
    r.setValue('area_ha', r.shape.area / 10000.0)
    cur.updateRow(r)
del cur, r

import io
csv = os.path.join(out, 'park_area.csv')
f = io.open(csv, 'w', encoding='utf-8')
f.write(u'kind,name,osm_id,area_ha\n')
cur = arcpy.SearchCursor(xz_fc)
stats = {}
for r in cur:
    k = r.getValue('kind')
    a = r.getValue('area_ha') or 0
    stats.setdefault(k, [0, 0.0])
    stats[k][0] += 1
    stats[k][1] += a
    nm = r.getValue('name') or u''
    if not isinstance(k, unicode):
        k = k.decode('utf-8')
    if not isinstance(nm, unicode):
        nm = nm.decode('utf-8')
    if k == 'park':
        f.write(u'%s,%s,%s,%.4f\n' % (k, nm.replace(u',', u' '), r.getValue('osm_id'), a))
del cur, r
f.close()
for k in sorted(stats):
    print('  kind %-10s %4d features %8.2f ha' % (k, stats[k][0], stats[k][1]))

# ---- 4. 公园/生态子集 ----
park_fc = os.path.join(gdb, 'osm_park_xz')
eco_fc = os.path.join(gdb, 'osm_eco_xz')
if not arcpy.Exists(park_fc):
    arcpy.Select_analysis(xz_fc, park_fc, '"kind" = \'park\'')
if not arcpy.Exists(eco_fc):
    arcpy.FeatureClassToFeatureClass_conversion(xz_fc, gdb, 'osm_eco_xz', '"kind" = \'eco\'')
print('park features', int(arcpy.GetCount_management(park_fc).getOutput(0)))
print('eco features', int(arcpy.GetCount_management(eco_fc).getOutput(0)))

# ---- 5. 栅格化 park（30 m，与 DEM 网格对齐）----
arcpy.env.snapRaster = dem
arcpy.env.cellSize = dem
arcpy.env.extent = dem
arcpy.env.mask = dem
park_ras = os.path.join(gdb, 'park_ras')
if not arcpy.Exists(park_ras):
    # 用 OID 作值，再取 >0 -> 1；只保留公园（park_fc 中全为 park）
    if 'pg' not in [f.name for f in arcpy.ListFields(park_fc)]:
        arcpy.AddField_management(park_fc, 'pg', 'SHORT')
    arcpy.CalculateField_management(park_fc, 'pg', '1', 'PYTHON_9.3')
    # CELL_CENTER：像元中心落在公园面内才记 1，避免 MAXIMUM_AREA 把边界碎格全部算进来
    # （实测 MAXIMUM_AREA 得 321.93 ha，而面要素面积只有 230.57 ha）
    arcpy.PolygonToRaster_conversion(park_fc, 'pg', park_ras, 'CELL_CENTER', 'pg', 30)
    print('park raster %.1fs' % (time.time() - t0))
d = arcpy.Describe(park_ras)
print('park_ras %s x %s cell=%s sr=%s' % (d.width, d.height, d.meanCellWidth, d.spatialReference.name))

# ---- 6. 欧氏距离 ----
dist = os.path.join(gdb, 'dist_park')
if not arcpy.Exists(dist):
    arcpy.sa.EucDistance(park_ras, cell_size=30).save(dist)
    print('EucDistance %.1fs' % (time.time() - t0))

# ---- 7. 把公园栅格和距离转 npy 供统计 ----
sys.path.insert(0, os.path.join(base, 'scripts'))
import lib
np.save(os.path.join(out, 'park_ras.npy'), lib.np_read(park_ras, -9999).astype(np.int16))
np.save(os.path.join(out, 'dist_park.npy'), lib.np_read(dist, -9999).astype(np.float32))
np.save(os.path.join(out, 'wc_xz.npy'), lib.np_read(os.path.join(gdb, 'wc_align'), 0).astype(np.int16))
np.save(os.path.join(out, 'slope_xz.npy'), lib.np_read(os.path.join(gdb, 'slope'), -9999).astype(np.float32))
np.save(os.path.join(out, 'dem_xz.npy'), lib.np_read(dem, -9999).astype(np.float32))
np.save(os.path.join(out, 'hillshd_xz.npy'), lib.np_read(os.path.join(gdb, 'hillshd'), -9999).astype(np.float32))
print('npy saved; done %.1fs' % (time.time() - t0))
