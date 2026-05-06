<p align="center">
  <h1>USBLock</h1>
  <p><strong>USB 设备占用检测工具</strong></p>
  <p>跨平台检测 U 盘/移动硬盘被哪些进程占用，帮助你安全弹出设备。</p>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.8+-blue.svg" alt="Python">
  <img src="https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20%7C%20macOS-green.svg" alt="Platform">
  <img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License">
</p>

---

## 功能特性

- **跨平台** - 支持 Windows、Linux、macOS
- **多种运行模式** - 图形界面 (GUI) / 实时监控 / 单次检测
- **精准检测** - 使用 handle.exe (Windows) / lsof (Linux/macOS) 检测占用进程
- **实时监控** - 后台持续监控设备插拔和占用状态变化
- **图形界面** - 直观展示设备列表、占用进程、进度条和倒计时
- **系统托盘** - 最小化到托盘后台运行（可选）
- **零依赖** - GUI 使用 tkinter（Python 内置），无需额外安装

## 快速开始

### 安装

```bash
git clone https://github.com/yourname/USBLock.git
cd USBLock
```

无需安装额外依赖，Python 3.8+ 自带所有必需库。

### 运行

**图形界面模式（推荐）：**

```bash
python usb_lock.py --gui
```

**实时监控模式（命令行）：**

```bash
python usb_lock.py --monitor          # 默认 5 秒间隔
python usb_lock.py --monitor -i 3     # 自定义 3 秒间隔
```

**单次检测模式：**

```bash
python usb_lock.py
```

### 命令行参数

| 参数 | 简写 | 说明 |
|------|------|------|
| `--gui` | `-g` | 启动图形界面 |
| `--monitor` | `-m` | 启动实时监控模式 |
| `--interval N` | `-i N` | 设置检测间隔（秒），默认 5，最小 3 |
| `--no-admin` | | 跳过管理员权限请求（Windows） |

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
├──────────────────────┴───────────────────────────────────────┤
│  实时监控中 | 上次检测: 14:30:45                    3s  ●    │
│  ████████████████░░░░░░░░░░░░░░░░░░░░░░░░░░░░ 进度条         │
└──────────────────────────────────────────────────────────────┘
```

### 命令行模式

```
======================================================================
🔍 USB 设备实时监控
   平台: Windows
   检测间隔: 5 秒
   启动时间: 2026-05-06 14:30:00
======================================================================

[14:30:00] 当前检测到 2 个 USB 设备:

⚠️ 设备 1: WD Elements SE SSD
   驱动器号：M:
   大小：1863GB
   状态：被 6 个进程占用
   占用进程:
      - PID: 15100, explorer.exe
      - PID: 24176, Everything.exe
      - PID: 39560, POWERPNT.EXE

✅ 设备 2: Seagate Basic
   驱动器号：J:
   大小：931GB
   状态：未被占用
```

## 项目结构

```
USBLock/
├── usb_lock.py          # 主程序（命令行模式）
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
└── tools/               # 开发工具（不纳入版本控制）
    ├── Handle/          # handle.exe 工具（Windows 进程检测）
    ├── build/           # 打包中间文件
    └── dist/            # 打包输出
```

## 技术实现

### Windows
- **设备检测**：PowerShell `Get-Disk` 命令
- **进程检测**：handle.exe（Sysinternals 工具，优先） / PowerShell CIM（备用）

### Linux
- **设备检测**：`lsblk` 命令
- **进程检测**：`lsof` 命令

### macOS
- **设备检测**：`diskutil` 命令
- **进程检测**：`lsof` 命令

## 打包发布

```bash
# 安装打包工具
pip install pyinstaller

# 执行打包
python build.py

# 输出文件
# dist/USBLock.exe
```

## 开发路线

| 阶段 | 功能 | 状态 |
|------|------|------|
| Phase 1 | 实时监控 + 多语言 | ✅ 已完成 |
| Phase 2 | GUI 图形界面 | ✅ 已完成 |
| Phase 3 | 进程管理（安全终止占用） | 🔲 计划中 |
| Phase 4 | 系统通知 + 日志 + 配置 | 🔲 计划中 |

详见 [list.md](list.md)。

## 注意事项

- Windows 平台建议以管理员身份运行，以获取完整的进程信息
- handle.exe 位于 `tools/Handle/` 目录，打包时会自动集成
- 实时监控模式下，检测间隔不建议低于 3 秒

## 贡献

欢迎提交 Issue 和 Pull Request！

## 许可证

[MIT License](LICENSE)
