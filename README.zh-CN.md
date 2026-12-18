<div align="center">

<img src="docs/images/logo.png" alt="Desk Toolbelt logo" width="120" />

# Desk Toolbelt

**A Handy Toolkit for Your Desktop · 随手可用的桌面工具箱**

一个轻量、绿色便携的 Windows 桌面工具箱：把六个常用小工具挂在同一条皮带上——实时求值的计算稿纸、单位换算、点击即粘贴的剪贴板历史、截图套件、白板与放大镜。无需安装、不写注册表、不联网、无账号。单个 exe，14 种语言，3 套界面风格。

[English](README.md) · [功能](#功能一览) · [快速开始](#快速开始) · [使用方法](#使用方法) · [从源码构建](#从源码构建) · [更新日志](CHANGELOG.md)

![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-2563EB)
![Python](https://img.shields.io/badge/python-3.14%2B-3776AB?logo=python&logoColor=white)
![UI](https://img.shields.io/badge/UI-Tkinter-3776AB)
![Portable](https://img.shields.io/badge/portable-no%20registry-6B7280)
![Languages](https://img.shields.io/badge/languages-14-8B5CF6)
![License](https://img.shields.io/badge/license-MIT-green)

</div>

![Desk Toolbelt 演示 — 六个工具、实时计算、单位换算、剪贴板、截图、白板、放大镜、主题与语言](docs/images/desk-toolbelt-demo.gif)

## 为什么是 Desk Toolbelt

零碎的桌面小事，往往要开五个软件、看五个托盘图标、记五个不同的存放位置。Desk Toolbelt 把这些小事放到**同一条皮带**上：需要哪个工具就「拿起来」用，用完「放回去」。所有数据都在本机、都在一个文件夹里，拷到 U 盘就能带走。

- **算个账不用开计算器** —— 直接写 `1299 + 249 + 89`、`1299 * 0.08` 或 `ans * 0.12`，每敲一行实时出结果；勾选几行就只合计这几行；锁定稿纸防止算好的数被误改。
- **单位换算一次联动** —— 摄氏温度输入 `100`，华氏、开氏、兰氏同屏出结果；12 个类目，温度采用仿射换算。
- **真正用得上的剪贴板历史** —— 文字、图片、文件都保留，支持搜索、置顶、近 7 天 / 近 30 天筛选；点一下条目，内容直接粘贴回你刚才正在编辑的窗口。
- **截图之后的活一起干了** —— `F1` 框选（双击直接截窗口）、`F2` 长截图、`F3` 贴图、`F4` 全屏；标注编辑器里画笔、箭头、矩形、文字一应俱全，不用再开图片软件。
- **整块屏幕都是白板** —— 直接在桌面画面上板书，白板擦是真擦（露出底下的桌面像素，不是涂白），画完保存。
- **跟着鼠标走的放大镜** —— 实体镜片样式，划到哪放大到哪；滚轮切 2× / 4× / 8×，`Ctrl`+滚轮改镜片大小，镜片不会拍到自己。
- **绿色便携、不留痕迹** —— 单个 exe，设置和历史都在旁边的 `data\`；开机自启只在启动文件夹放一个快捷方式（不写注册表、不写 AppData）。整个文件夹拷到另一台电脑就能直接用。
- **说你的语言** —— 14 种语言，首次启动跟随 Windows 显示语言，随时可切；三套界面风格，顶部皮带款式与颜色跟着一起换。

## 名字的由来

**Toolbelt（工具腰带）** 是干活时把工具挂在手边的那条腰带：每样工具都有自己的挂环，要用时拿起来，用完放回去。Desk Toolbelt 的顶栏就是一条带金属扣环和缝线的皮带，挂着六张工具卡片——鼠标滑上去，卡片像被「拿起来」（上提、轻微侧倾、投影变淡）；鼠标离开，像自然「放下」后左右摇晃两下再稳住。

## 功能一览

| | |
| --- | --- |
| **计算稿纸** | 逐行算式实时求值：四则运算、括号、变量、`ans`、百分比、日期运算；合计可全部或只算勾选行；锁定、重命名、导出 `.txt`，多张稿纸带历史栏。 |
| **单位换算** | 12 个类目：长度、重量、面积、体积、压力、功率、温度、时间、角度、电容、速度、数据存储；任意一栏输入其余自动更新，右栏保留换算历史。 |
| **剪贴板** | 文字 / 图片 / 文件历史，自绘虚拟列表只画可见行，几千条也不卡；搜索、置顶、定位文件、删除、近 7 天 / 近 30 天、清理助手、按月自动归档；点击条目直接粘贴回切换前的窗口。 |
| **截图** | `F1` 矩形框选（双击截当前窗口）、`F2` 长截图拼接、`F4` 全屏（多屏一起）、`F3` 贴图钉屏；标注器含画笔 / 直线 / 箭头 / 矩形 / 椭圆 / 五角星 / 对勾 / 叉号 / 文字，撤销重做、旋转、保存 / 另存为。 |
| **白板** | 全屏覆盖层，直接在桌面上板书；白板擦露出原始桌面像素；8 种颜色、5 档粗细、5 档字号、不限步数撤销重做；板书存到 `Screenshots\`。 |
| **放大镜** | 跟着鼠标走的实体镜片；滚轮切 2× / 4× / 8×，`Ctrl`+滚轮改镜片大小；从抓屏里排除自己；鼠标不动时自动降到约 5fps。 |
| **皮带工具栏** | 六张悬挂式工具卡片，带拿起 / 放下动画；三套界面风格：浅色·白皮带、深色·炭黑皮带、经典·棕皮带。 |
| **14 种语言** | 简体中文、繁體中文、English、Deutsch、Français、Español、Português、日本語、한국어、ไทย、Bahasa Melayu、Filipino、Bahasa Indonesia、Tiếng Việt；默认跟随系统，按本地名称排序。 |
| **懂规矩的菜单** | 自绘菜单永远弹在鼠标所在那块屏；靠近屏幕边缘自动翻向另一侧；三级子菜单并排展开，不压住主菜单。 |
| **全局快捷键** | `F1`–`F4` 截图、`F3` 贴图、`Ctrl+Alt+M` 放大镜、`Alt+1`–`Alt+6` 切工具、`Ctrl+1`–`Ctrl+9` 粘贴剪贴板第 1–9 条；全部可改，带冲突检测。 |
| **托盘与单实例** | 常驻通知区域；关闭可最小化到托盘；重复启动只会把已有窗口叫到前面。 |
| **便携与隐私** | 无安装程序、不写注册表、不写 AppData；数据都在 exe 旁的 `data\`（仅目录只读时才回退到 `%LOCALAPPDATA%\Desk Toolbelt`）。 |

<p align="center">
  <img src="docs/images/screenshot-calc.png" alt="计算稿纸 — 逐行实时求值" width="49%" />
  <img src="docs/images/screenshot-clipboard.png" alt="剪贴板历史 — 搜索、置顶、点击即粘贴" width="49%" />
</p>
<p align="center">
  <img src="docs/images/screenshot-converter.png" alt="单位换算 — 一处输入全部联动" width="49%" />
  <img src="docs/images/screenshot-screenshot.png" alt="截图 — 框选、长截图、贴图、全屏" width="49%" />
</p>
<p align="center">
  <img src="docs/images/screenshot-dark-languages.png" alt="深色主题与语言菜单" width="66%" />
</p>

## 平台支持

| 平台 | 状态 | 说明 |
| --- | --- | --- |
| Windows 10 / 11 (x64) | 支持 | [Releases](https://github.com/leopeng79/desk-toolbelt/releases) 页提供绿色便携 zip；源码运行需 Python 3.14+。 |
| Windows on ARM | 未测试 | 理论可在兼容层运行，未正式测试。 |
| macOS | 计划中 | 界面是 Tkinter，但截屏、剪贴板、快捷键、托盘目前依赖 Win32 API。 |
| Linux | 暂不考虑 | 同 macOS。 |

## 快速开始

### 方式一：下载现成版本

1. 打开 [Releases](https://github.com/leopeng79/desk-toolbelt/releases)，下载 `Desk-Toolbelt-v3.2-win64-portable.zip`。
2. 解压到任意位置——`D:\Tools\Desk Toolbelt`、U 盘、同步盘都行。
3. 双击 `Desk Toolbelt.exe`。首次运行会在旁边自动建好 `data\` 和 `Screenshots\`。

> **说明**
> - 不写注册表、不写 AppData；要卸载，删掉整个文件夹即可。
> - 换电脑想带走稿纸、剪贴板历史和设置：把 `data\` 和 `Screenshots\` 跟 exe 一起拷过去。
> - 从 v3.1 及更早版本升级：旧的中文数据文件夹（`data\剪贴板图片`、`data\大文本`、`data\剪贴板归档`、`截图\`）会在首次启动时自动改名为英文名，数据不丢。
> - 发布包内附 `使用说明.txt`（详细中文使用手册）。

### 方式二：从源码运行

```bash
git clone https://github.com/leopeng79/desk-toolbelt.git
cd desk-toolbelt
pip install -r src/requirements.txt
python src/app.py
```

需要 Windows 上的 Python 3.14+（python.org 安装包自带 Tkinter）。依赖：`Pillow`、`pystray`、`pylnk3`。

## 使用方法

### 快捷键

| 快捷键 | 作用 |
| --- | --- |
| `F1` | 矩形截图（选区里双击直接截当前窗口） |
| `F2` | 长截图（框选后滚动页面，按 `空格` / `回车` 抓下一屏并自动拼接） |
| `F3` | 贴图钉屏（先取剪贴板图片，再取 Screenshots 里最近一张） |
| `F4` | 全屏截图（多显示器一起截） |
| `Ctrl+Alt+M` | 开 / 关放大镜（滚轮切倍数，`Ctrl`+滚轮改镜片大小，右键或 `Esc` 收起） |
| `Alt+1` … `Alt+6` | 切换到 计算稿纸 / 单位换算 / 剪贴板 / 截图 / 白板 / 放大镜 |
| `Ctrl+N` | 新建稿纸 |
| `Ctrl+Shift+C` | 复制当前稿纸的结果 |
| `Ctrl+1` … `Ctrl+9` | 粘贴剪贴板第 1–9 条（最近的在最前） |
| `Ctrl+Q` | 退出 |

都可以在 菜单 → **快捷键 → 快捷键设置…** 里修改；与其他软件冲突时会提示。

### 计算稿纸小贴士

- 行首写 `#` 是标题行，不参与计算。
- `ans` 代表上一行的结果；`price = 1299` 这样的变量可以在下面继续用。
- 勾选行左侧的复选框，**合计**就只算勾选的行；全部不勾则合计全部。
- 锁图标 = 当前稿纸只读；铅笔 = 重命名；软盘 = 导出带结果与合计的 `.txt`。

### 剪贴板小贴士

- 点一下条目会**复制并粘贴**回切换前正在编辑的窗口，不用再按 `Ctrl+V`；不想要可在 菜单 → **系统 → 点击条目直接粘贴** 关掉。
- 每条记录右侧有独立的置顶（置顶的不被清理 / 归档）、定位文件、删除按钮。
- 密码管理器等标记为「不要记录」的内容会被自动跳过。
- 超过 64KB 的大文本单独存到 `data\big-text\`，库里只留引用；超过 30 天的非置顶记录归档到 `data\clipboard-archive\clipboard-archive-YYYY-MM.txt`。
- 筛选行右侧的垃圾桶按钮：清理 7 / 30 / 90 天前、清空全部（保留置顶）、打开剪贴板文件夹。

### 菜单

- **菜单 → 外观** —— 界面风格（浅色·白皮带 / 深色·炭黑皮带 / 经典·棕皮带）、窗口置顶、关闭时最小化到托盘。
- **菜单 → 语言** —— 跟随系统（自动识别）或 14 种语言任选；立即生效并记住选择。
- **菜单 → 保存位置** —— 自定义截图 / 白板 / 贴图的存放文件夹。
- **菜单 → 系统** —— 开机自动启动（启动文件夹快捷方式）、记录剪贴板、点击条目直接粘贴、最多保留条数、自动清理、打开数据文件夹、清空剪贴板历史。
- **菜单 → 快捷键** —— 快捷键设置… / 恢复默认快捷键。

## 界面风格

三套完整主题；切换时界面配色和顶部皮带款式、颜色一起联动。

| 风格 | 观感 |
| --- | --- |
| **浅色 · 白皮带** | 明亮的纸张感界面 + 白色缝线皮带。 |
| **深色 · 炭黑皮带** | 深炭灰界面 + 深色皮带。 |
| **经典 · 棕皮带** | 浅色界面 + 棕色皮革皮带。 |

<p align="center">
  <img src="docs/images/screenshot-dark.png" alt="深色 · 炭黑皮带下的计算稿纸" width="66%" />
</p>

## 数据放哪（绿色便携）

Desk Toolbelt 生成的所有内容都在 exe 旁边：

```text
Desk Toolbelt\
├─ Desk Toolbelt.exe
├─ data\
│  ├─ data.db                 稿纸 + 剪贴板索引 + 设置（SQLite）
│  ├─ clipboard-images\       剪贴板图片（原图 + 缩略图）
│  ├─ big-text\               超过 64KB 的剪贴板文本（按内容哈希命名）
│  ├─ clipboard-archive\      超过 30 天的记录：clipboard-archive-YYYY-MM.txt
│  ├─ selftest.log            --selftest 自检日志
│  └─ error.log               仅出错时生成
└─ Screenshots\               截图、白板板书、贴图、另存为的文件
```

- 截图文件夹可在 **菜单 → 保存位置** 里改到别处；`data.db` 始终留在 exe 旁边。
- **备份**：整个文件夹复制走。**卸载**：删掉整个文件夹。
- **换电脑**：整个文件夹拷过去，双击 exe；之前开过「开机自动启动」的话，到 **系统** 里重新勾一次。
- 新版本首次启动会把旧数据库自动备份为 `data.db.bak-v旧版本号`。

## 从源码构建

```bash
pip install -r src/requirements-dev.txt
python src/build.py        # -> dist/Desk Toolbelt.exe（单文件绿色版）
```

`build.py` 先用 Pillow 从 `src/assets/logo_src.png` 重新生成图标，再调用 PyInstaller（`--onefile --windowed`，收集 `langs` 包），产物输出到 `dist\`。

## 测试

```bash
python src/app.py --selftest          # 9 项内置自检（界面、托盘、菜单、绿色便携、主题、多语言）-> data/selftest.log
python tests/test_core.py             # 计算引擎、单位换算、多语言词条、数据目录迁移
python tests/test_app_logic.py        # 离屏窗口应用测试：保存、结果列、锁定、剪贴板、搜索、置顶
python tests/test_menus.py            # 多屏菜单定位与子菜单翻边
python -m pyflakes src/*.py src/langs/*.py tests/*.py
```

界面测试会把窗口移到屏幕外，不会在桌面上闪。发布包也是用 `--selftest` 验收的：全部通过时退出码为 `0`，`data\selftest.log` 里是 9 行 `OK`。

## 项目结构

```text
desk-toolbelt/
├─ src/
│  ├─ app.py               入口、主窗口、各页面、菜单、托盘、快捷键接线
│  ├─ calc_engine.py       安全的算式求值器（变量、ans、日期、格式化）
│  ├─ converter.py         单位换算面板与历史
│  ├─ units.py             12 个单位类目与换算公式
│  ├─ cliplist.py          自绘虚拟剪贴板列表（只画视口）
│  ├─ store.py             SQLite 存储、剪贴板归档、大文本文件、目录迁移
│  ├─ screenshot.py        抓屏、框选、长截图拼接
│  ├─ annotate.py          截图标注编辑器
│  ├─ board.py / shapes.py 白板覆盖层、白板擦与绘图基元
│  ├─ magnifier.py         跟随鼠标的放大镜
│  ├─ pinwin.py            贴图窗口
│  ├─ saveas.py            另存为对话框（PNG / JPEG / WEBP / BMP / GIF）
│  ├─ widgets.py           自绘控件：按钮、胶囊、下拉、macOS 风格菜单
│  ├─ toolbelt.py          皮带工具栏与拿起 / 放下动画
│  ├─ i18n.py, langs/      多语言词条表（en 为全量基准，共 14 种语言）
│  ├─ winapi.py            ctypes 封装的 Win32 能力：热键、剪贴板、托盘、DPI、显示器工作区
│  ├─ meta.py              名称、版本、关于里的版本说明
│  ├─ about.py             关于对话框
│  ├─ make_icon.py         图标生成（assets/logo_src.png -> icon.ico / png）
│  ├─ build.py             PyInstaller 打包脚本
│  ├─ assets/              icon.ico、icon.png、icon64.png、logo_src.png
│  └─ requirements*.txt
├─ tests/                  test_core.py、test_app_logic.py、test_menus.py、dev_quiet.py
├─ docs/
│  ├─ DEVELOPMENT.zh-CN.md 开发者笔记（中文）
│  └─ images/              README 用到的 logo、截图、演示 GIF 与海报
├─ .github/workflows/ci.yml  Windows CI：pyflakes、测试、--selftest
├─ CHANGELOG.md
├─ LICENSE (MIT)
├─ README.md
└─ README.zh-CN.md
```

## 注意事项与已知限制

- **目前仅支持 Windows。** 剪贴板历史、全局热键、托盘、抓屏和放大镜都依赖 Win32 API；macOS 支持在路线图上。
- **管理员窗口。** 目标程序以管理员身份运行时，非管理员权限的 Desk Toolbelt 无法向它模拟输入，点击粘贴和热键可能无效；需要的话以管理员身份运行 Desk Toolbelt。
- **剪贴板图片只在本地。** 程序不发起任何网络请求，不上传任何数据。
- **多语言覆盖度。** 英文与简体中文词条完整，繁体中文同样完整；其余语言覆盖核心界面，缺失词条自动回退英文、再回退原文。
- **长截图** 依赖页面随鼠标滚轮滚动且画面连续；吸顶导航之类的元素可能在拼接图里重复出现。
- **贴图与白板产物** 以 PNG 存在 `Screenshots\`，不进剪贴板历史。

## 更新日志与版本管理

Desk Toolbelt 遵循 [语义化版本](https://semver.org/lang/zh-CN/)。每个版本的主要变化记录在 [CHANGELOG.md](CHANGELOG.md)（Keep a Changelog 格式），预编译版本见 [Releases](https://github.com/leopeng79/desk-toolbelt/releases)。

## 参与贡献

欢迎提 Issue 和 PR。提交代码前请先运行 `python -m pyflakes src/*.py src/langs/*.py tests/*.py`、`tests/` 下的测试脚本以及 `python src/app.py --selftest`。新增界面文案请统一写成 `_T("简体中文原文")`，并在 `src/langs/en.py`（以及尽可能多的语言表）里补上译文，保证各语言都能正常显示。

## 许可

[MIT](LICENSE) © 2026 leopeng79
