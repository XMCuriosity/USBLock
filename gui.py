"""
USBLock - USB 设备占用检测工具 - 图形用户界面
使用 tkinter 构建，支持实时监控
"""

import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time
from datetime import datetime
from typing import List, Dict, Optional
import platform
import sys
import os

# 导入监控核心
from usb_lock import USBMonitor, USBMonitorDaemon

# 尝试导入系统托盘库
try:
    import pystray
    from PIL import Image, ImageDraw
    PYSTRAY_AVAILABLE = True
except ImportError:
    PYSTRAY_AVAILABLE = False


class USBMonitorGUI:
    """USB 设备监控 GUI 主类"""
    
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("USBLock - USB 设备占用检测")
        self.root.geometry("900x600")
        self.root.minsize(800, 500)
        
        # 设置窗口图标（如果有的话）
        try:
            self.root.iconbitmap("icon.ico")
        except:
            pass
        
        # 初始化监控核心
        self.monitor = USBMonitor()
        self.monitoring = False
        self.monitor_thread: Optional[threading.Thread] = None
        self.stop_event = threading.Event()
        
        # 系统托盘
        self.tray_icon = None
        self.tray_thread = None
        
        # 数据缓存
        self.devices: List[Dict] = []
        self.selected_device: Optional[Dict] = None
        self._last_devices: Dict[str, Dict] = {}
        
        # 创建界面
        self._create_menu()
        self._create_main_layout()
        self._create_status_bar()
        
        # 绑定窗口关闭事件
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        
        # 初始加载数据（在后台线程）
        self.root.after(100, self._initial_load)
        
        # 初始化系统托盘
        if PYSTRAY_AVAILABLE:
            self._init_tray_icon()
    
    def _create_menu(self):
        """创建菜单栏"""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # 文件菜单
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="文件", menu=file_menu)
        file_menu.add_command(label="刷新", command=self._refresh_devices, accelerator="F5")
        file_menu.add_separator()
        file_menu.add_command(label="最小化到托盘", command=self._minimize_to_tray)
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self._on_close)
        
        # 监控菜单
        monitor_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="监控", menu=monitor_menu)
        monitor_menu.add_command(label="开始监控", command=self._start_monitoring)
        monitor_menu.add_command(label="停止监控", command=self._stop_monitoring)
        monitor_menu.add_separator()
        monitor_menu.add_command(label="设置间隔...", command=self._set_interval)
        
        # 帮助菜单
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="帮助", menu=help_menu)
        help_menu.add_command(label="关于", command=self._show_about)
        
        # 绑定快捷键
        self.root.bind("<F5>", lambda e: self._refresh_devices())
    
    def _create_main_layout(self):
        """创建主界面布局"""
        # 主框架
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 配置网格权重
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(1, weight=1)
        
        # 工具栏
        toolbar = ttk.Frame(main_frame)
        toolbar.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        self.start_btn = ttk.Button(toolbar, text="▶ 开始监控", command=self._start_monitoring)
        self.start_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        self.stop_btn = ttk.Button(toolbar, text="⏹ 停止监控", command=self._stop_monitoring, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=5)
        
        ttk.Button(toolbar, text="🔄 刷新", command=self._refresh_devices).pack(side=tk.LEFT, padx=(0, 5))
        
        # 间隔设置
        ttk.Label(toolbar, text="检测间隔:").pack(side=tk.LEFT, padx=(20, 5))
        self.interval_var = tk.StringVar(value="5")
        interval_combo = ttk.Combobox(toolbar, textvariable=self.interval_var, values=["3", "5", "10", "30"], width=5, state="readonly")
        interval_combo.pack(side=tk.LEFT, padx=(0, 5))
        ttk.Label(toolbar, text="秒").pack(side=tk.LEFT)
        
        # 左右分栏 - 使用 tk.PanedWindow 而不是 ttk.PanedWindow，支持更好的拖动
        paned = tk.PanedWindow(main_frame, orient=tk.HORIZONTAL, sashrelief=tk.RAISED, sashwidth=5)
        paned.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 左侧：设备列表
        left_frame = ttk.LabelFrame(paned, text="USB 设备列表", padding="5")
        paned.add(left_frame, width=350)  # 设置初始宽度
        
        # 设备列表 Treeview
        columns = ("status", "name", "drive", "size", "processes")
        self.device_tree = ttk.Treeview(left_frame, columns=columns, show="headings", selectmode="browse")
        
        self.device_tree.heading("status", text="状态")
        self.device_tree.heading("name", text="设备名称")
        self.device_tree.heading("drive", text="盘符")
        self.device_tree.heading("size", text="容量")
        self.device_tree.heading("processes", text="占用")
        
        self.device_tree.column("status", width=40, anchor=tk.CENTER, minwidth=30)
        self.device_tree.column("name", width=140, minwidth=80)
        self.device_tree.column("drive", width=50, anchor=tk.CENTER, minwidth=40)
        self.device_tree.column("size", width=70, anchor=tk.CENTER, minwidth=50)
        self.device_tree.column("processes", width=50, anchor=tk.CENTER, minwidth=40)
        
        # 滚动条（垂直 + 水平）
        device_scroll_y = ttk.Scrollbar(left_frame, orient=tk.VERTICAL, command=self.device_tree.yview)
        device_scroll_x = ttk.Scrollbar(left_frame, orient=tk.HORIZONTAL, command=self.device_tree.xview)
        self.device_tree.configure(yscrollcommand=device_scroll_y.set, xscrollcommand=device_scroll_x.set)
        
        self.device_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        device_scroll_y.grid(row=0, column=1, sticky=(tk.N, tk.S))
        device_scroll_x.grid(row=1, column=0, sticky=(tk.W, tk.E))
        
        left_frame.columnconfigure(0, weight=1)
        left_frame.rowconfigure(0, weight=1)
        
        # 绑定选择事件
        self.device_tree.bind("<<TreeviewSelect>>", self._on_device_select)
        
        # 右侧：详情面板
        right_frame = ttk.LabelFrame(paned, text="设备详情", padding="5")
        paned.add(right_frame, width=500)  # 设置初始宽度，比左侧大
        
        # 设备信息
        info_frame = ttk.Frame(right_frame)
        info_frame.pack(fill=tk.X, pady=(0, 10))
        info_frame.columnconfigure(1, weight=1)  # 让第二列可以扩展
        
        self.info_labels = {}
        info_items = [
            ("name", "设备名称:"),
            ("drive", "驱动器号:"),
            ("device_id", "设备 ID:"),
            ("size", "容量:"),
            ("status", "状态:"),
        ]
        
        for i, (key, label) in enumerate(info_items):
            ttk.Label(info_frame, text=label, width=10).grid(row=i, column=0, sticky=tk.W, padx=(0, 5))
            self.info_labels[key] = ttk.Label(info_frame, text="-", wraplength=400, anchor=tk.W)
            self.info_labels[key].grid(row=i, column=1, sticky=(tk.W, tk.E), padx=(0, 5))
        
        # 占用进程列表
        proc_frame = ttk.LabelFrame(right_frame, text="占用进程", padding="5")
        proc_frame.pack(fill=tk.BOTH, expand=True)
        
        proc_columns = ("pid", "name", "path")
        self.proc_tree = ttk.Treeview(proc_frame, columns=proc_columns, show="headings")
        
        self.proc_tree.heading("pid", text="PID")
        self.proc_tree.heading("name", text="进程名称")
        self.proc_tree.heading("path", text="路径/命令行")
        
        self.proc_tree.column("pid", width=50, anchor=tk.CENTER, minwidth=40)
        self.proc_tree.column("name", width=120, minwidth=80)
        self.proc_tree.column("path", width=250, minwidth=100)  # 减小默认宽度，允许拖动调整
        
        # 水平和垂直滚动条
        proc_scroll_y = ttk.Scrollbar(proc_frame, orient=tk.VERTICAL, command=self.proc_tree.yview)
        proc_scroll_x = ttk.Scrollbar(proc_frame, orient=tk.HORIZONTAL, command=self.proc_tree.xview)
        self.proc_tree.configure(yscrollcommand=proc_scroll_y.set, xscrollcommand=proc_scroll_x.set)
        
        self.proc_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        proc_scroll_y.grid(row=0, column=1, sticky=(tk.N, tk.S))
        proc_scroll_x.grid(row=1, column=0, sticky=(tk.W, tk.E))
        
        proc_frame.columnconfigure(0, weight=1)
        proc_frame.rowconfigure(0, weight=1)
        
        # 操作按钮
        btn_frame = ttk.Frame(right_frame)
        btn_frame.pack(fill=tk.X, pady=(10, 0))
        
        ttk.Button(btn_frame, text="刷新详情", command=self._refresh_detail).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(btn_frame, text="复制信息", command=self._copy_info).pack(side=tk.LEFT)
    
    def _create_status_bar(self):
        """创建状态栏"""
        # 状态栏主框架
        status_frame = ttk.Frame(self.root)
        status_frame.grid(row=1, column=0, sticky=(tk.W, tk.E))
        status_frame.columnconfigure(0, weight=1)
        
        self.status_var = tk.StringVar(value="就绪")
        self.status_bar = ttk.Label(status_frame, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W)
        self.status_bar.grid(row=0, column=0, sticky=(tk.W, tk.E))
        
        # 倒计时显示
        self.countdown_var = tk.StringVar(value="")
        self.countdown_label = ttk.Label(status_frame, textvariable=self.countdown_var, width=5, anchor=tk.CENTER)
        self.countdown_label.grid(row=0, column=1, sticky=tk.E, padx=(5, 5))
        
        # 监控状态指示器
        self.monitor_indicator = ttk.Label(status_frame, text="●", foreground="gray", font=("Arial", 12))
        self.monitor_indicator.grid(row=0, column=2, sticky=tk.E, padx=(0, 10))
        
        # 进度条
        self.progress_bar = ttk.Progressbar(self.root, mode='determinate', length=200)
        self.progress_bar.grid(row=2, column=0, sticky=(tk.W, tk.E), padx=10, pady=(0, 5))
    
    def _create_tray_icon_image(self):
        """创建托盘图标"""
        width = 64
        height = 64
        image = Image.new('RGB', (width, height), color='white')
        dc = ImageDraw.Draw(image)
        dc.rectangle([16, 20, 48, 44], fill='blue', outline='blue')
        dc.rectangle([28, 12, 36, 20], fill='blue')
        dc.rectangle([24, 44, 40, 52], fill='blue')
        return image
    
    def _init_tray_icon(self):
        """初始化系统托盘图标"""
        if not PYSTRAY_AVAILABLE:
            return
        
        try:
            icon_image = self._create_tray_icon_image()
            menu = pystray.Menu(
                pystray.MenuItem("显示", self._show_window),
                pystray.MenuItem("开始监控", self._start_monitoring),
                pystray.MenuItem("停止监控", self._stop_monitoring),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("退出", self._exit_from_tray)
            )
            self.tray_icon = pystray.Icon("usb_lock", icon_image, "USBLock", menu)
        except Exception as e:
            print(f"初始化托盘图标失败: {e}")
            self.tray_icon = None
    
    def _run_tray_icon(self):
        """运行托盘图标"""
        if self.tray_icon:
            try:
                self.tray_icon.run()
            except Exception as e:
                print(f"托盘图标运行出错: {e}")
    
    def _minimize_to_tray(self):
        """最小化到系统托盘"""
        if not PYSTRAY_AVAILABLE or not self.tray_icon:
            messagebox.showinfo("提示", "系统托盘功能不可用\n请安装 pystray: pip install pystray")
            return
        
        self.root.withdraw()
        if not self.tray_thread or not self.tray_thread.is_alive():
            self.tray_thread = threading.Thread(target=self._run_tray_icon, daemon=True)
            self.tray_thread.start()
    
    def _show_window(self):
        """从托盘显示窗口"""
        self.root.deiconify()
        self.root.lift()
        if self.tray_icon:
            try:
                self.tray_icon.stop()
            except:
                pass
    
    def _exit_from_tray(self):
        """从托盘退出"""
        if self.tray_icon:
            try:
                self.tray_icon.stop()
            except:
                pass
        self.root.after(0, self._on_close)
    
    def _initial_load(self):
        """初始加载数据"""
        self._refresh_devices()
    
    def _refresh_devices(self):
        """刷新设备列表（在后台线程执行）"""
        self.status_var.set("正在检测 USB 设备...")
        self.progress_bar['value'] = 10
        self.root.update_idletasks()
        
        # 在后台线程执行检测
        def detect():
            try:
                self.root.after(0, lambda: self.progress_bar.configure(value=20))
                
                devices = self.monitor.get_usb_devices()
                
                self.root.after(0, lambda: self.progress_bar.configure(value=50))
                self.root.after(0, lambda: self.status_var.set(f"检测到 {len(devices)} 个设备，正在分析占用进程..."))
                
                # 获取每个设备的进程信息
                total = len(devices)
                for idx, device in enumerate(devices):
                    try:
                        processes = self.monitor.get_processes_using_device(device)
                        device['processes'] = processes
                    except Exception as e:
                        device['processes'] = []
                        print(f"获取设备 {device.get('description')} 的进程信息失败: {e}")
                    
                    # 更新进度
                    progress = 50 + int(50 * (idx + 1) / max(total, 1))
                    self.root.after(0, lambda p=progress: self.progress_bar.configure(value=p))
                
                # 回到主线程更新 UI
                self.root.after(0, lambda: self.progress_bar.configure(value=100))
                self.root.after(0, lambda: self._update_device_list(devices))
                
                # 完成后延迟清空进度条
                self.root.after(1500, lambda: self.progress_bar.configure(value=0))
                
            except Exception as e:
                self.root.after(0, lambda: self.progress_bar.configure(value=0))
                self.root.after(0, lambda: self.status_var.set(f"检测失败: {e}"))
        
        threading.Thread(target=detect, daemon=True).start()
    
    def _update_device_list(self, devices: List[Dict]):
        """更新设备列表 UI（在主线程执行）"""
        # 清空列表
        for item in self.device_tree.get_children():
            self.device_tree.delete(item)
        
        self.devices = devices
        
        # 添加到列表
        for device in devices:
            processes = device.get('processes', [])
            proc_count = len(processes)
            
            # 状态图标和颜色
            if proc_count > 0:
                status_icon = "⚠️"
                status_text = f"{proc_count} 个"
            else:
                status_icon = "✅"
                status_text = "无"
            
            if platform.system() == 'Windows':
                drive = device.get('drive_letter', 'N/A')
            else:
                drive = device.get('mountpoint', 'N/A')
            
            self.device_tree.insert("", tk.END, values=(
                status_icon,
                device.get('description', 'Unknown'),
                drive,
                f"{device.get('size', 0)} GB",
                status_text
            ))
        
        count = len(devices)
        self.status_var.set(f"检测到 {count} 个 USB 设备 | 最后更新: {datetime.now().strftime('%H:%M:%S')}")
        
        # 如果有选中的设备，刷新详情
        if self.selected_device:
            self._refresh_selected_detail()
    
    def _on_device_select(self, event):
        """设备选择事件处理"""
        selection = self.device_tree.selection()
        if not selection:
            return
        
        item = selection[0]
        idx = self.device_tree.index(item)
        
        if idx < len(self.devices):
            self.selected_device = self.devices[idx]
            self._update_detail(self.selected_device)
    
    def _update_detail(self, device: Dict):
        """更新详情面板"""
        # 更新基本信息
        self.info_labels["name"].config(text=device.get('description', 'Unknown'))
        
        if platform.system() == 'Windows':
            self.info_labels["drive"].config(text=device.get('drive_letter', 'N/A'))
        else:
            self.info_labels["drive"].config(text=device.get('mountpoint', 'N/A'))
        
        self.info_labels["device_id"].config(text=device.get('device_id', 'N/A'))
        self.info_labels["size"].config(text=f"{device.get('size', 0)} GB")
        
        # 获取占用进程
        processes = device.get('processes', [])
        proc_count = len(processes)
        
        # 更新状态
        if proc_count > 0:
            self.info_labels["status"].config(text=f"被 {proc_count} 个进程占用", foreground="red")
        else:
            self.info_labels["status"].config(text="未被占用", foreground="green")
        
        # 更新进程列表
        for item in self.proc_tree.get_children():
            self.proc_tree.delete(item)
        
        for proc in processes:
            self.proc_tree.insert("", tk.END, values=(
                proc.get('pid', 'N/A'),
                proc.get('name', 'Unknown'),
                proc.get('path', '')
            ))
    
    def _refresh_detail(self):
        """刷新当前选中设备的详情"""
        if self.selected_device:
            # 在后台线程重新获取进程信息
            def refresh():
                try:
                    processes = self.monitor.get_processes_using_device(self.selected_device)
                    self.selected_device['processes'] = processes
                    self.root.after(0, lambda: self._update_detail(self.selected_device))
                    self.root.after(0, lambda: self.status_var.set("详情已刷新"))
                except Exception as e:
                    self.root.after(0, lambda: self.status_var.set(f"刷新失败: {e}"))
            
            threading.Thread(target=refresh, daemon=True).start()
    
    def _refresh_selected_detail(self):
        """刷新选中设备的详情（用于监控自动刷新）"""
        if self.selected_device:
            # 在设备列表中查找对应的设备
            for device in self.devices:
                if device.get('drive_letter') == self.selected_device.get('drive_letter'):
                    self.selected_device = device
                    self._update_detail(device)
                    break
    
    def _copy_info(self):
        """复制设备信息到剪贴板"""
        if not self.selected_device:
            messagebox.showwarning("提示", "请先选择一个设备")
            return
        
        info = f"""设备名称: {self.selected_device.get('description', 'Unknown')}
驱动器号: {self.selected_device.get('drive_letter', self.selected_device.get('mountpoint', 'N/A'))}
设备 ID: {self.selected_device.get('device_id', 'N/A')}
容量: {self.selected_device.get('size', 0)} GB
"""
        
        processes = self.selected_device.get('processes', [])
        if processes:
            info += "\n占用进程:\n"
            for proc in processes:
                info += f"  - PID: {proc.get('pid')}, {proc.get('name')}\n"
        else:
            info += "\n未被任何进程占用"
        
        self.root.clipboard_clear()
        self.root.clipboard_append(info)
        self.status_var.set("信息已复制到剪贴板")
    
    def _start_monitoring(self):
        """开始实时监控"""
        if self.monitoring:
            return
        
        try:
            interval = int(self.interval_var.get())
        except ValueError:
            interval = 5
        
        self.monitoring = True
        self.stop_event.clear()
        
        # 启动监控线程
        self.monitor_thread = threading.Thread(target=self._monitor_loop, args=(interval,), daemon=True)
        self.monitor_thread.start()
        
        # 更新 UI
        self.start_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)
        self.monitor_indicator.config(foreground="green")
        self.status_var.set(f"实时监控中... (间隔: {interval}秒)")
    
    def _monitor_loop(self, interval: int):
        """监控循环（在后台线程运行）"""
        while self.monitoring and not self.stop_event.is_set():
            try:
                # 更新进度条 - 开始检测
                self.root.after(0, lambda: self.progress_bar.configure(value=10))
                self.root.after(0, lambda: self.status_var.set("正在检测 USB 设备..."))
                
                # 获取当前设备状态
                current_devices = self.monitor.get_usb_devices()
                
                self.root.after(0, lambda: self.progress_bar.configure(value=50))
                self.root.after(0, lambda: self.status_var.set(f"检测到 {len(current_devices)} 个设备，正在分析占用进程..."))
                
                # 获取进程信息
                total = len(current_devices)
                for idx, device in enumerate(current_devices):
                    try:
                        processes = self.monitor.get_processes_using_device(device)
                        device['processes'] = processes
                    except:
                        device['processes'] = []
                    
                    progress = 50 + int(50 * (idx + 1) / max(total, 1))
                    self.root.after(0, lambda p=progress: self.progress_bar.configure(value=p))
                
                # 检测变化
                changes = self._detect_changes(current_devices)
                
                # 更新 UI
                self.root.after(0, lambda: self.progress_bar.configure(value=100))
                self.root.after(0, lambda d=current_devices: self._update_device_list(d))
                
                # 完成后清空进度条
                self.root.after(0, lambda: self.progress_bar.configure(value=0))
                
                # 显示变化提示
                if changes.get('inserted'):
                    msg = f"检测到 {len(changes['inserted'])} 个新设备"
                    self.root.after(0, lambda m=msg: self.status_var.set(m))
                elif changes.get('removed'):
                    msg = f"{len(changes['removed'])} 个设备已移除"
                    self.root.after(0, lambda m=msg: self.status_var.set(m))
                else:
                    self.root.after(0, lambda: self.status_var.set(f"实时监控中 | 上次检测: {datetime.now().strftime('%H:%M:%S')}"))
                
                # 更新缓存
                self._last_devices = {}
                for device in current_devices:
                    key = device.get('drive_letter') or device.get('device_id') or device.get('mountpoint')
                    if key:
                        self._last_devices[key] = device
                
                self.devices = current_devices
                
                # 倒计时等待下一次检测
                for remaining in range(interval, 0, -1):
                    if not self.monitoring or self.stop_event.is_set():
                        break
                    self.root.after(0, lambda r=remaining: self.countdown_var.set(f"{r}s"))
                    # 进度条显示倒计时进度
                    progress_pct = int(100 * (interval - remaining) / interval)
                    self.root.after(0, lambda p=progress_pct: self.progress_bar.configure(value=p))
                    self.stop_event.wait(1)
                
                # 倒计时结束，清空
                self.root.after(0, lambda: self.countdown_var.set(""))
                
            except Exception as e:
                print(f"监控出错: {e}")
                self.root.after(0, lambda: self.progress_bar.configure(value=0))
                self.root.after(0, lambda: self.countdown_var.set(""))
                self.stop_event.wait(5)
    
    def _detect_changes(self, current_devices: List[Dict]) -> Dict:
        """检测设备状态变化"""
        changes = {
            'has_changes': False,
            'inserted': [],
            'removed': [],
            'changed': []
        }
        
        if not self._last_devices:
            changes['has_changes'] = True
            return changes
        
        current_keys = set()
        for device in current_devices:
            key = device.get('drive_letter') or device.get('device_id') or device.get('mountpoint')
            if key:
                current_keys.add(key)
                
                if key not in self._last_devices:
                    changes['inserted'].append(device)
                    changes['has_changes'] = True
                else:
                    # 检查占用进程是否变化
                    old_procs = self._last_devices[key].get('processes', [])
                    new_procs = device.get('processes', [])
                    if len(old_procs) != len(new_procs):
                        changes['changed'].append(device)
                        changes['has_changes'] = True
        
        # 检查移除的设备
        for key, device in self._last_devices.items():
            if key not in current_keys:
                changes['removed'].append(device)
                changes['has_changes'] = True
        
        return changes
    
    def _stop_monitoring(self):
        """停止实时监控"""
        self.monitoring = False
        self.stop_event.set()
        
        # 清空倒计时和进度条
        self.countdown_var.set("")
        self.progress_bar['value'] = 0
        
        # 更新 UI
        self.start_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)
        self.monitor_indicator.config(foreground="gray")
        self.status_var.set("监控已停止")
    
    def _set_interval(self):
        """设置检测间隔"""
        messagebox.showinfo("设置", f"当前检测间隔: {self.interval_var.get()} 秒\n\n可以在工具栏直接修改间隔。")
    
    def _show_about(self):
        """显示关于对话框"""
        messagebox.showinfo(
            "关于",
            "USBLock - USB 设备占用检测工具\n\n"
            "版本: 2.0\n"
            "支持平台: Windows / Linux / macOS\n\n"
            "功能:\n"
            "- 检测 USB 设备占用情况\n"
            "- 实时监控设备状态变化\n"
            "- 显示占用进程详细信息"
        )
    
    def _on_close(self):
        """窗口关闭处理"""
        if self.monitoring:
            if messagebox.askokcancel("确认", "监控正在运行，确定要退出吗？"):
                self._stop_monitoring()
            else:
                return
        
        # 停止托盘图标
        if self.tray_icon:
            try:
                self.tray_icon.stop()
            except:
                pass
        
        self.root.destroy()
    
    def run(self):
        """运行 GUI"""
        self.root.mainloop()


def main():
    """GUI 入口函数"""
    app = USBMonitorGUI()
    app.run()


if __name__ == "__main__":
    main()
