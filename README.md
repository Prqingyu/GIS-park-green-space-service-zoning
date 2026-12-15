# 公园绿地服务分区（绿地区划）Demo

**一句话**：在珠海市香洲主城区的 5′×5′ 窗口里，用 30 m 栅格、OSM 公园绿地、WorldCover 建成区和 EuclideanDistance，按 500 m / 800 m 直线距离阈值，把建成区划成「已覆盖 / 一般补绿 / 优先补绿」三类，并找出 500 m 外的盲区斑块。

第一次上手，花 3 分钟读 [Demo说明.md](Demo说明.md) 就够；要复现或引用数字，再往下看本页。要直接发到组群里看，用 [项目简介.docx](项目简介.docx)（给组员的图文简介）和 [操作手册.docx](操作手册.docx)（重跑、改参数、ArcMap 手操和提交的步骤）。

> 本目录是独立的并行工作区，不读写母工作区 `..\小组大作业`（黄杨山滑坡监测选题）。这里的 Markdown、Word 简介和操作手册只解释本 demo，不替代课程计划书或书面报告；课程要求原件见 [26秋GIS小组大作业说明文档_wx.pdf](26秋GIS小组大作业说明文档_wx.pdf)，往届参考与上一届的原始数据说明表示例在 `参考资料-请勿外传/` 和 `25秋GIS第n小组原始数据说明表.xlsx`。

## 当前状态

- 分析链 `00_prepare.py` → `00b_fetch_osm.py` → `01_osm_to_geojson.py` → `02_parks.py` → `03_zoning.py` → `04_patches.py` → `05_export.py` 已在本机跑通，出口表格与数字在 [data/out/](data/out/)。
- 制图链 `06_mxd.py` 生成 ArcMap 工程与预览；`figs.py`（Python 3.12）单独生成 4 张图，成图在 [figs/](figs/)。
- 最重要的结果：建成区 1673.28 ha 中，500 m 内 1432.26 ha（85.6%），500 m 外盲区 241.02 ha（14.4%）；盲区里 20.25 ha 在 800 m 以外。

## 先看什么

要发给组员看，先看 [项目简介.docx](项目简介.docx)（图文简介）；要动手重跑、改参数或接着做，看 [操作手册.docx](操作手册.docx)。

1. **[Demo说明.md](Demo说明.md)** —— 给组员看的一页纸：问题、四步、结果、分区含义、局限、下一步。
2. **图 4 → 图 2 → 图 3 → 图 1**：[图4 流程图](figs/fig4_flow.png)看四步怎么连；[图2 核心服务分区](figs/fig2_service_zones.png)看结论；[图3 阈值敏感性](figs/fig3_sensitivity.png)看 500 m 换成别的值会怎样；[图1 研究区现状](figs/fig1_study_area.png)看位置与底图。
3. **[data/out/summary.json](data/out/summary.json)** —— 核心数字的机器可读版本；四张 CSV 供核对（见「关键数字」与「目录与文件清单」）。
4. **[成果/预览_ArcMap.png](成果/预览_ArcMap.png)** —— ArcMap 工程默认渲染的预览；专题配色、图例、注记以 `figs/` 下的成图为准。

![图2 公园绿地 500m 服务分区](figs/fig2_service_zones.png)

*图2 公园绿地 500 m 服务分区（`figs/fig2_service_zones.png`）*

## 研究区与数据

| 项目 | 内容 |
|---|---|
| 研究区 | 珠海市香洲主城区，5′×5′ 窗口：113.5333–113.6167°E，22.2333–22.3167°N；约 8.6 km × 9.2 km，含东侧海面；有效陆域栅格 4616.37 ha（≈46.16 km²） |
| 投影与网格 | CGCS2000 / 3-degree GK zone 38（EPSG:4526），30 m；289 列 × 310 行；栅格范围见 [meta.json](data/out/meta.json) |
| DEM | Copernicus DEM GLO-30，30 m：[data/raw/CopDem_N22E113.tif](data/raw/CopDem_N22E113.tif)；用于对齐网格，并派生 `slope`、`hillshd` 作背景 |
| 土地覆盖 | ESA WorldCover 2021 v200：[data/raw/WorldCover_N21E111.tif](data/raw/WorldCover_N21E111.tif)；类别 10 林地、30 草地、40 耕地、50 建成区、60 裸地、80 水体；本 demo 只用 50 建成区 |
| 公园绿地 | OSM，Overpass 下载于 2026-12-14；查询与原始 JSON 在 [data/raw/](data/raw/)；OSM 数据 © OpenStreetMap contributors（ODbL） |

OSM 绿地的整理规则（`01_osm_to_geojson.py`）：

- `leisure=park / garden / recreation_ground` → **park**（本次唯一参与服务计算的类别）
- `leisure=nature_reserve`、`natural=wood / scrub / grassland / heath`、`landuse=forest`、`boundary=protected_area` → **eco**
- `landuse=grass / meadow / village_green / allotments / orchard` 等 → **other_green**

研究区内 park 84 处（36 处有名称），裁剪后的公园面合计 230.57 ha；栅格化后 229.32 ha（像元中心落在面内 `CELL_CENTER`，与面面积差约 0.5%）。eco 109 处、other_green 1782 处只做了整理与汇总，不参与服务计算；要素数与跳过项见 [osm_green_summary.txt](data/out/osm_green_summary.txt)。

## 方法与分区规则

1. **公园 → 覆盖源**：OSM 面 WGS84 → 投影到 EPSG:4526 → 裁剪到研究区 → `PolygonToRaster`（`CELL_CENTER`，30 m，与 DEM 对齐）得到 `park_ras`（1 = 公园）。选 `CELL_CENTER`，是因为它只把像元中心落在公园面内的栅格记为公园；脚本实测 `MAXIMUM_AREA` 会把边界碎格扩进来（321.93 ha，而公园面只有 230.57 ha），所以没有采用。
2. **WorldCover → 建成区**：`ProjectRaster`（`MAJORITY`）重采样到 30 m，再用 `Con(Raster(dem) > -9000, Raster(wc30))` 并设置 `snapRaster` / `cellSize` / `extent` / `mask` 对齐到 DEM 网格，得到 `wc_align`；`wc == 50` 且为有效栅格时为建成区。`slope`、`hillshd` 也在同一网格上，只作背景。
3. **到最近公园的距离**：`arcpy.sa.EucDistance(park_ras, cell_size=30)` 得到 `dist_park`（m），即每个像元到最近公园像元的欧氏直线距离。公园绿地是距离为 0 的源，作为独立图层叠加；服务分区只对建成区像元赋类。
4. **分区**：30 m 栅格，按 `dist_park` 对建成区像元分类，结果写入 `service_zone`：

| code | 分区 | 判定（建成区像元） | 面积（ha） | 占有效栅格 |
|---:|---|---|---:|---:|
| 2 | 已覆盖建成区（≤500 m） | dist ≤ 500 | 1432.26 | 31.03% |
| 3 | 一般补绿区（500–800 m） | 500 < dist ≤ 800 | 220.77 | 4.78% |
| 4 | 优先补绿区（>800 m） | dist > 800 | 20.25 | 0.44% |
| 5 | 其他用地（非建成区） | 有效栅格内的非建成区 | 2943.09 | 63.75% |
| — | NoData | 海域、无有效值 | — | — |

- 有效陆域栅格 4616.37 ha = 四类面积之和；建成区 1673.28 ha = code 2 + 3 + 4。
- 盲区 = 建成区且 `dist > 500 m` = 241.02 ha = 220.77 + 20.25（占建成区 14.4%）。
- 盲区做 **8 邻域**连通斑块统计，按面积降序编号 B01…B73（`blind_patches.csv`）；斑块面积 = 像元数 × 0.09 ha。
- 500 m 是演示假设，可理解为约 10 分钟步行尺度的一个参照，不是规范强制值；因此另算了 100–1500 m 多档阈值（`sensitivity.csv`），图 3 画了 100–1000 m 这一段。

## 关键数字

来源：[summary.json](data/out/summary.json)、[zone_area.csv](data/out/zone_area.csv)、[sensitivity.csv](data/out/sensitivity.csv)、[blind_patches.csv](data/out/blind_patches.csv)、[park_area.csv](data/out/park_area.csv)。

| 指标 | 数值 |
|---|---:|
| 有效陆域栅格 | 4616.37 ha |
| 公园 polygon / 栅格 | 84 处；230.57 ha / 229.32 ha |
| 建成区（WorldCover 类别 50） | 1673.28 ha |
| 500 m 内已覆盖建成区 | 1432.26 ha（85.6%） |
| 500 m 外盲区 | 241.02 ha（14.4%） |
| ├ 一般补绿区（500–800 m） | 220.77 ha |
| └ 优先补绿区（>800 m） | 20.25 ha |
| 盲区斑块（8 邻域） | 73 个；≥1 ha 的 17 个合计 228.24 ha |
| 最大盲区斑块 B01 | 88.65 ha；平均距公园 643.3 m，最远 890.4 m |
| Top5 盲区 | B01–B05：88.65、49.95、17.37、12.51、12.51 ha；合计占盲区 75.1% |
| Top10 盲区占比 | 86.9% |

阈值敏感性（同一建成区口径）：

| 阈值 | 100 m | 300 m | 500 m | 800 m | 1000 m | 1500 m |
|---|---:|---:|---:|---:|---:|---:|
| 建成区覆盖率 | 17.21% | 58.07% | **85.60%** | 98.79% | 99.68% | 99.96% |

覆盖率从 300 m 的 58.07% 升到 800 m 的 98.79%，阈值一变结论就变；这组数本身就能说明 500 m 是演示假设。完整 11 档见 `sensitivity.csv`。

另一个口径提醒：WorldCover 建成区里有 465 个像元（41.85 ha）落在 OSM 公园面内（公园内的建筑、广场），EuclideanDistance 对它们给出 0，它们仍按建成区口径计入，因此 1432.26 / 1673.28 这个覆盖率的分母里包含它们。WorldCover 的「建成区」也不等于人口或住宅区。

## 怎样复现

**环境**：Windows + ArcGIS Desktop 10.8（Spatial Analyst；`00_prepare.py` 还会 CheckOut 3D），numpy。两个解释器路径：

- ArcGIS Python 2.7：`C:\Python27\ArcGIS10.8\python.exe`
- Python 3.12：`C:\Users\sango\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`

**工作目录必须是本工作区根目录**（脚本用 `os.path.abspath('.')` 找 `data`；`01`、`04` 由 `__file__` 推根目录）。脚本以无参数方式运行；`figs.py` 也支持用 `1 2 3 4` 只重出某一张。

| 顺序 | 脚本 | 解释器 | 做什么 / 主要产物 |
|---:|---|---|---|
| 1 | `00_prepare.py` | py2 | 裁剪 DEM 与 WorldCover → `green.gdb`：`dem_ll`、`wc_ll`、`dem30`、`wc30`、`wc_align`、`slope`、`hillshd` |
| 2 | `00b_fetch_osm.py` | py3 | Overpass 分两步下载 → `data/raw` 主 JSON + relations JSON，并保存两份查询 txt；已有文件会跳过（需网络仅在此步） |
| 3 | `01_osm_to_geojson.py` | py3 | OSM JSON → `data/work/osm_green_xz.geojson`、`data/out/osm_green_summary.txt` |
| 4 | `02_parks.py` | py2 | GeoJSON → `osm_green_*`、`osm_park_xz`、`park_ras`、`dist_park`；`park_area.csv` 与 npy |
| 5 | `03_zoning.py` | py2 | 分区：`service_zone`、`service_zone_poly`；`service_zone.npy`、`meta.json`、`zone_area.csv`、`sensitivity.csv`、`summary.json` |
| 6 | `04_patches.py` | py3 | 盲区斑块：`blind_patches.csv`，并把 parks / patches 指标写回 `summary.json`（须在 03 后） |
| 7 | `05_export.py` | py2 | 公园矢量 → `data/out/vec/osm_park.json` |
| 8 | `06_mxd.py` | py2 | `成果/绿地区划分析.mxd`、`预览_ArcMap.png`、`mxd_图层核对.txt` |
| 9 | `figs.py` | py3 | 单独出图：`figs/fig1_study_area.png`…`fig4_flow.png`（内部用 `mapdraw.py`） |

```powershell
Set-Location 'C:\Users\sango\Desktop\地理信息系统\绿地区划分析'
$py2 = 'C:\Python27\ArcGIS10.8\python.exe'
$py3 = 'C:\Users\sango\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'

& $py2 scripts\00_prepare.py
& $py3 scripts\00b_fetch_osm.py     # 已有 raw 文件会跳过
& $py3 scripts\01_osm_to_geojson.py
& $py2 scripts\02_parks.py
& $py2 scripts\03_zoning.py
& $py3 scripts\04_patches.py
& $py2 scripts\05_export.py
& $py2 scripts\06_mxd.py
& $py3 scripts\figs.py
```

复现备注：

- `01` 读两份 raw JSON：`osm_green_xiangzhou_20261214.json` 和 `osm_relations_xiangzhou_20261214.json`（3 个 relation 的成员几何）。`00b_fetch_osm.py` 分两步下载：先主 JSON，再从主 JSON 取 relation id、单独下载成员几何；同时保存 `osm_query_xiangzhou_20261214.txt` 和 `osm_relations_query_xiangzhou_20261214.txt`。Overpass 先试 `overpass.openstreetmap.fr`，失败自动回退到 `overpass-api.de`；已有文件会跳过，清空 raw 后重跑也能自动补齐。
- `02_parks.py` 需要 `01` 生成的 `data/work/osm_green_xz.geojson`。脚本普遍先判断产物是否存在，存在就跳过；改过输入或参数后，先删掉 `green.gdb` 里对应的旧对象（或在干净目录重跑），再按上表顺序执行。
- `03_zoning.py` 会重写 `summary.json`（只含核心面积），`04_patches.py` 再补上公园数量、盲区斑块等字段。只重跑 `03` 不重跑 `04`，`summary.json` 会缺少后半段指标。
- `lib.np_read` 与 `03_zoning.py` 都用 `C:\giswork` 作 ASCII 临时目录（中文路径下 `RasterToNumPyArray` 会崩），目录会自动创建，需要写权限。
- `06_mxd.py` 用本机 ArcGIS 的 A4 Landscape 模板；若换机器要改脚本里的模板路径。它的 `ExportToPNG` 预览是默认栅格渲染，成品专题图以 `figs/` 为准。

## 目录与文件清单

```text
绿地区划分析/
├─ README.md、Demo说明.md、项目简介.docx、操作手册.docx
├─ 26秋GIS小组大作业说明文档_wx.pdf、25秋GIS第n小组原始数据说明表.xlsx
├─ 参考资料-请勿外传/            往届计划书 / 书面报告参考（勿外传）
├─ data/
│  ├─ raw/                       CopDem_N22E113.tif、WorldCover_N21E111.tif；OSM 主 JSON + relations JSON + 查询 txt ×2
│  ├─ work/green.gdb             dem_ll、wc_ll、dem30、wc30、wc_align、slope、hillshd、park_ras、dist_park、service_zone、service_zone_poly、osm_green_*、osm_park_xz、osm_eco_xz 等
│  │  └─ osm_green_xz.geojson    OSM 绿地（WGS84，含 kind / name / osm_id）
│  └─ out/                       summary.json、zone_area.csv、sensitivity.csv、blind_patches.csv、park_area.csv、osm_green_summary.txt、meta.json、*.npy、vec/osm_park.json
├─ scripts/
│  ├─ 00_prepare.py、00b_fetch_osm.py、01_osm_to_geojson.py、02_parks.py、03_zoning.py、04_patches.py、05_export.py、06_mxd.py
│  ├─ figs.py、mapdraw.py        Python 3.12 制图
│  └─ lib.py                     arcpy 栅格 → numpy（经 ASCII 临时路径）
├─ figs/                         fig1_study_area.png、fig2_service_zones.png、fig3_sensitivity.png、fig4_flow.png
├─ 成果/                         绿地区划分析.mxd、预览_ArcMap.png、mxd_图层核对.txt
└─ _work/                        探查与临时文件，不属于正式流程（可忽略）
```

`data/out/` 各表的口径：

| 文件 | 字段 / 内容 |
|---|---|
| `summary.json` | 核心面积与数量（`built_ha`、`built_le_500_ha` 等），脚本自动生成，改数请重跑，不要手改 |
| `zone_area.csv` | `code, class, area_ha, pct_of_valid`，四类分区面积及占有效栅格比例 |
| `sensitivity.csv` | `radius_m, covered_built_ha, coverage_pct, blind_built_ha`，11 档阈值（100–1500 m） |
| `blind_patches.csv` | 73 个斑块：`patch, area_ha, mean_dist_m, max_dist_m, center_x, center_y, xmin…ymax`；坐标是 EPSG:4526，包围盒为 30 m 像元外接范围 |
| `park_area.csv` | `kind, name, osm_id, area_ha`，裁剪后的 84 处 park 面（面积按 EPSG:4526 几何面积） |
| `osm_green_summary.txt` | 三类绿地要素数、经纬度近似面积、被跳过的要素（node、inner ring） |
| `meta.json` | 栅格范围、行列数、cell、坐标系（EPSG:4526） |
| `*.npy` | 供 Python 制图/统计的数组：`service_zone`、`dist_park`、`park_ras`、`wc_xz`、`slope_xz`、`dem_xz`、`hillshd_xz` 等 |
| `vec/osm_park.json` | 公园面的制图用矢量（坐标 + name/area） |

## 已知局限与下一步

**能说明什么**：在上述数据、网格、直线距离和阈值下，哪些建成区像元 500 m 内没有公园、盲区连成多大的斑块。它适合作为「公园服务缺口筛查」，帮助决定先去哪里核查、和哪些需求数据叠加。

**不能说明什么**：

- **直线距离不等于步行可达**。EuclideanDistance 不走路网；河流、主干道、围墙、小区出入口都可能让实际步行更远，本项目没有路网数据。图上「已覆盖」只表示 500 m 直线内有公园，不代表居民真的能在 10 分钟内入园。
- **公园侧只有 OSM**。可能漏掉小公园，也可能有位置偏差；`park` 里可能包含收费、度假村、不完全开放的面（清单中「珠海度假村」被记为 park）；没有区分公园大小、品质、容量。整理 relation 时只取 outer ring，20 个 inner ring（洞）被忽略，个别面会偏大；另有 2 个 node 因无面几何被跳过。
- **建成区侧只有 WorldCover 类别 50**。这是遥感分类，不等于人口或住宅区，包含道路、广场等；其中 465 个像元（41.85 ha）位于 OSM 公园面内，距离为 0，被计入已覆盖。
- **时间与尺度不一致**。WorldCover 2021 v200 与 OSM 2026-12-14 对不上；30 m 栅格在公园边界有混合像元，公园面 230.57 ha 与栅格 229.32 ha 之差约 0.5%。
- **没有需求加权，也没有可建性筛选**。没有人口、住宅、建筑密度权重，也没有用坡度、用地条件、公园容量和开放性筛候选；500 m 是演示假设，图 3 已直接展示阈值敏感性。

**下一步**（把缺口筛查推进到真正的补绿选址）：

1. 叠加人口、建筑密度 / 住宅分布，给盲区加「需求」权重；
2. 补路网，用网络步行距离 / 时间或服务区分析代替直线距离；
3. 用坡度（`green.gdb/slope` 已备）、可建用地与规划条件筛候选地，再按需求和可达性排序；
4. 核实 OSM 公园是否开放、边界是否准确，更新数据年份；对重点盲区做现场核对。
