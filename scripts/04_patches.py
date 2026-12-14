# -*- coding: utf-8 -*-
"""04 补绿盲区斑块统计（8 邻域连通，按面积排序）。

输入 data/out 下的 wc_xz.npy / dist_park.npy / meta.json / park_area.csv
输出 data/out/blind_patches.csv   （盲区=建成区且到公园距离 >500 m）
     data/out/summary.json       （追加公园数量、盲区斑块汇总）
运行：内置 Python 3.12
"""
import os, sys, csv, json
import numpy as np

base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = os.path.join(base, 'data', 'out')
wc = np.load(os.path.join(out, 'wc_xz.npy'))
d = np.load(os.path.join(out, 'dist_park.npy'))
meta = json.load(open(os.path.join(out, 'meta.json')))
H, W = wc.shape
built = wc == 50
blind = built & (d > 500)


def components(mask):
    lab = np.zeros(mask.shape, np.int32)
    res = []
    cur = 0
    for i in range(mask.shape[0]):
        for j in range(mask.shape[1]):
            if mask[i, j] and lab[i, j] == 0:
                cur += 1
                st = [(i, j)]
                lab[i, j] = cur
                rr = [i]; cc = [j]
                while st:
                    r, c = st.pop()
                    for dr in (-1, 0, 1):
                        for dc in (-1, 0, 1):
                            if dr == 0 and dc == 0:
                                continue
                            r2, c2 = r + dr, c + dc
                            if 0 <= r2 < H and 0 <= c2 < W and mask[r2, c2] and lab[r2, c2] == 0:
                                lab[r2, c2] = cur
                                st.append((r2, c2))
                                rr.append(r2); cc.append(c2)
                rr = np.array(rr); cc = np.array(cc)
                dm = d[rr, cc]
                res.append(dict(cells=int(len(rr)), area_ha=round(len(rr) * 0.09, 2),
                                mean_dist=round(float(dm.mean()), 1), max_dist=round(float(dm.max()), 1),
                                crow=float(rr.mean()), ccol=float(cc.mean()),
                                rmin=int(rr.min()), rmax=int(rr.max()),
                                cmin=int(cc.min()), cmax=int(cc.max())))
    return res


res = components(blind)
res.sort(key=lambda x: (-x['cells'], x['crow'], x['ccol']))
cell = meta['cell']
for k, x in enumerate(res):
    x['patch'] = 'B%02d' % (k + 1)
    x['cx'] = round(meta['xmin'] + (x['ccol'] + 0.5) * cell, 1)
    x['cy'] = round(meta['ymax'] - (x['crow'] + 0.5) * cell, 1)

with open(os.path.join(out, 'blind_patches.csv'), 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.writer(f)
    w.writerow(['patch', 'area_ha', 'mean_dist_m', 'max_dist_m', 'center_x', 'center_y',
                'xmin', 'xmax', 'ymin', 'ymax'])
    for x in res:
        w.writerow([x['patch'], x['area_ha'], x['mean_dist'], x['max_dist'], x['cx'], x['cy'],
                    round(meta['xmin'] + x['cmin'] * cell, 1),
                    round(meta['xmin'] + (x['cmax'] + 1) * cell, 1),
                    round(meta['ymax'] - (x['rmax'] + 1) * cell, 1),
                    round(meta['ymax'] - x['rmin'] * cell, 1)])

tot = float(blind.sum()) * 0.09
top1 = res[0]['area_ha'] if res else 0
top2 = sum(x['area_ha'] for x in res[:2])
top5 = sum(x['area_ha'] for x in res[:5])
top10 = sum(x['area_ha'] for x in res[:10])
ge1 = [x for x in res if x['area_ha'] >= 1.0]
s = json.load(open(os.path.join(out, 'summary.json')))
rows = list(csv.DictReader(open(os.path.join(out, 'park_area.csv'), encoding='utf-8-sig')))
s.update(dict(parks=int(len(rows)), park_polygon_ha=round(sum(float(r['area_ha']) for r in rows), 2),
              named_parks=int(sum(1 for r in rows if r['name'])),
              blind_patches=int(len(res)), top1_ha=top1,
              top2_share_pct=round(100.0 * top2 / tot, 1) if tot else 0,
              top5_share_pct=round(100.0 * top5 / tot, 1) if tot else 0,
              top10_share_pct=round(100.0 * top10 / tot, 1) if tot else 0,
              patches_ge1ha=int(len(ge1)), patches_ge1ha_ha=round(sum(x['area_ha'] for x in ge1), 2)))
json.dump(s, open(os.path.join(out, 'summary.json'), 'w'), indent=1, sort_keys=True)
print('blind patches:', len(res), 'total %.2f ha' % tot)
print('top1 %.2f ha, top2 %.1f%%, top5 %.1f%%, top10 %.1f%%' % (top1, s['top2_share_pct'], s['top5_share_pct'], s['top10_share_pct']))
for x in res[:12]:
    print(x['patch'], x['area_ha'], x['mean_dist'], x['max_dist'], x['cx'], x['cy'])
print(json.dumps(s, indent=1, sort_keys=True))
