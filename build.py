"""
USBLock - 打包脚本
生成包含 handle.exe 的独立可执行文件
"""
import os
import subprocess
import sys

def main():
    # 检查是否安装了 pyinstaller
    try:
        import PyInstaller
    except ImportError:
        print("正在安装 pyinstaller...")
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'pyinstaller'])
    
    # 获取脚本所在目录
    script_dir = os.path.dirname(os.path.abspath(__file__))
    handle_dir = os.path.join(script_dir, 'tools', 'Handle')
    
    # 检查 Handle 目录是否存在
    if not os.path.exists(handle_dir):
        print(f"错误：找不到 Handle 目录：{handle_dir}")
        print("请确保 handle.exe 在 tools/Handle 目录中")
        return 1
    
    # 构建 pyinstaller 命令
    cmd = [
        sys.executable, '-m', 'PyInstaller',
        '--onefile',
        '--name', 'USBLock',
        '--add-data', f'{handle_dir};Handle',
        '--hidden-import', 'ctypes',
        '--console',
        os.path.join(script_dir, 'usb_lock.py')
    ]
    
    # 如果有图标文件，添加图标
    icon_path = os.path.join(script_dir, 'assets', 'icon.ico')
    if os.path.exists(icon_path):
        cmd.extend(['--icon', icon_path])
    
    print("=" * 60)
    print("开始打包 USBLock...")
    print("=" * 60)
    print(f"命令：{' '.join(cmd)}")
    print()
    
    # 执行打包
    try:
        subprocess.check_call(cmd)
        print()
        print("=" * 60)
        print("打包完成！")
        print("=" * 60)
        dist_file = os.path.join(script_dir, 'dist', 'USBLock.exe')
        print(f"可执行文件位置：{dist_file}")
        print()
    except subprocess.CalledProcessError as e:
        print()
        print("=" * 60)
        print("打包失败！")
        print("=" * 60)
        print(f"错误信息：{e}")
        return 1
    
    return 0

if __name__ == '__main__':
    sys.exit(main())
