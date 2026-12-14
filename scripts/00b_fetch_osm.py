# -*- coding: utf-8 -*-
"""00b 下载香洲主城区 OSM 绿地要素（Overpass），保存原始 JSON。

两步（已有文件会自动跳过）：
  1) 面/点要素 tags+geom -> osm_green_xiangzhou_20261214.json
  2) 主查询里出现的 multipolygon relation 的成员几何 -> osm_relations_xiangzhou_20261214.json
查询文本同时存到 data/raw/osm_query_*.txt。
说明：如网络不可用，可直接用目录里已保存的 JSON 重跑后续脚本。
运行：内置 Python 3.12，工作目录 = 本工作区根目录。
"""
from __future__ import print_function
import json, os, sys, time, urllib.request, urllib.parse

bbox = '22.2333333,113.5333333,22.3166667,113.6166667'
Q = '''[out:json][timeout:180];
(
  nwr["leisure"~"^(park|garden|recreation_ground|nature_reserve)$"](BBOX);
  nwr["landuse"~"^(grass|forest|meadow|recreation_ground|village_green|allotments|orchard)$"](BBOX);
  nwr["natural"~"^(wood|scrub|grassland|heath)$"](BBOX);
  nwr["boundary"="protected_area"](BBOX);
);
out tags geom;
'''.replace('BBOX', bbox)

ENDPOINTS = ['https://overpass.openstreetmap.fr/api/interpreter',
             'https://overpass-api.de/api/interpreter']


def fetch(q):
    """依次试 Overpass 镜像，返回 (bytes, url)。"""
    last = None
    for url in ENDPOINTS:
        t = time.time()
        try:
            body = urllib.parse.urlencode({'data': q}).encode('utf-8')
            req = urllib.request.Request(url, data=body,
                                         headers={'User-Agent': 'GIS-course-greenzone-demo/1.0'})
            resp = urllib.request.urlopen(req, timeout=300)
            data = resp.read()
            print('  %s -> %s, %d bytes, %.1fs' % (url, resp.status, len(data), time.time() - t))
            return data, url
        except Exception as ex:
            last = ex
            print('  fail %s: %r' % (url, ex))
    raise last


base = os.path.abspath('.')
raw = os.path.join(base, 'data', 'raw')
main_json = os.path.join(raw, 'osm_green_xiangzhou_20261214.json')
main_q = os.path.join(raw, 'osm_query_xiangzhou_20261214.txt')
rel_json = os.path.join(raw, 'osm_relations_xiangzhou_20261214.json')
rel_q = os.path.join(raw, 'osm_relations_query_xiangzhou_20261214.txt')

if os.path.exists(main_json) and os.path.getsize(main_json) > 1000:
    print('exists, skip main:', os.path.basename(main_json), os.path.getsize(main_json))
    js = json.load(open(main_json, encoding='utf-8'))
else:
    data, url = fetch(Q)
    js = json.loads(data.decode('utf-8'))
    print('main elements', len(js['elements']))
    if len(js['elements']) < 100:
        print(data[:500])
        sys.exit(1)
    open(main_json, 'wb').write(data)
    open(main_q, 'w', encoding='utf-8').write(Q)

# multipolygon relation 在主查询的 out tags geom 里只有 tags、没有 members；
# 单独按 id 再下一份带成员几何的 JSON（01_osm_to_geojson.py 会把它们拼回环）。
if os.path.exists(rel_json) and os.path.getsize(rel_json) > 1000:
    print('exists, skip relations:', os.path.basename(rel_json), os.path.getsize(rel_json))
else:
    ids = sorted(set(e['id'] for e in js['elements'] if e.get('type') == 'relation'))
    if not ids:
        print('no relation in main JSON')
    else:
        RQ = '[out:json][timeout:180];\n(\n' + '\n'.join('  relation(%d);' % i for i in ids) + '\n);\nout geom;\n'
        data, url = fetch(RQ)
        rj = json.loads(data.decode('utf-8'))
        with_geom = sum(1 for e in rj['elements'] if e.get('members'))
        print('relations', len(rj['elements']), 'with members', with_geom)
        if with_geom == 0:
            print(data[:500])
            sys.exit(1)
        open(rel_json, 'wb').write(data)
        open(rel_q, 'w', encoding='utf-8').write(RQ)
print('done')
