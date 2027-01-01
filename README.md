# 化工厂流程模拟与布置系统 · Python 里程碑 4

## 启动
1. 安装 Python 3.10 或更高版本（首次使用）。
2. 首次安装依赖：双击 `run_windows.bat`（会显示终端并安装 `requirements.txt`）。
3. 日常启动（推荐）：双击项目根目录的 **`化工厂模拟器.exe`**。
   这是无控制台窗口的启动器，会自动查找 Python 3 + PySide6 并运行 `main.py`，
   应用图标为 `assets/icon.ico`。
4. 开发调试也可以在项目目录执行：
   `pip install -r requirements.txt`
   `python main.py`

## 图标与启动器
- `assets/icon.ico`：应用窗口和 `化工厂模拟器.exe` 的图标；`assets/icon.png` 为源图。
- `化工厂模拟器.exe`：无控制台窗口的启动器，自动查找 Python 3 + PySide6 后运行 `main.py`。
  源码在 `tools/launcher.cs`，可用文件头注释中的 `csc` 命令重新编译。

## 本版本更新（基于已验证的里程碑 3）
- 保留简体中文 UI、设备库、画布、属性面板、管线连接、项目保存/打开、图片自动刷新和唯一图片路径规则。
- 新增 `asset_vocabulary.json`：覆盖设备库全部 190 个条目，包含中文标准名称、英文名称、行业别名、常见缩写、设备分类、分组、类型和规格。
- 图片文件名识别支持中英文、常见行业缩写及部分化学品英文名/分子式，例如 `离心泵_现场.jpg`、`centrifugal_pump.jpg`、`PHE_plate_heat_exchanger.png`、`氢氧化钠_NaOH.png`。
- 文件名归一化会忽略大小写、空格、下划线、连字符和常见标点。
- 图片匹配采用“精确文件名 > 完整别名包含 > 较短名称包含”的评分方式；设备图片目录只提供弱提示，不能单独决定匹配。
- 设置匹配最低分数；没有充分关键词证据时不猜测、不拿同类设备照片顶替。
- 匹配过程排除已分配照片和占位图，保持一张图片最多分配给一个设备条目。
- 每次刷新资源会生成 `asset_match_audit.csv`，记录图片路径、匹配方式、分数和命中词，方便人工复核。
- 新增独立匹配模块 `asset_matcher.py` 和离线测试 `test_asset_matcher.py`。

## 图片命名建议
建议采用“中文名_英文名_型号/视角”的命名方式，例如：
- `离心泵_centrifugal_pump_front.jpg`
- `板式换热器_plate_heat_exchanger.jpg`
- `袋式除尘器_baghouse.jpg`
- `科里奥利质量流量计_Coriolis_flowmeter.png`

图片放入对应的 `assets/equipment/` 子目录后，点击“刷新图片资源”即可重新扫描。若文件名包含多个设备别名，程序会按匹配分数和未使用资源进行分配；建议一张图只描述一种设备。

## 图片资产（本次替换）
- 190 个条目均已换用检索图库照片，位于 `assets/equipment/photos/`，命名为
  `序号_中文名_英文名.jpg`，与 `equipment_catalog.json` 条目一一对应。
- `equipment_catalog.json` 的 `image` 已指向新照片，`image_status` 为
  `uploaded-photo`，启动和点击“刷新图片资源”时优先加载，190 张路径均唯一。
- 原 `assets/equipment/placeholders/` 与旧设备照片保留未删除，作为回退备份；
  新照片启用后不再被目录引用。
- `image_replacement_mapping.csv` 逐条记录“原图片路径 → 新图片路径”，便于回退核对。
- 每张图片的检索词、来源链接和尺寸见
  `D:\work\化工厂模拟器设备图库_190种\设备图片索引.xlsx`。

## 运行测试
在项目目录执行：
`python -m unittest -v test_asset_matcher.py`

## 重要说明
- 当前图片匹配为可解释的本地关键词/别名评分，不是视觉识别模型；它读取图片文件名和目录，不会自动理解照片画面内容。
- 如果照片名称过于通用（例如 `IMG_001.jpg`），程序不会猜设备类型，应先重命名。
- 当前流程检查仍是概念性连接与设备统计，不是严格的物理过程求解器；尚未实现物料衡算、能量衡算、相平衡或反应动力学。
