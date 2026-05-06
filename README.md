<p align="center">
  <h1>USBLock</h1>
  <p><strong>USB 设备占用检测工具</strong></p>
  <p>检测 U 盘/移动硬盘被哪些进程占用，帮助你安全弹出设备。</p>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.8+-blue.svg" alt="Python">
  <img src="https://img.shields.io/badge/Platform-Windows-blue.svg" alt="Platform">
  <img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License">
</p>

---

## 功能特性

- **精准检测** - 使用 handle.exe 检测占用进程，识别是哪些程序正在使用你的 U 盘
- **多种运行模式** - 图形界面 (GUI) / 实时监控 / 单次检测
- **实时监控** - 后台持续监控设备插拔和占用状态变化
- **图形界面** - 直观展示设备列表、占用进程、进度条和倒计时
- **系统托盘** - 最小化到托盘后台运行（可选，需安装 pystray）
- **零依赖** - GUI 使用 tkinter（Python 内置），无需额外安装

> **注意**：代码架构设计支持跨平台（Windows/Linux/macOS），但目前主要在 Windows 环境测试。Linux 和 macOS 支持需要进一步验证。

---

## 项目文件说明

```
USBLock/
├── usb_lock.py          # 主程序（命令行模式 + 监控核心）
├── gui.py               # 图形界面模块
├── build.py             # 打包脚本（生成 exe）
├── 运行检测.bat          # Windows 快速启动（命令行）
├── 运行检测.ps1          # Windows PowerShell 启动器
├── README.md            # 项目说明
├── list.md              # 功能扩展需求列表
├── LICENSE              # 许可证
├── .gitignore           # Git 忽略规则
├── languages/           # 多语言文件
│   ├── zh.json          # 中文
│   └── en.json          # 英文
└── tools/               # 开发工具
    └── Handle/          # handle.exe 工具（Windows 进程检测）
```

### 核心文件详解

#### `usb_lock.py` - 主程序
这是项目的核心文件，包含以下主要类：

- **`USBMonitor`** - USB 设备监控类
  - `get_usb_devices()` - 获取所有 USB 存储设备
  - `get_processes_using_device(device)` - 获取占用指定设备的进程
  - `monitor()` - 执行单次检测并输出结果

- **`USBMonitorDaemon`** - 实时监控守护进程
  - `start()` - 启动后台监控
  - `stop()` - 停止监控
  - 支持自动检测设备插拔和占用状态变化

**命令行参数：**

| 参数 | 简写 | 说明 |
|------|------|------|
| `--gui` | `-g` | 启动图形界面 |
| `--monitor` | `-m` | 启动实时监控模式 |
| `--interval N` | `-i N` | 设置检测间隔（秒），默认 5，最小 3 |
| `--no-admin` | | 跳过管理员权限请求 |

#### `gui.py` - 图形界面
使用 tkinter 构建的图形界面，主要功能：

- **设备列表** - 左侧显示所有 USB 设备（状态图标、名称、盘符、容量、占用数）
- **详情面板** - 右侧显示选中设备的详细信息和占用进程列表
- **实时监控** - 自动刷新设备状态，显示倒计时和进度条
- **系统托盘** - 支持最小化到托盘（需安装 `pystray` 和 `PIL`）

**界面组件：**
- 工具栏：开始/停止监控按钮、刷新按钮、检测间隔设置
- 设备列表：Treeview 表格，支持滚动
- 详情面板：设备信息标签、占用进程表格
- 状态栏：状态信息、倒计时、监控指示灯、进度条

---

## 快速开始

### 环境要求

- Python 3.8 或更高版本
- Windows 操作系统（目前主要支持平台）
- **建议**：以管理员身份运行，以获取完整的进程信息

### 安装

```bash
git clone https://github.com/XMCuriosity/USBLock.git
cd USBLock
```

无需安装额外依赖，Python 3.8+ 自带所有必需库。

**可选依赖（用于系统托盘功能）：**
```bash
pip install pystray pillow
```

### 运行方式

#### 1. 图形界面模式（推荐）

```bash
python usb_lock.py --gui
```

或简写：
```bash
python usb_lock.py -g
```

**GUI 操作说明：**
- 启动后自动检测 USB 设备并显示在左侧列表
- 点击设备查看详情和占用进程
- 点击"▶ 开始监控"启动实时监控（自动刷新）
- 点击"⏹ 停止监控"停止自动刷新
- 使用"🔄 刷新"按钮手动刷新设备列表
- 按 F5 快捷键快速刷新
- 点击"复制信息"将设备信息复制到剪贴板

#### 2. 实时监控模式（命令行）

```bash
# 默认 5 秒检测间隔
python usb_lock.py --monitor

# 自定义 3 秒间隔
python usb_lock.py --monitor -i 3
```

实时监控会：
- 持续检测 USB 设备插拔
- 自动显示设备占用状态变化
- 按 `Ctrl+C` 停止监控

#### 3. 单次检测模式

```bash
python usb_lock.py
```

运行一次，显示当前 USB 设备的占用情况，然后退出。

#### 4. Windows 快速启动脚本

```bash
# 命令行版本
运行检测.bat

# PowerShell 版本（支持更多功能）
运行检测.ps1
```

---

## 界面预览

### 图形界面 (GUI)

```
┌──────────────────────────────────────────────────────────────┐
│  [▶ 开始监控] [⏹ 停止监控] | [🔄 刷新]  检测间隔: [5▼] 秒    │
├──────────────────────┬───────────────────────────────────────┤
│  USB 设备列表        │  设备详情                              │
│  ┌────────────────┐  │  设备名称: WD Elements SE SSD         │
│  │ ⚠️ WD Elements │  │  驱动器号: M:                         │
│  │ ✅ Seagate     │  │  设备 ID: \\.\PHYSICALDRIVE3          │
│  └────────────────┘  │  容量: 1863 GB                        │
│                      │  状态: 被 6 个进程占用                 │
│                      ├───────────────────────────────────────┤
│                      │  占用进程                              │
│                      │  ┌──────┬──────────────┬────────────┐ │
│                      │  │ PID  │ 进程名称     │ 路径       │ │
│                      │  ├──────┼──────────────┼────────────┤ │
│                      │  │15100 │ explorer.exe  │            │ │
│                      │  │24176 │ Everything   │            │ │
│                      │  └──────┴──────────────┴────────────┘ │
├──────────────────────┴──────────────────────────