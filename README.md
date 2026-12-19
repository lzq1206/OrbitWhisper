# OrbitWhisper / AstroQuant 3D

OrbitWhisper 使用 Cesium 展示卫星目录，提供指定航天器的近距交会初筛和保险情景模拟。结果用于研究与人工复核。公开 TLE 缺少计算单次碰撞概率所需的不确定性信息，不能单独支持机动指令或商业报价。

---

## 1) Serverless 架构总览

1. **定时计算（GitHub Actions）**
   - 工作流：`.github/workflows/daily_compute.yml`
   - 每六小时 UTC 定时触发 + 手动触发
   - 安装依赖并执行 `python -m src.engine.json_generator`
2. **后端分析（Python 3.10+）**
   - ETL：`src/engine/data_pipeline.py`
   - 真实目录初筛使用 `src/engine/screening.py`，旧 `collision_math.py` 仅供模拟
   - 精算与生存分析：`src/engine/actuarial_model.py`（调用 `src/models/cox_survival.py`）
   - 产物生成：`src/engine/json_generator.py`
3. **静态托管（GitHub Pages）**
   - 输出到 `data/daily_report.json` 和 `data/daily_report.md`
   - 使用 `peaceiris/actions-gh-pages` 部署仓库根目录到 `gh-pages`
4. **3D 可视化前端**
   - 页面入口：`index.html`
   - 渲染逻辑：`app.js`
   - CesiumJS 负责地球/空间实体展示，ECharts 显示生存曲线

---

## 2) 数学与精算逻辑

### 2.1 交会筛查与概率

- 默认保护 ISS（25544）和天和核心舱（48274）。在 `src/engine/screening.py` 中调整 PROTECTED。每次针对当前目录预报 6 小时，不覆盖全体卫星两两组合，也不包含目录外碎片。
- 校验 TLE 行号、编号、校验和，接受相对报告时间在过去七天至未来一天的历元。排除已衰减、近地点低于 80 km 及传播失败的记录。阈值属于初筛配置，未做运营标定。
- 在 TEME 中用 SGP4 每 30 秒传播。先求相对运动线段到原点的最近距离，在 5 km 外留 4 km 曲率余量。对候选区间求相对位置与速度点积由负变正的根，输出窗口内局部极小值、UTC 时刻和相对速度。窗口边界、长时间伴飞、机动、过时轨道或同一段内多次极值均可能造成遗漏。
- 兼容字段 high_risk_events 表示近距候选，poc 为 null。hud_data.screening 记录覆盖、精化失败数与截止时间。零候选不证明安全。缺少真实目录时页面标记模拟模式，旧启发式分数只用于模拟。
- [NASA CARA 风险评估说明](https://www.nasa.gov/cara/step-2-close-approach-risk-assessment/)讨论了交会距离、尺寸与轨迹不确定性对 Pc 的影响。

#### 独立概率计算服务

运行 `uvicorn src.api.main:app --port 8001` 后可以发送以下合成验证案例。静态 Pages 不运行此服务。

```bash
curl -X POST http://localhost:8001/api/encounter/pc -H 'Content-Type: application/json' \
  -d '{"miss_m":[0,0],"covariance_m2":[[100,0],[0,100]],"combined_radius_m":5}'
```

该例 Pc 约为 0.117503。输入须在同一 TCA、同一正交交会平面中提供相对位置（米）、已合成的相对位置协方差（平方米，包含必要的互相关处理）和两目标硬体半径之和（米）。接口对二维高斯密度进行圆域积分，仅适合短时、近似直线、速度不确定性可忽略的交会。非正定或严重病态矩阵被拒绝，低于 1e-12 的结果返回 null 和 below_resolution。调用方负责输入来源、投影、适用性与校准。没有自动接入运营方 CDM。

### 2.2 生存分析与动态定价层
- 核心模型：Cox Proportional Hazards（`lifelines`）
- 失效概率：`PoF = 1 - S(12m)`，其中 `S(t)` 为生存函数
- 精算公式：
  - `EL = PoF × EA × LGF`
  - `PurePremium = EL × (1 + loading)`

### 2.3 动态轨道保险精算模型（新增 情景测算）
- **引擎拓展**：在 `src/ext_insurance/` 目录下引入了研究用的动态在轨碰撞保险模型。
  - **碎片激增效应 (`simulate_orbit_dynamics`)**：宏观演化 LEO 大环境下的撞击背景音 (`lam_orbit`)。
  - **规避机动残余概率 (`aerodynamic_maneuver_effect`)**：基于卫星高度（导致不同的大气密度变化）推算其开展避碰后依然面临的风险截面。
  - **极值巨灾损失 (`fit_gbma_threshold_model`)**：采用广义双项混合模型衡量超赔。
  - **连续马尔可夫准备金 (`solve_thiele_reserve`)**：使用 Thiele 微分测算当期卫星要求的健康资产准备金。
- **中国卫星精算赋能**：引擎在提取海量（3000+）现役卫星时，会自动校对 CelesTrak `satcat.csv` 目录下的所属国 (`OWNER`="PRC")。前端 UI 将为这部分重点资产动态渲染专有的情景“保险卡片”。

### 2.4 面板数据固定效应处理
- 在 `src/engine/actuarial_model.py` 中，`manufacturer` 和 `bus_type` 作为固定效应变量。
- 在 `src/models/cox_survival.py` 中通过 one-hot 哑变量编码（`pd.get_dummies(..., drop_first=True)`）引入模型。
- 这样可以在不改变 Cox 主体形式的情况下，控制不同平台/制造商的结构性差异。

---

## 3) 目录结构（新增 AstroQuant 3D 相关）

```text
OrbitWhisper/
├── .github/workflows/
│   └── daily_compute.yml
├── index.html
├── app.js
├── data/
│   └── daily_report.json             # 由工作流每天生成
├── src/
│   ├── engine/
│   │   ├── data_pipeline.py
│   │   ├── collision_math.py
│   │   ├── actuarial_model.py
│   │   └── json_generator.py
│   ├── models/
│   │   └── cox_survival.py
│   └── ...                           # 现有模块保持不变
└── tests/
```

---

## 4) 本地运行与验证

1. 安装依赖
```bash
python -m pip install -r requirements.txt
```

2. 生成日报 JSON
```bash
python -m src.engine.json_generator
```

3. 启动静态页面（本地预览）
```bash
python -m http.server 8000
# 打开 http://localhost:8000/
```

地球使用 [Cesium 1.120 内置 Natural Earth II](https://cesium.com/downloads/cesiumjs/releases/1.120/Build/Cesium/Assets/Textures/NaturalEarthII/) 的两张零级瓦片，近距离细节有限。Cesium、satellite.js 与 ECharts 仍依赖 CDN。页面先创建地球，再加载 catalog.json。默认仅为可见目标创建实体，未追踪目标的显示位置最多缓存 0.5 秒。后台每两分钟读取 version.json，详情按需读取 pricing 目录中的分片。发布时保持这些文件与日报版本一致。

TLE 文件在浏览器检查配对和传播，不会写入目录。图像解算与命名依赖 FastAPI。静态站未实现外部 orbitFeedUrl 轮询。保险计算包含合成损失、假定暴露额和模型参数，需历史赔付与失效数据校准。

4. 运行测试
```bash
python -m unittest discover tests
```

---

## 5) GitHub Actions 自动化说明

工作流文件：`.github/workflows/daily_compute.yml`

- 触发：
  - `schedule`: 每 6 小时一次（`00:00 / 06:00 / 12:00 / 18:00 UTC`）
  - `workflow_dispatch`: 手动触发
- 步骤：
  1. **collect-real-tles**：通过 CelesTrak NORAD 元素接口拉取真实 TLE（参考 Skyfield 官方文档的下载方式：`https://rhodesmill.org/skyfield/earth-satellites.html#downloading-satellite-elements`，以及 `https://celestrak.org/NORAD/elements/`）
  2. **compute-and-deploy**：运行 `src.engine` 计算并生成 JSON/Markdown
  3. 发布仓库根目录到 `gh-pages`（网页随仓库改动自动更新）

---

## 6) 外部数据源接入建议（后续）

- 物理/轨道层：CelesTrak、CelesTrak CDM
- 环境层：NOAA F10.7/Kp
- 资产层：ESA DISCOS / Seradata（或内部资产台账）

当前代码将这些来源预留为可替换的 ETL 接口，先确保仓库在无外部密钥时也能稳定运行。
