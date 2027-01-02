# 尺规作图

基于 Python + Tkinter 的交互式尺规作图程序，只用无刻度直尺与圆规。

![icon](data/icons/ruler-compass.svg)

## 运行

不安装，在项目目录直接跑：

    python3 ruler_compass.py

依赖：Python 3 + Tkinter（Ubuntu 下需 `sudo apt install python3-tk`）。

## 安装

### 🌟 方式一：通过 APT 源安装（推荐，支持自动更新）（仅限Ubuntu、Debian等Debian系发行版）

你可以将本项目的官方软件源添加到你的 Ubuntu/Debian 系统中，以后即可通过 `apt upgrade` 自动更新：

```bash
# 1. 导入签名公钥
curl -sSL https://Zhou-Xiran.github.io/ruler-compass/public.key | sudo gpg --dearmor -o /usr/share/keyrings/ruler-compass.gpg

# 2. 添加 APT 源
echo "deb [signed-by=/usr/share/keyrings/ruler-compass.gpg] https://Zhou-Xiran.github.io/ruler-compass/ ./" | sudo tee /etc/apt/sources.list.d/ruler-compass.list

# 3. 更新并安装
sudo apt update
sudo apt install ruler-compass 
```

以后每次发布新版本，用户只需执行 `sudo apt update && sudo apt upgrade` 即可无缝升级。

### 方式二：本地编译安装

如果你想自己编译安装（例如修改了代码），可以通过 CMake 安装到指定目录：

    cmake -B build
    cmake --install build --prefix <安装前缀>

`<安装前缀>` 由你决定，不写则默认 `/usr/local`（通常需要 `sudo`）。常见选择：

| 前缀         | 作用范围                     | 是否需要 sudo |
| ------------ | ---------------------------- | ------------- |
| `~/.local`   | 仅当前用户                   | 否            |
| `/usr/local` | 整台机器（默认）             | 是            |
| `/usr`       | 系统级（大多数系统中不推荐） | 是            |

若 `ruler-compass` 提示找不到命令，把对应 `bin` 目录加入 `PATH`，例如：

    echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
    source ~/.bashrc

卸载（逐条删除本次安装的文件）：

    xargs -a build/install_manifest.txt rm -f

### 方式三：自行打包为 `.deb`

如果你想为本项目生成独立的 `.deb` 安装包，只需执行：

    cmake -B build
    cd build
    cpack

生成的安装包位于 `build/` 目录下（例如 `ruler-compass_1.6.2_amd64.deb`）。
以ruler-compass_1.6.2_amd64.deb为例的手动安装命令（仅限Debian系）（会自动处理 `python3` 和 `python3-tk` 依赖）：

    sudo apt install ./ruler-compass_1.6.2_amd64.deb

## 工具

- **点**：点击放置自由点
- **直线**：依次点两点作直线（无限延伸）。（**提示**：右键此按钮，可选择“作直线并高亮线段”）
- **圆规**：点两处量取张角；若两端吸附到已有点，圆的半径动态绑定这些点，点动圆动；若两端都是临时位置，半径固化
- **高亮**：依次点击两点，高亮它们之间的线段或弧段。（如果这两点同时处于多条曲线上，会提示你手动选择想高亮哪一条）
- **移动**：拖动自由点，依赖对象实时联动；也可拖动**自由半径圆周**改变半径，所有同半径的自由圆会一起联动（由点决定半径的圆不会被误改）
- **删除**：点击删除点、曲线或高亮段，依赖对象级联清理
- **视图**：拖动平移、滚轮缩放（任何工具下滚轮都可用）

## 打开 / 保存 / 导出

- **打开**（`Ctrl+O`）：读取 `.json` 项目文件，保留点、线、圆、动态依赖、高亮和视图位置。
- **保存**（`Ctrl+S`）：将当前作图保存为 `.json` 项目。
- **导出**（`Ctrl+E`）：将当前画布导出为 `.svg` 矢量图。

## 特性

- **交点自动生成**：任意两条曲线相交处自动出现交点，拖动时实时跟随，暂时不相交则隐藏、恢复即复原
- **线段/弧段高亮**：可高亮两点之间的线段或圆弧。高亮段完美支持动态几何——如果拖动点导致断开，高亮会自动隐藏，拉回后自动恢复；拖动点改变线段时高亮也会自动拉伸。
- **吸附分级**：点吸附半径大（亮黄圈+十字），曲线吸附半径小（橙色方框），避免误吸
- **圆周拖拽调半径**：移动工具下可直接拖动自由半径圆的圆周调整半径，同半径自由圆联动；悬停/拖动时仅标注鼠标指向的那个圆；由点决定半径的圆保持动态约束，不会被直接改半径
- **撤销 / 重做**：`Ctrl+Z` / `Ctrl+Y`（或 `Ctrl+Shift+Z`），最多 50 步
- **`Esc` 取消当前操作**：清除待选对象、圆规量取状态、高亮操作
- **按住 `Shift` 临时禁用吸附**
- **相对分辨率自适应与启动最大化**：启动时自动最大化窗口；线宽、点、吸附框、虚线、命中范围、界面控件等均按屏幕相对分辨率同比例缩放

## 演示

> 点击任意动图可查看原始尺寸。

### 点

[<img src="docs/point.gif" width="800" alt="点">](docs/point.gif)

### 直线

[<img src="docs/line.gif" width="800" alt="直线">](docs/line.gif)

### 圆规

[<img src="docs/compass.gif" width="800" alt="圆规">](docs/compass.gif)

### 高亮

[<img src="docs/highlight.gif" width="800" alt="高亮">](docs/highlight.gif)

### 作直线并高亮线段

[<img src="docs/line-highlight.gif" width="800" alt="作直线并高亮线段">](docs/line-highlight.gif)

### 移动

[<img src="docs/move.gif" width="800" alt="移动">](docs/move.gif)

### 删除

[<img src="docs/erase.gif" width="800" alt="删除">](docs/erase.gif)

### 综合示例：作正方形

[<img src="docs/square.gif" width="800" alt="作正方形">](docs/square.gif)

## 目录结构

    .
    ├── ruler_compass.py          # 主程序（单文件）
    ├── CMakeLists.txt            # 安装规则
    ├── README.md
    ├── LICENSE
    ├── public.key                # APT 源公钥
    ├── .github/
    │   └── workflows/
    │       └── build-apt-repo.yml # 自动构建 APT 源的 Actions 脚本
    ├── docs/
    │   ├── screenshots/
    │   │   └── main.png          # 软件中心预览图
    │   ├── point.gif
    │   ├── line.gif
    │   ├── line-highlight.gif
    │   ├── compass.gif
    │   ├── highlight.gif
    │   ├── move.gif
    │   ├── erase.gif
    │   └── square.gif
    ├── data/
    │   ├── io.github.zhouxiran.ruler-compass.desktop
    │   ├── io.github.zhouxiran.ruler-compass.metainfo.xml
    │   └── icons/
    │       └── ruler-compass.svg
    └── .gitignore

## 许可

本项目基于 [MIT License](LICENSE) 发布。
