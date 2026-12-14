# -*- coding: utf-8 -*-
"""00 数据准备：裁剪 -> 定义 CGCS2000 -> 投影到 GK38（30 m）-> 对齐 -> 坡度/晕渲。

输入（只读，放在 data/raw）：
  CopDem_N22E113.tif     Copernicus DEM GLO-30（WGS84）
  WorldCover_N21E111.tif ESA WorldCover 2021 v200（WGS84）
输出（data/work/green.gdb）：dem_ll, wc_ll, dem30, wc30, wc_align, slope, hillshd
运行：在用 ArcGIS 的 Python 2.7 下，工作目录 = 本工作区根目录。
"""
from __future__ import print_function
import arcpy, os, time
from arcpy.sa import Con, Raster, Hillshade

t0 = time.time()
arcpy.env.overwriteOutput = True
arcpy.CheckOutExtension('Spatial')
arcpy.CheckOutExtension('3D')

base = os.path.abspath('.')
raw = os.path.join(base, 'data', 'raw')
work = os.path.join(base, 'data', 'work')
gdb = os.path.join(work, 'green.gdb')
if not os.path.isdir(work):
    os.makedirs(work)
if not arcpy.Exists(gdb):
    arcpy.CreateFileGDB_management(work, 'green.gdb')
arcpy.env.workspace = gdb
arcpy.env.scratchWorkspace = gdb

SR = arcpy.SpatialReference(4526)   # CGCS2000 / 3-degree Gauss-Kruger zone 38（CM 114E）
IN_SR = arcpy.SpatialReference(4490)  # CGCS2000 地理坐标
print('output SR:', SR.name)

# 研究区：珠海市香洲主城区 5' x 5' 窗口（约 8.6 km x 9.2 km）
# 北到凤凰山南麓，南到板樟山北缘，西到前山，东到香炉湾—野狸岛一带
W, S, E, N = 113.5333333, 22.2333333, 113.6166667, 22.3166667
rect = '%f %f %f %f' % (W, S, E, N)
print('study rect (CGCS2000 lon/lat):', rect)

dem_ll = os.path.join(gdb, 'dem_ll')
wc_ll = os.path.join(gdb, 'wc_ll')
if not arcpy.Exists(dem_ll):
    arcpy.Clip_management(os.path.join(raw, 'CopDem_N22E113.tif'), rect, dem_ll, '', 'ClippingGeometry')
    print('clipped dem  %.1fs' % (time.time() - t0))
if not arcpy.Exists(wc_ll):
    arcpy.Clip_management(os.path.join(raw, 'WorldCover_N21E111.tif'), rect, wc_ll, '', 'ClippingGeometry')
    print('clipped wc   %.1fs' % (time.time() - t0))
for p in (dem_ll, wc_ll):
    sr0 = arcpy.Describe(p).spatialReference
    print('  %s source SR factoryCode=%s' % (os.path.basename(p), sr0.factoryCode))
    if sr0.factoryCode != 4490:
        arcpy.DefineProjection_management(p, IN_SR)
        print('  redefined %s -> CGCS2000' % os.path.basename(p))

dem = os.path.join(gdb, 'dem30')
if not arcpy.Exists(dem):
    arcpy.ProjectRaster_management(dem_ll, dem, SR, 'BILINEAR', '30')
    print('projected dem %.1fs' % (time.time() - t0))
wc30 = os.path.join(gdb, 'wc30')
if not arcpy.Exists(wc30):
    arcpy.ProjectRaster_management(wc_ll, wc30, SR, 'MAJORITY', '30')
    print('projected wc  %.1fs' % (time.time() - t0))

# WorldCover 与 DEM 对齐：用 Con 触发 snapRaster（Resample 在 10.8 里不吸附）
arcpy.env.snapRaster = dem
arcpy.env.cellSize = dem
arcpy.env.extent = dem
arcpy.env.mask = dem
wc_align = os.path.join(gdb, 'wc_align')
if not arcpy.Exists(wc_align):
    Con(Raster(dem) > -9000, Raster(wc30)).save(wc_align)
    print('aligned wc    %.1fs' % (time.time() - t0))

slope = os.path.join(gdb, 'slope')
if not arcpy.Exists(slope):
    arcpy.Slope_3d(dem, slope, 'DEGREE')
    print('slope         %.1fs' % (time.time() - t0))
hill = os.path.join(gdb, 'hillshd')
if not arcpy.Exists(hill):
    Hillshade(dem, 315, 45).save(hill)
    print('hillshade     %.1fs' % (time.time() - t0))

for f in ['dem30', 'wc30', 'wc_align', 'slope', 'hillshd']:
    p = os.path.join(gdb, f)
    d = arcpy.Describe(p)
    print('%-9s %s x %s  cell=%s  sr=%s' % (f, d.width, d.height, d.meanCellWidth, d.spatialReference.name))
for f in ['dem30', 'slope']:
    p = os.path.join(gdb, f)
    vals = []
    for prop in ('MINIMUM', 'MAXIMUM', 'MEAN'):
        vals.append(arcpy.GetRasterProperties_management(p, prop).getOutput(0))
    print('  %s min/max/mean: %s' % (f, vals))
print('done %.1fs' % (time.time() - t0))
