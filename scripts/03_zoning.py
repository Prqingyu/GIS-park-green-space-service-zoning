# -*- coding: utf-8 -*-
"""03 公园绿地服务分区（核心结果）。

先识别公园绿地（OSM，见 02），再只对「建成区」这一层做服务分区。
分区规则（30 m 栅格，依据到最近 OSM 公园绿地的欧氏距离）：
  2 已覆盖建成区   dist <= 500 m     （WorldCover 50 且 500 m 内）
  3 一般补绿区     500 < dist <= 800 m
  4 优先补绿区     dist > 800 m
  5 其他用地       非建成区背景
  -9999           NoData（海域、无高程区）
公园绿地本身是覆盖源，作为独立图层叠加显示，不作为建成区的一个分区类别。

输出：
  data/work/green.gdb/service_zone       分区栅格（int16）
  data/work/green.gdb/service_zone_poly  分区面（RasterToPolygon，类型 2/3/4/5）
  data/out/service_zone.npy              供绘图
  data/out/meta.json                     栅格地理参考（xmin/ymin/xmax/ymax/cell/rows/cols）
  data/out/zone_area.csv                 各分区面积
  data/out/sensitivity.csv               100–1500 m 阈值敏感性
  data/out/summary.json                  主要数字
运行：ArcGIS Python 2.7
"""
from __future__ import print_function
import arcpy, os, json, sys, codecs, time
import numpy as np

t0 = time.time()
arcpy.env.overwriteOutput = True
base = os.path.abspath('.')
gdb = os.path.join(base, 'data', 'work', 'green.gdb')
out = os.path.join(base, 'data', 'out')
arcpy.env.workspace = gdb
dem = os.path.join(gdb, 'dem30')

wc = np.load(os.path.join(out, 'wc_xz.npy')).astype(np.int16)
d = np.load(os.path.join(out, 'dist_park.npy')).astype(np.float32)
pk = np.load(os.path.join(out, 'park_ras.npy')).astype(np.int16)

des = arcpy.Describe(dem)
ext = des.extent
meta = dict(xmin=ext.XMin, ymin=ext.YMin, xmax=ext.XMax, ymax=ext.YMax,
            cell=des.meanCellWidth, rows=des.height, cols=des.width,
            sr=des.spatialReference.factoryCode, srname=des.spatialReference.name)
json.dump(meta, open(os.path.join(out, 'meta.json'), 'w'), indent=1)
print('meta', meta['rows'], meta['cols'], meta['cell'])

valid = d > -9000
built = (wc == 50) & valid
zone = np.full(wc.shape, 5, np.int16)
zone[~valid] = -9999
zone[built & (d <= 500)] = 2
zone[built & (d > 500) & (d <= 800)] = 3
zone[built & (d > 800)] = 4

overlap = int((built & (pk == 1)).sum())
print('WorldCover built inside OSM park: %d cells (%.2f ha)' % (overlap, overlap * 0.09))
for z in (2, 3, 4, 5):
    print('zone %d: %d cells  %.2f ha' % (z, int((zone == z).sum()), (zone == z).sum() * 0.09))

# ---- 写回栅格（中文路径经 ASCII 临时 tif） ----
tmp = r'C:\giswork\green_zone_tmp.tif'
if not os.path.isdir(os.path.dirname(tmp)):
    os.makedirs(os.path.dirname(tmp))
ras = arcpy.NumPyArrayToRaster(zone.astype(np.int16), arcpy.Point(meta['xmin'], meta['ymin']),
                               meta['cell'], meta['cell'], -9999)
ras.save(tmp)
zone_ras = os.path.join(gdb, 'service_zone')
if arcpy.Exists(zone_ras):
    arcpy.Delete_management(zone_ras)
arcpy.CopyRaster_management(tmp, zone_ras)
arcpy.Delete_management(tmp)
sys.path.insert(0, os.path.join(base, 'scripts'))
import lib
back = lib.np_read(zone_ras, -9999).astype(np.int16)
print('read-back equal:', bool(np.array_equal(back, zone)))
np.save(os.path.join(out, 'service_zone.npy'), zone)

# 可选：分区面
zone_poly = os.path.join(gdb, 'service_zone_poly')
try:
    if arcpy.Exists(zone_poly):
        arcpy.Delete_management(zone_poly)
    arcpy.RasterToPolygon_conversion(zone_ras, zone_poly, 'SIMPLIFY', 'VALUE')
    arcpy.AddField_management(zone_poly, 'area_ha', 'DOUBLE')
    cur = arcpy.UpdateCursor(zone_poly)
    for r in cur:
        r.setValue('area_ha', r.shape.area / 10000.0)
        cur.updateRow(r)
    del cur, r
    print('service_zone_poly:', int(arcpy.GetCount_management(zone_poly).getOutput(0)), 'polygons')
except Exception as ex:
    print('RasterToPolygon failed (not fatal):', ex)

# ---- 面积统计 ----
names = {2: u'已覆盖建成区（≤500 m）', 3: u'一般补绿区（500–800 m）', 4: u'优先补绿区（>800 m）',
         5: u'其他用地（非建成区）'}
tot = float(valid.sum()) * 0.09
f = codecs.open(os.path.join(out, 'zone_area.csv'), 'w', 'utf-8-sig')
f.write(u'code,class,area_ha,pct_of_valid\n')
for z in (2, 3, 4, 5):
    a = float((zone == z).sum()) * 0.09
    f.write(u'%d,%s,%.2f,%.2f\n' % (z, names[z], a, 100.0 * a / tot))
f.close()

# ---- 阈值敏感性 ----
f = codecs.open(os.path.join(out, 'sensitivity.csv'), 'w', 'utf-8-sig')
f.write(u'radius_m,covered_built_ha,coverage_pct,blind_built_ha\n')
for t in (100, 200, 300, 400, 500, 600, 700, 800, 1000, 1200, 1500):
    cov = built & (d <= t)
    f.write(u'%d,%.2f,%.2f,%.2f\n' % (t, cov.sum() * 0.09, 100.0 * cov.sum() / built.sum(),
                                      (built.sum() - cov.sum()) * 0.09))
f.close()

# ---- summary.json ----
bha = float(built.sum()) * 0.09
cov500 = float((built & (d <= 500)).sum()) * 0.09
s = dict(rows=int(wc.shape[0]), cols=int(wc.shape[1]), cell_m=30,
         valid_ha=round(tot, 2), built_ha=round(bha, 2),
         park_cells_ha=round(float((pk == 1).sum()) * 0.09, 2),
         built_le_500_ha=round(cov500, 2),
         built_gt_500_ha=round(bha - cov500, 2),
         built_gt_500_pct=round(100.0 * (bha - cov500) / bha, 1),
         coverage_500_pct=round(100.0 * cov500 / bha, 1),
         general_500_800_ha=round(float((zone == 3).sum()) * 0.09, 2),
         priority_gt_800_ha=round(float((zone == 4).sum()) * 0.09, 2),
         park_built_overlap_cells=overlap)
json.dump(s, open(os.path.join(out, 'summary.json'), 'w'), indent=1, sort_keys=True)
print(json.dumps(s, indent=1, sort_keys=True))
print('done %.1fs' % (time.time() - t0))
