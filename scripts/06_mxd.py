# -*- coding: utf-8 -*-
"""06 生成 ArcMap 工程 成果\\绿地区划分析.mxd（相对路径），并导出预览图。

说明：ArcGIS 10.8 的 arcpy.mapping 不能写栅格符号系统（配色/图例以 figs 下的
Pillow 成图为最终展示）；本 mxd 只负责把分析得到的图层组织在一起，方便在 ArcMap
里查看、继续编辑、查属性。
运行：ArcGIS Python 2.7，工作目录 = 本工作区根目录。
"""
from __future__ import print_function
import arcpy, os, shutil, io, time

base = os.path.abspath('.')
gdb = os.path.join(base, 'data', 'work', 'green.gdb')
outdir = os.path.join(base, u'\u6210\u679c'.encode('mbcs'))
if not os.path.isdir(outdir):
    os.makedirs(outdir)
mxd_path = os.path.join(outdir, u'\u7eff\u5730\u533a\u5212\u5206\u6790.mxd'.encode('mbcs'))
tpl = r'D:\ARCGIS\Desktop10.8\MapTemplates\Standard Page Sizes\ISO (A) Page Sizes\ISO A4 Landscape.mxd'
if not os.path.exists(tpl):
    raise Exception('template mxd not found: ' + tpl)
if os.path.exists(mxd_path):
    os.remove(mxd_path)
shutil.copy(tpl, mxd_path)

mxd = arcpy.mapping.MapDocument(mxd_path)
df = arcpy.mapping.ListDataFrames(mxd)[0]
df.name = u'\u9999\u6d32\u4e3b\u57ce\u533a'
dem = os.path.join(gdb, 'dem30')
df.extent = arcpy.Describe(dem).extent

# 从顶到底
LAYERS = [
    (u'\u516c\u56ed\u7eff\u5730 OSM\uff0884\u5904\uff09', os.path.join(gdb, 'osm_park_xz'), 0),
    (u'\u670d\u52a1\u5206\u533a\uff1a\u5df2\u8986\u76d6 / \u4e00\u822c\u8865\u7eff / \u4f18\u5148\u8865\u7eff', os.path.join(gdb, 'service_zone'), 25),
    (u'\u5230\u6700\u8fd1\u516c\u56ed\u7684\u8ddd\u79bb\uff08m\uff09', os.path.join(gdb, 'dist_park'), 55),
    (u'\u5c71\u4f53\u9634\u5f71', os.path.join(gdb, 'hillshd'), 40),
    (u'DEM 30m', dem, 0),
]
for name, path, trans in LAYERS:
    if not arcpy.Exists(path):
        print('MISSING', path)
        continue
    lyr = arcpy.mapping.Layer(path)
    lyr.name = name
    arcpy.mapping.AddLayer(df, lyr, 'BOTTOM')
    arcpy.mapping.ListLayers(mxd, name, df)[0].transparency = trans

mxd.relativePaths = True
mxd.save()

# 导出数据框预览
png = os.path.join(outdir, u'\u9884\u89c8_ArcMap.png'.encode('mbcs'))
try:
    arcpy.mapping.ExportToPNG(mxd, png, df, 1800, 1300)
    print('ExportToPNG ok:', os.path.getsize(png), 'bytes')
except Exception as ex:
    print('ExportToPNG failed:', ex)

mxd_path_u = mxd_path.decode('mbcs')
png_u = png.decode('mbcs')
lines = []
lines.append(u'ArcMap 工程图层核对（arcpy）')
lines.append(u'生成时间：%s' % time.strftime('%Y-%m-%d %H:%M:%S'))
lines.append(u'mxd：%s' % mxd_path_u)
lines.append(u'relativePaths=%s' % mxd.relativePaths)
lines.append(u'')
broken = 0
for l in arcpy.mapping.ListLayers(mxd):
    lines.append(u'%-46s broken=%s  source=%s' % (l.name, l.isBroken, l.dataSource))
    if l.isBroken:
        broken += 1
lines.append(u'')
lines.append(u'图层数：%d，断链：%d' % (len(arcpy.mapping.ListLayers(mxd)), broken))
lines.append(u'预览图：%s（%d 字节）' % (png_u, os.path.getsize(png) if os.path.exists(png) else 0))
lines.append(u'')
lines.append(u'说明：ArcGIS 10.8 的 arcpy.mapping 不能写栅格符号系统，ArcMap 里是默认渲染；')
lines.append(u'配色、图例、注记以 figs\\fig1–fig4 的 Pillow 成图为准。')
lines.append(u'本 mxd 用于查看图层、属性与继续编辑。')
io.open(os.path.join(outdir.decode('mbcs'), u'mxd_\u56fe\u5c42\u6838\u5bf9.txt'), 'w', encoding='utf-8').write(u'\n'.join(lines))
print('layers', len(arcpy.mapping.ListLayers(mxd)), 'broken', broken)
for l in arcpy.mapping.ListLayers(mxd):
    print('  broken=%s  %s' % (l.isBroken, l.name.encode('utf-8')))
