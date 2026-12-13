# 尺规作图

基于 Python + Tkinter 的交互式尺规作图程序，只用无刻度直尺与圆规。

![icon](data/icons/ruler-compass.svg)

## 运行

不安装，在项目目录直接跑：

    python3 ruler_compass.py

依赖：Python 3 + Tkinter（Ubuntu 下需 `sudo apt install python3-tk`）。

## 安装（可选）

安装成桌面应用，出现在应用菜单里：

    cmake -B build
    cmake --install build --prefix <安装前缀>

`<安装前缀>` 由你决定，不写则默认 `/usr/local`（通常需要 `sudo`）。常见选择：

| 前缀         | 作用范围                     | 是否需要 sudo |
| ------------ | ---------------------------- | ------------- |
| `~/.local`   | 仅当前用户                   | 否            |
| `/usr/local` | 整台机器（默认）             | 是            |
| `/usr`       | 系统级（大多数系统中不推荐） | 是            |

安装后，文件按前缀落到标准子目录：

    <前缀>/bin/ruler-compass
    <前缀>/share/applications/ruler-compass.desktop
    <前缀>/share/icons/hicolor/scalable/apps/ruler-compass.svg

若 `ruler-compass` 提示找不到命令，把对应 `bin` 目录加入 `PATH`，例如：

    echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
    source ~/.bashrc

卸载（逐条删除本次安装的文件）：

    xargs -a build/install_manifest.txt rm -f

### 打包为 `.deb`

如果你想为本项目生成 `.deb` 安装包，只需执行：

    cmake -B build
    cd build
    cpack

生成的安装包位于 `build/` 目录下（例如 `ruler-compass_1.1.0_amd64.deb`）。
以 ruler-compass_1.1.0_amd64.deb 为例的安装命令（会自动处理 `python3` 和 `python3-tk` 依赖）：

    sudo apt install ./ruler-compass_1.1.0_amd64.deb

## 工具

- **点**：点击放置自由点
- **直线**：依次点两点作直线（无限延伸）。（**提示**：右键此按钮，可选择“作直线并高亮线段”）
- **圆规**：点两处量取张角；若两端吸附到已有点，圆的半径动态绑定这些点，点动圆动；若两端都是临时位置，半径固化
- **高亮**：依次点击两点，高亮它们之间的线段或弧段。（如果这两点同时处于多条曲线上，会提示你手动选择想高亮哪一条）
- **移动**：拖动自由点，依赖对象实时联动
- **删除**：点击删除点、曲线或高亮段，依赖对象级联清理
- **视图**：拖动平移、滚轮缩放（任何工具下滚轮都可用）

## 特性

- **交点自动生成**：任意两条曲线相交处自动出现交点，拖动时实时跟随，暂时不相交则隐藏、恢复即复原
- **线段/弧段高亮**：可高亮两点之间的线段或圆弧。高亮段完美支持动态几何——如果拖动点导致断开，高亮会自动隐藏，拉回后自动恢复；拖动点改变线段时高亮也会自动拉伸。
- **吸附分级**：点吸附半径大（亮黄圈+十字），曲线吸附半径小（橙色方框），避免误吸
- **撤销 / 重做**：`Ctrl+Z` / `Ctrl+Y`（或 `Ctrl+Shift+Z`），最多 50 步
- **`Esc` 取消当前操作**：清除待选对象、圆规量取状态、高亮操作
- **按住 `Shift` 临时禁用吸附**

## 目录结构

    .
    ├── ruler_compass.py          # 主程序（单文件）
    ├── CMakeLists.txt            # 安装规则
    ├── README.md
    ├── LICENSE
    ├── data/
    │   ├── ruler-compass.desktop # 桌面入口
    │   └── icons/
    │       └── ruler-compass.svg # 图标
    └── .gitignore

## 许可

本项目基于 [MIT License](LICENSE) 发布。