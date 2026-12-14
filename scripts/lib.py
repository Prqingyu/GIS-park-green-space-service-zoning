# -*- coding: utf-8 -*-
"""共用工具：栅格 -> numpy（中文路径经 ASCII 临时文件中转）。

注意：ArcGIS 地理数据库里的栅格用 os.path.getmtime 取不到可靠时间，
按“路径+mtime”做缓存会撞到上一次的旧文件（本次实测踩坑：rows 310 -> 311）。
所以每次都用唯一的临时文件名，读完就删。
"""
import arcpy, os, uuid
import numpy as np

TMP = r'C:\giswork\green'
if not os.path.isdir(TMP):
    os.makedirs(TMP)


def np_read(path, nodata=-9999):
    """读取栅格为 numpy 数组。中文路径下 RasterToNumPyArray 会崩，先 CopyRaster 到 ASCII 目录。"""
    if not os.path.isabs(path):
        path = os.path.abspath(path)
    tif = os.path.join(TMP, 'r_%s.tif' % uuid.uuid4().hex[:12])
    arcpy.CopyRaster_management(path, tif)
    try:
        return arcpy.RasterToNumPyArray(tif, nodata_to_value=nodata)
    finally:
        try:
            arcpy.Delete_management(tif)
        except Exception:
            pass
