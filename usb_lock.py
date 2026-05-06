import platform
import subprocess
import os
import sys
import ctypes
import time
import threading
import argparse
from typing import List, Dict, Tuple, Optional
from datetime import datetime


def is_admin():
    """检查脚本是否以管理员权限运行"""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False


def request_admin():
    """请求以管理员权限重新运行脚本"""
    if is_admin():
        return True
    
    print("=" * 60)
    print("提示：检测到当前没有管理员权限")
    print("某些功能（如进程占用检测）可能需要管理员权限")
    print("=" * 60)
    
    response = input("是否以管理员身份重新运行？(y/n): ").strip().lower()
    if response == 'y':
        try:
            # 使用 ShellExecuteW 请求提权
            ctypes.windll.shell32.ShellExecuteW(
                None,                   # hwnd
                "runas",                # 以管理员身份运行
                sys.executable,         # 程序路径
                " ".join(sys.argv),     # 参数
                None,                   # 工作目录
                1                       # SW_SHOWNORMAL
            )
            print("已请求管理员权限，正在重新启动...")
            return True
        except Exception as e:
            print(f"提权失败：{e}")
            print("将继续以当前权限运行")
            return False
    else:
        print("将以普通用户权限运行")
        return False


class USBMonitor:
    def __init__(self):
        self.platform = platform.system()

    def _find_handle_exe(self):
        """查找 handle.exe 的路径"""
        # 1. 优先查找脚本同级的 Handle 目录
        script_dir = os.path.dirname(os.path.abspath(__file__))
        handle_paths = [
            os.path.join(script_dir, 'Handle', 'handle64.exe'),
            os.path.join(script_dir, 'Handle', 'handle.exe'),
            os.path.join(script_dir, 'handle.exe'),
        ]
        for path in handle_paths:
            if os.path.exists(path):
                return path
        
        # 2. 查找 Python 安装目录
        python_dir = os.path.dirname(sys.executable)
        python_handle = os.path.join(python_dir, 'handle.exe')
        if os.path.exists(python_handle):
            return python_handle
        
        # 3. 尝试从系统 PATH 查找
        try:
            output = subprocess.check_output(['where', 'handle.exe'], 
                                           stderr=subprocess.STDOUT,
                                           universal_newlines=True)
            path = output.strip().split('\n')[0]
            if os.path.exists(path):
                return path
        except subprocess.CalledProcessError:
            pass
        
        return None

    def get_usb_devices(self) -> List[Dict]:
        """获取所有 U 盘/移动硬盘设备"""
        if self.platform == 'Windows':
            return self._get_windows_usb_devices()
        elif self.platform == 'Linux':
            return self._get_linux_usb_devices()
        elif self.platform == 'Darwin':  # macOS
            return self._get_macos_usb_devices()
        else:
            raise NotImplementedError(f"不支持的平台：{self.platform}")

    def _get_windows_usb_devices(self) -> List[Dict]:
        """获取 Windows 平台的 U 盘/移动硬盘"""
        devices = []
        try:
            # 使用 PowerShell 检测 USB 设备（更可靠的方法）
            output = subprocess.check_output(
                ['powershell', '-Command', 
                 "Get-Disk | Where-Object {$_.BusType -eq 'USB'} | Select-Object Number, FriendlyName, Size"],
                universal_newlines=True,
                stderr=subprocess.STDOUT
            )
            lines = output.strip().split('\n')
            # 跳过表头（前两行）
            for line in lines[2:]:
                parts = line.strip().split()
                if len(parts) >= 2:
                    try:
                        disk_number = parts[0]
                        # 获取该磁盘的分区和盘符信息
                        vol_output = subprocess.check_output(
                            ['powershell', '-Command', 
                             f"Get-Disk -Number {disk_number} | Get-Partition | Get-Volume | Select-Object DriveLetter, Size"],
                            universal_newlines=True,
                            stderr=subprocess.STDOUT
                        )
                        vol_lines = vol_output.strip().split('\n')
                        # 跳过表头（前两行）
                        for vol_line in vol_lines[2:]:
                            vol_parts = vol_line.strip().split()
                            if len(vol_parts) >= 2 and vol_parts[0] and vol_parts[0] != 'None':
                                drive_letter = vol_parts[0]
                                size_bytes = int(vol_parts[1]) if vol_parts[1].isdigit() else 0
                                # 构建描述名称
                                friendly_name = ' '.join(parts[1:-1]) if len(parts) > 2 else 'USB Device'
                                devices.append({
                                    'device_id': f'\\\\.\\PHYSICALDRIVE{disk_number}',
                                    'drive_letter': f'{drive_letter}:',
                                    'description': friendly_name,
                                    'size': size_bytes // (1024**3) if size_bytes else 0
                                })
                    except (subprocess.CalledProcessError, ValueError, IndexError):
                        pass
        except subprocess.CalledProcessError:
            pass
        
        # 如果 PowerShell 方法失败，尝试使用 WMI 方法
        if not devices:
            try:
                import wmi
                c = wmi.WMI()
                for disk in c.Win32_DiskDrive():
                    if disk.InterfaceType and 'USB' in disk.InterfaceType:
                        for partition in disk.associators("Win32_DiskDriveToDiskPartition"):
                            for logical_disk in partition.associators("Win32_LogicalDiskToPartition"):
                                devices.append({
                                    'device_id': disk.DeviceID,
                                    'drive_letter': logical_disk.DeviceID,
                                    'description': disk.Description,
                                    'size': int(disk.Size) // (1024**3) if disk.Size else 0
                                })
            except ImportError:
                pass
        return devices

    def _get_linux_usb_devices(self) -> List[Dict]:
        """获取 Linux 平台的 U 盘/移动硬盘"""
        devices = []
        try:
            output = subprocess.check_output(['lsblk', '-o', 'NAME,TYPE,MOUNTPOINT,RM,SIZE'],
                                           universal_newlines=True)
            lines = output.strip().split('\n')[1:]  # 跳过表头
            for line in lines:
                parts = line.split()
                if len(parts) >= 4 and parts[2] == 'part' and parts[3] == '1':  # RM=1 表示可移动设备
                    mountpoint = parts[4] if len(parts) > 4 else None
                    size = parts[5] if len(parts) > 5 else '0G'
                    devices.append({
                        'device_id': f"/dev/{parts[0]}",
                        'mountpoint': mountpoint,
                        'description': f"USB Device ({parts[0]})",
                        'size': self._parse_size(size)
                    })
        except subprocess.CalledProcessError:
            pass
        return devices

    def _get_macos_usb_devices(self) -> List[Dict]:
        """获取 macOS 平台的 U 盘/移动硬盘"""
        devices = []
        try:
            output = subprocess.check_output(['diskutil', 'list', '-plist'],
                                           universal_newlines=True)
            import plistlib
            plist = plistlib.loads(output.encode('utf-8'))
            for disk in plist.get('AllDisksAndPartitions', []):
                if 'USB' in disk.get('DeviceIdentifier', '') or disk.get('Removable', False):
                    for partition in disk.get('Partitions', []):
                        if 'MountPoint' in partition:
                            devices.append({
                                'device_id': partition.get('DeviceIdentifier'),
                                'mountpoint': partition.get('MountPoint'),
                                'description': disk.get('DeviceName', 'USB Device'),
                                'size': partition.get('Size', 0) // (1024**3)
                            })
        except (subprocess.CalledProcessError, ImportError):
            pass
        return devices

    def _parse_size(self, size_str: str) -> int:
        """解析磁盘大小字符串为 GB"""
        if size_str.endswith('G'):
            return int(float(size_str[:-1]))
        elif size_str.endswith('M'):
            return int(float(size_str[:-1]) / 1024)
        elif size_str.endswith('K'):
            return int(float(size_str[:-1]) / (1024**2))
        return 0

    def get_processes_using_device(self, device: Dict) -> List[Dict]:
        """获取占用指定设备的进程"""
        if self.platform == 'Windows':
            return self._get_windows_processes(device)
        elif self.platform == 'Linux':
            return self._get_linux_processes(device)
        elif self.platform == 'Darwin':
            return self._get_macos_processes(device)
        else:
            return []

    def _get_windows_processes(self, device: Dict) -> List[Dict]:
        """获取 Windows 平台占用设备的进程"""
        processes = []
        drive_letter = device.get('drive_letter')
        if not drive_letter:
            return processes

        # 优先使用 handle.exe 工具（更可靠）
        handle_exe = self._find_handle_exe()
        if handle_exe:
            processes = self._get_windows_processes_handle(handle_exe, drive_letter)
            if processes:
                return processes

        # 备用：使用 PowerShell 方法
        return self._get_windows_processes_powershell(drive_letter)
    
    def _get_windows_processes_handle(self, handle_exe: str, drive_letter: str) -> List[Dict]:
        """使用 handle.exe 获取占用设备的进程"""
        processes = []
        seen_pids = set()  # 去重

        try:
            # 使用 os.popen 避免 subprocess 超时问题
            cmd = f'"{handle_exe}" -accepteula {drive_letter[:2]}'
            output = os.popen(cmd).read()
            
            if not output:
                return processes
            
            lines = output.strip().split('\n')
            for line in lines:
                # 跳过空行和表头
                if not line.strip() or 'Copyright' in line or 'Nthandle' in line or 'Sysinternals' in line:
                    continue
                
                # 解析 handle.exe 输出格式：processname.exe pid: 1234 type: File ...
                # 例如: explorer.exe       pid: 15100  type: File          1C60: M:\gnss_bags
                line_lower = line.lower()
                if 'pid:' in line_lower:
                    parts = line.split()
                    pid = None
                    process_name = None
                    
                    for i, part in enumerate(parts):
                        if part.lower() == 'pid:':
                            try:
                                pid = int(parts[i+1].rstrip(','))
                            except (ValueError, IndexError):
                                pass
                        # 进程名通常是第一个以 .exe 结尾的词
                        if part.lower().endswith('.exe') and not process_name:
                            process_name = part
                    
                    if pid and process_name and pid not in seen_pids:
                        seen_pids.add(pid)
                        processes.append({
                            'pid': pid,
                            'name': process_name,
                            'path': ''
                        })
        except Exception as e:
            print(f"handle.exe 检测出错: {e}")
        
        return processes

    def _get_windows_processes_powershell(self, drive_letter: str) -> List[Dict]:
        """使用 PowerShell 获取占用设备的进程（当 handle.exe 不可用时）"""
        processes = []
        try:
            # 使用 PowerShell CIM 获取占用指定驱动器的进程（更可靠）
            output = subprocess.check_output(
                ['powershell', '-Command',
                 f"""
                    $drive = '{drive_letter}'
                    Get-CimInstance Win32_Process | ForEach-Object {{
                        $process = $_
                        try {{
                            $modules = Get-CimAssociatedInstance -InputObject $process -ResultClassName Win32_ProcessModule | 
                                Where-Object {{ $_.Caption -like "$drive*" }}
                            if ($modules) {{
                                $process | Select-Object ProcessId, Name, ExecutablePath
                            }}
                        }} catch {{}}
                    }} | Format-Table -HideTableHeaders
                 """],
                universal_newlines=True,
                stderr=subprocess.STDOUT,
                timeout=30
            )
            lines = output.strip().split('\n')
            for line in lines:
                parts = line.strip().split()
                if len(parts) >= 2:
                    try:
                        pid = int(parts[0])
                        process_name = parts[1]
                        process_path = ' '.join(parts[2:]) if len(parts) > 2 else ''
                        if pid and process_name:
                            processes.append({
                                'pid': pid,
                                'name': process_name,
                                'path': process_path
                            })
                    except (ValueError, IndexError):
                        pass
        except subprocess.TimeoutExpired:
            pass
        except subprocess.CalledProcessError:
            pass
        
        # 如果 CIM 方法没有结果，尝试使用简单的模块检查方法
        if not processes:
            try:
                output = subprocess.check_output(
                    ['powershell', '-Command',
                     f"""
                        $drive = '{drive_letter}'
                        Get-Process | ForEach-Object {{
                            $proc = $_
                            try {{
                                $hasModule = $false
                                foreach ($m in $_.Modules) {{
                                    if ($m.FileName -like "$drive*") {{
                                        $hasModule = $true
                                        break
                                    }}
                                }}
                                if ($hasModule) {{
                                    [PSCustomObject]@{{
                                        Id = $proc.Id
                                        Name = $proc.ProcessName
                                        Path = $proc.Path
                                    }}
                                }}
                            }} catch {{}}
                        }} | Format-Table -HideTableHeaders
                     """],
                    universal_newlines=True,
                    stderr=subprocess.STDOUT,
                    timeout=30
                )
                lines = output.strip().split('\n')
                for line in lines:
                    parts = line.strip().split()
                    if len(parts) >= 2:
                        try:
                            pid = int(parts[0])
                            process_name = parts[1]
                            process_path = ' '.join(parts[2:]) if len(parts) > 2 else ''
                            if pid and process_name:
                                processes.append({
                                    'pid': pid,
                                    'name': process_name,
                                    'path': process_path
                                })
                        except (ValueError, IndexError):
                            pass
            except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
                pass
        
        return processes

    def _get_linux_processes(self, device: Dict) -> List[Dict]:
        """获取 Linux 平台占用设备的进程"""
        processes = []
        device_id = device.get('device_id')
        mountpoint = device.get('mountpoint')

        if not device_id and not mountpoint:
            return processes

        try:
            # 检查设备文件被哪些进程占用
            if device_id:
                output = subprocess.check_output(['lsof', device_id],
                                               universal_newlines=True,
                                               stderr=subprocess.STDOUT)
                lines = output.strip().split('\n')[1:]  # 跳过表头
                for line in lines:
                    parts = line.split()
                    if len(parts) >= 2:
                        processes.append({
                            'pid': int(parts[1]),
                            'name': parts[0],
                            'path': parts[-1]
                        })

            # 检查挂载点被哪些进程占用
            if mountpoint:
                output = subprocess.check_output(['lsof', mountpoint],
                                               universal_newlines=True,
                                               stderr=subprocess.STDOUT)
                lines = output.strip().split('\n')[1:]  # 跳过表头
                for line in lines:
                    parts = line.split()
                    if len(parts) >= 2:
                        processes.append({
                            'pid': int(parts[1]),
                            'name': parts[0],
                            'path': parts[-1]
                        })
        except subprocess.CalledProcessError:
            pass
        return processes

    def _get_macos_processes(self, device: Dict) -> List[Dict]:
        """获取 macOS 平台占用设备的进程"""
        processes = []
        device_id = device.get('device_id')
        mountpoint = device.get('mountpoint')

        if not device_id and not mountpoint:
            return processes

        try:
            # 检查设备文件被哪些进程占用
            if device_id:
                output = subprocess.check_output(['lsof', f"/dev/{device_id}"],
                                               universal_newlines=True,
                                               stderr=subprocess.STDOUT)
                lines = output.strip().split('\n')[1:]  # 跳过表头
                for line in lines:
                    parts = line.split()
                    if len(parts) >= 2:
                        processes.append({
                            'pid': int(parts[1]),
                            'name': parts[0],
                            'path': parts[-1]
                        })

            # 检查挂载点被哪些进程占用
            if mountpoint:
                output = subprocess.check_output(['lsof', mountpoint],
                                               universal_newlines=True,
                                               stderr=subprocess.STDOUT)
                lines = output.strip().split('\n')[1:]  # 跳过表头
                for line in lines:
                    parts = line.split()
                    if len(parts) >= 2:
                        processes.append({
                            'pid': int(parts[1]),
                            'name': parts[0],
                            'path': parts[-1]
                        })
        except subprocess.CalledProcessError:
            pass
        return processes

    def monitor(self):
        """监控 U 盘/移动硬盘占用情况（单次模式）"""
        print(f"当前平台：{self.platform}")
        print("=" * 60)

        usb_devices = self.get_usb_devices()
        print(f"检测到 {len(usb_devices)} 个 U 盘/移动硬盘设备")
        if not usb_devices:
            print("未检测到 U 盘或移动硬盘")
            return

        for i, device in enumerate(usb_devices):
            print(f"设备 {i+1}: {device.get('description')}")
            if self.platform == 'Windows':
                print(f"  驱动器号：{device.get('drive_letter')}")
                print(f"  设备 ID: {device.get('device_id')}")
            else:
                print(f"  挂载点：{device.get('mountpoint')}")
                print(f"  设备 ID: {device.get('device_id')}")
            print(f"  大小：{device.get('size')}GB")

            processes = self.get_processes_using_device(device)
            print(f"  检测到 {len(processes)} 个占用进程")
            if processes:
                print("  被以下进程占用:")
                for process in processes:
                    print(f"    - PID: {process['pid']}, 名称：{process['name']}, 路径：{process['path']}")
            else:
                print("  未被任何进程占用")
            print("-" * 60)


class USBMonitorDaemon:
    """USB 设备监控守护进程
    支持后台持续监控、状态变化检测、自动刷新输出
    """
    
    def __init__(self, interval: int = 5):
        """
        初始化监控守护进程
        
        Args:
            interval: 检测间隔时间（秒），默认 5 秒，最小 3 秒
        """
        self.interval = max(3, interval)  # 确保不低于 3 秒
        self.monitor = USBMonitor()
        self.running = False
        self.last_devices: Dict[str, Dict] = {}  # 上次检测的设备状态
        self.stop_event = threading.Event()
        self.lock = threading.Lock()
        
    def _get_device_key(self, device: Dict) -> str:
        """生成设备的唯一标识键"""
        if self.monitor.platform == 'Windows':
            return device.get('drive_letter', device.get('device_id', ''))
        else:
            return device.get('device_id', device.get('mountpoint', ''))
    
    def _get_processes_signature(self, processes: List[Dict]) -> str:
        """生成进程列表的签名，用于快速比较"""
        if not processes:
            return ""
        # 按 PID 排序后生成签名
        sorted_pids = sorted([p['pid'] for p in processes])
        return ",".join(map(str, sorted_pids))
    
    def _detect_changes(self, current_devices: List[Dict]) -> Dict:
        """
        检测设备状态变化
        
        Returns:
            {
                'inserted': [device, ...],      # 新插入的设备
                'removed': [device, ...],       # 移除的设备
                'changed': [device, ...]        # 占用状态变化的设备
            }
        """
        changes = {
            'inserted': [],
            'removed': [],
            'changed': []
        }
        
        current_keys = set()
        
        for device in current_devices:
            key = self._get_device_key(device)
            if not key:
                continue
            current_keys.add(key)
            
            # 获取当前设备的进程占用情况
            processes = self.monitor.get_processes_using_device(device)
            device['processes'] = processes
            device['process_signature'] = self._get_processes_signature(processes)
            
            with self.lock:
                if key not in self.last_devices:
                    # 新设备插入
                    changes['inserted'].append(device)
                else:
                    # 检查占用状态是否变化
                    last_device = self.last_devices[key]
                    last_signature = last_device.get('process_signature', '')
                    current_signature = device['process_signature']
                    
                    if last_signature != current_signature:
                        changes['changed'].append(device)
        
        # 检查移除的设备
        with self.lock:
            last_keys = set(self.last_devices.keys())
            removed_keys = last_keys - current_keys
            for key in removed_keys:
                changes['removed'].append(self.last_devices[key])
        
        return changes
    
    def _update_device_state(self, devices: List[Dict]):
        """更新设备状态缓存"""
        with self.lock:
            self.last_devices = {}
            for device in devices:
                key = self._get_device_key(device)
                if key:
                    self.last_devices[key] = device.copy()
    
    def _print_header(self):
        """打印监控头部信息"""
        print("\n" + "=" * 70)
        print(f"🔍 USB 设备实时监控")
        print(f"   平台: {self.monitor.platform}")
        print(f"   检测间隔: {self.interval} 秒")
        print(f"   启动时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 70)
        print("\n💡 提示: 按 Ctrl+C 停止监控\n")
    
    def _print_device_status(self, devices: List[Dict], changes: Dict = None):
        """打印设备状态"""
        timestamp = datetime.now().strftime('%H:%M:%S')
        
        # 如果有变化，先显示变化摘要
        if changes:
            has_changes = any(changes.values())
            if has_changes:
                print(f"\n[{timestamp}] 📢 检测到状态变化:")
                
                for device in changes.get('inserted', []):
                    print(f"   🔌 设备插入: {device.get('description', 'Unknown')}")
                
                for device in changes.get('removed', []):
                    print(f"   🔌 设备移除: {device.get('description', 'Unknown')}")
                
                for device in changes.get('changed', []):
                    processes = device.get('processes', [])
                    proc_count = len(processes)
                    if proc_count > 0:
                        print(f"   ⚠️  占用变化: {device.get('description', 'Unknown')} ({proc_count} 个进程)")
                    else:
                        print(f"   ✅ 占用释放: {device.get('description', 'Unknown')}")
                print()
        
        # 显示当前设备列表
        if not devices:
            print(f"[{timestamp}] 未检测到 USB 设备")
            return
        
        print(f"[{timestamp}] 当前检测到 {len(devices)} 个 USB 设备:")
        print("-" * 70)
        
        for i, device in enumerate(devices, 1):
            processes = device.get('processes', [])
            proc_count = len(processes)
            
            # 状态图标
            if proc_count > 0:
                status_icon = "⚠️ "
                status_text = f"被 {proc_count} 个进程占用"
            else:
                status_icon = "✅ "
                status_text = "未被占用"
            
            print(f"\n{status_icon}设备 {i}: {device.get('description', 'Unknown')}")
            
            if self.monitor.platform == 'Windows':
                print(f"   驱动器号：{device.get('drive_letter', 'N/A')}")
            else:
                print(f"   挂载点：{device.get('mountpoint', 'N/A')}")
            
            print(f"   大小：{device.get('size', 0)}GB")
            print(f"   状态：{status_text}")
            
            if processes:
                print("   占用进程:")
                for proc in processes:
                    print(f"      - PID: {proc['pid']}, {proc['name']}")
        
        print("\n" + "-" * 70)
    
    def _monitor_loop(self):
        """监控主循环"""
        first_run = True
        
        while self.running and not self.stop_event.is_set():
            try:
                # 获取当前设备列表
                current_devices = self.monitor.get_usb_devices()
                
                # 为每个设备获取进程信息
                for device in current_devices:
                    device['processes'] = self.monitor.get_processes_using_device(device)
                    device['process_signature'] = self._get_processes_signature(device['processes'])
                
                if first_run:
                    # 首次运行，直接显示当前状态
                    self._print_device_status(current_devices)
                    first_run = False
                else:
                    # 检测变化
                    changes = self._detect_changes(current_devices)
                    has_changes = any(changes.values())
                    
                    # 有变化时更新显示
                    if has_changes:
                        self._print_device_status(current_devices, changes)
                
                # 更新设备状态缓存
                self._update_device_state(current_devices)
                
                # 等待下一次检测
                self.stop_event.wait(self.interval)
                
            except Exception as e:
                timestamp = datetime.now().strftime('%H:%M:%S')
                print(f"\n[{timestamp}] ❌ 监控出错: {e}")
                time.sleep(self.interval)
    
    def start(self):
        """启动监控"""
        self.running = True
        self.stop_event.clear()
        
        self._print_header()
        
        try:
            self._monitor_loop()
        except KeyboardInterrupt:
            self.stop()
    
    def stop(self):
        """停止监控"""
        self.running = False
        self.stop_event.set()
        
        print("\n\n" + "=" * 70)
        print("👋 监控已停止")
        print(f"   停止时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 70 + "\n")


def parse_arguments():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        description='USBLock - USB 设备占用检测工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python usb_lock.py                       # 单次检测模式
  python usb_lock.py --monitor             # 启动实时监控（默认 5 秒间隔）
  python usb_lock.py --monitor -i 3        # 实时监控，3 秒检测间隔
  python usb_lock.py --gui                 # 启动图形界面
  python usb_lock.py --no-admin            # 跳过管理员权限请求
        """
    )
    
    parser.add_argument(
        '--monitor', '-m',
        action='store_true',
        help='启动实时监控模式（持续运行直到按 Ctrl+C）'
    )
    
    parser.add_argument(
        '--interval', '-i',
        type=int,
        default=5,
        metavar='SECONDS',
        help='检测间隔时间（秒），默认 5 秒，最小 3 秒'
    )
    
    parser.add_argument(
        '--gui', '-g',
        action='store_true',
        help='启动图形用户界面（GUI）模式'
    )
    
    parser.add_argument(
        '--no-admin',
        action='store_true',
        help='跳过管理员权限请求（Windows 平台）'
    )
    
    return parser.parse_args()


if __name__ == "__main__":
    # 解析命令行参数
    args = parse_arguments()
    
    # GUI 模式（不请求管理员权限）
    if args.gui:
        try:
            from gui import main as gui_main
            gui_main()
        except ImportError as e:
            print(f"启动 GUI 失败: {e}")
            print("请确保已安装 tkinter（Python 内置）")
        sys.exit(0)
    
    # Windows 平台检查并请求管理员权限
    if platform.system() == 'Windows':
        if not args.no_admin:
            if not is_admin():
                if request_admin():
                    # 已请求提权，退出当前实例
                    sys.exit(0)
        else:
            print("提示：使用 --no-admin 参数，跳过管理员权限请求")
    
    # 根据参数选择运行模式
    if args.monitor:
        # 实时监控模式
        daemon = USBMonitorDaemon(interval=args.interval)
        daemon.start()
    else:
        # 单次检测模式（原有功能）
        monitor = USBMonitor()
        monitor.monitor()
        
        # 添加暂停，方便查看结果
        if platform.system() == 'Windows':
            print("\n按回车键退出...")
            input()
