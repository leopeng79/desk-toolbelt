# 开发者笔记（Desk Toolbelt）

面向想改代码、加功能或做二次开发的读者。用户向的说明见 [README.zh-CN.md](../README.zh-CN.md)。

## 1. 技术栈与设计取舍

- **Python 3.14 + Tkinter + Pillow**，PyInstaller 打成单个 exe（`--onefile --windowed`）。
- 不用 Qt / Electron：整个工具集的核心诉求是「小、快、绿色」——单文件约 21 MB、空闲内存约 90 MB、冷启动约 2 秒；Qt 方案体积和内存都会大一个量级。
- 界面几乎全部**自绘**（Canvas 控件、菜单、按钮、工具栏），不依赖系统主题，所以三套配色和皮带款式可以整套联动。
- 平台相关能力（全局热键、剪贴板监听、托盘、DPI、显示器工作区、抓屏排除）全部集中在 `winapi.py`，用 `ctypes` 调 Win32 API；其余模块不直接碰 `ctypes`。

## 2. 模块地图

| 文件 | 职责 |
| --- | --- |
| `app.py` | 入口与总控：主窗口、六个页面切换、设置菜单树、托盘、全局热键、剪贴板监听、`--selftest`。 |
| `calc_engine.py` | 算式求值：`ast` 白名单求值（不用 `eval`），变量、`ans`、百分比、日期运算、`sum/avg/max/round/sqrt` 等函数，全角字符归一化。 |
| `units.py` / `converter.py` | 12 个类目的单位表与换算公式（温度用仿射换算）；换算面板与历史。 |
| `store.py` | SQLite 存储（稿纸、剪贴板索引、设置）。列表查询不拉全文（`preview` 列）；>64 KB 文本外置 `data/big-text/`；>30 天归档到 `data/clipboard-archive/`；启动时把旧中文目录自动改名为英文目录。 |
| `cliplist.py` | 剪贴板自绘虚拟列表：只画视口内的行，缩略图按需加载并缓存（最多 60 张）。 |
| `screenshot.py` | 抓屏（含多屏）、框选遮罩、长截图拼接；`save_shot()` 统一命名 `Screenshot_YYYYMMDD-HHMMSS.png`。 |
| `annotate.py` | 标注编辑器：画笔/直线/箭头/矩形/椭圆/五角星/三角/对勾/叉号/文字，撤销重做、旋转、保存/另存为/复制/贴图。 |
| `board.py` / `shapes.py` | 白板覆盖层与绘图基元；白板擦通过重抓底图恢复真实桌面像素。 |
| `magnifier.py` | 跟随鼠标的放大镜：`SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE)` 从抓屏排除自己；空闲降到约 5 fps。 |
| `pinwin.py` / `saveas.py` / `about.py` | 贴图窗口、另存为对话框、关于窗口。 |
| `widgets.py` | 自绘控件库：`PillButton` / `DropButton`（按文字实际宽度自适应）、`IconButton`、`MacMenu`（多屏夹边、子菜单翻边、避开祖先菜单）、提示条等。 |
| `toolbelt.py` | 皮带工具栏：六张卡片 + 拿起/放下/摇晃状态机（单一 16ms tick，无动画时不跑定时器）。 |
| `i18n.py` + `langs/` | 多语言：源语言为简体中文，`_T("中文")` 即 key；回退链 当前语言 → 英文 → 原文。 |
| `meta.py` | 名称、版本号、关于里的版本说明与模块清单。 |
| `make_icon.py` / `build.py` | 从 `assets/logo_src.png` 生成图标；PyInstaller 打包。 |

## 3. 主题与样式联动

- 所有颜色集中在 `widgets.C` 字典；切换风格时原地更新 `C` 的键值，再重建界面（`App._set_theme` → `_rebuild_ui`）。
- 三套风格定义在 `widgets.THEMES`：`light`（浅色·白皮带）、`dark`（深色·炭黑皮带）、`classic`（经典·棕皮带）。
- `C["belt"]` 决定 `toolbelt.BELT_STYLES` 用哪套皮带（白/棕/深色）。
- **改配色一律从 `C` 读取，不要硬编码色值**；硬编码会导致深色主题下看不清。

## 4. 多语言

- 新增界面文案：写 `_T("简体中文原文")`，然后在 `langs/en.py` 补英文（`en` 是全量基准），繁体 `langs/zh_hant.py` 可用 zhconv 离线批量转换后提交；其余语言缺失时自动回退英文。
- 模块级常量不要调用 `_T()`，只在真正显示时翻译（否则切换语言后不会更新）。
- `LANGS` 按各语言本地名称（NFKD + casefold）排序；默认偏好是 `"auto"`，`winapi.system_langid()` 取 `kernel32.GetUserDefaultUILanguage`，中文子语言 1/3/5（台港澳）映射到繁体。
- 界面字体由 `i18n.resolve_ui_font()` 按语言挑选（日/韩/泰/繁体各有候选字体）。

## 5. 菜单（`MacMenu`）要点

- `popup(x, y, anchor=...)` 按 `anchor` 所在显示器的工作区夹取（`winapi.monitor_work_area`），**不要用 `winfo_screenwidth()` 夹多屏菜单**。
- 子菜单落点 `_sub_origin(w, h, item_y)`：默认贴父菜单右缘；右边放不下翻左；底部放不下上移；并且优先选**不压住任何祖先菜单**的一侧（解决三级子菜单盖住主菜单）。
- 菜单打开期间只有一个 28ms 的看门狗定时器 `_watch_tick`：按屏幕坐标分发悬停高亮、处理全局鼠标按下（点外面收菜单）、兜底收起（主窗口不可见 / 前台切走 / 父菜单已关）。

## 6. 数据与绿色便携

- `store.app_dir()`：打包运行取 exe 所在目录，源码运行取 `src/` 所在目录；数据目录 `app_dir()/data`。
- 只有 `data` 写不进去（例如放在只读目录）才回退 `%LOCALAPPDATA%\Desk Toolbelt`。
- 开机自启 = 在用户「启动」文件夹创建 `.lnk`（`pylnk3`），不写 `Run` 注册表键。
- 目录结构：`data/data.db`、`data/clipboard-images/`、`data/big-text/`、`data/clipboard-archive/`、`Screenshots/`。
- 旧版中文目录迁移在 `Store._migrate_dirs()`（幂等）与 `App._shot_dir()`；改目录名时记得同步迁移逻辑和 `dev` 测试。

## 7. 构建与自检

```bash
pip install -r src/requirements-dev.txt
python src/build.py            # -> dist/Desk Toolbelt.exe
dist\"Desk Toolbelt.exe" --selftest   # 静默自检，写 data\selftest.log，全过返回 0
```

- `--selftest` 共 9 项：主界面搭建、页面数量、托盘、设置菜单弹出、预热、功能清单、绿色便携、界面风格切换、多语言切换。
- 打包版 `--selftest` 曾经在切换主题重建界面时崩在 `tcl86t.dll`：原因是重建期间 Text `<Configure>` 触发占位提示逻辑重入。现在 `_rebuild_ui` 用 `self._rebuilding` 保护，`_on_txt_configure` 在重建时直接返回，占位提示只读 `_ph_hidden` 标志，不要在 Configure 回调里调用 `update_idletasks()` / `bbox()`。
- 任务栏图标：只调用 `wm iconbitmap` 时窗口**类**图标仍是 Tk 默认羽毛；`winapi.set_window_icon(hwnd, ico)` 通过 `SetClassLongPtrW(-14 / -34)` 同时设置类图标。

## 8. 测试约定

- `tests/test_core.py`：不需要窗口（计算引擎、单位换算、多语言词表、目录迁移）。
- `tests/test_menus.py`：用打桩的显示器布局（主屏 + 左右副屏）验证菜单定位与子菜单翻边；窗口移到屏幕外。
- `tests/test_app_logic.py`：隐藏窗口下验证保存、结果列、锁定、剪贴板点击、搜索、置顶。
- 离屏技巧见 `tests/dev_quiet.py`：把窗口挪到屏幕外，并把 `winfo_screenwidth/height` 报大，骗过「窗口不出屏」的钳制逻辑。
- CI（`.github/workflows/ci.yml`）在 `windows-latest` 上跑 pyflakes、三个测试脚本和 `--selftest`。

## 9. 常见坑

- **Tk 回调重入**：`<Configure>`、`after` 回调里避免做会触发布局重排的同步调用（`update_idletasks`、`bbox`），必要时用标志位守卫。
- **多屏坐标**：一律用屏幕坐标（`winfo_rootx/y`、`GetCursorPos`）计算，不要用相对窗口坐标夹屏幕。
- **裁剪文字**：自绘控件宽度要按 `font.measure(text)` 计算（参考 `PillButton._natural_width`），不要写死宽度，否则英文/德文文案会被截断。
- **PyInstaller 与动态导入**：`langs` 是运行时按语言动态导入的包，打包必须加 `--collect-submodules langs`。
- **单实例**：用命名 Mutex；第二个实例通过命名事件唤醒第一个实例后退出。

## 10. 后续计划

- macOS 支持：需要把 `winapi.py` 里的抓屏、剪贴板、热键、托盘、窗口置顶拆成平台后端（Quartz / AppKit / pynput 等）。
- 更多语言词条补齐：目前英文、简体中文、繁体中文为全量，其余 11 种覆盖核心界面。
