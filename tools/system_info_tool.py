import platform
import psutil
from tools.base_tool import BaseTool


class SystemInfoTool(BaseTool):
    name = "system_info"
    description = "获取电脑系统信息：CPU、内存、磁盘、系统版本，无参数"

    def run(self, **kwargs):
        try:
            system = platform.system()
            release = platform.release()
            cpu_count = psutil.cpu_count(logical=True)
            cpu_usage = f"{psutil.cpu_percent(interval=0.5)}%"

            mem = psutil.virtual_memory()
            memory_total = f"{mem.total // (1024 ** 3)}GB"
            memory_used = f"{mem.used // (1024 ** 3)}GB"

            # 跨平台磁盘路径适配
            disk_path = "C:\\" if system == "Windows" else "/"
            disk = psutil.disk_usage(disk_path)
            disk_total = f"{disk.total // (1024 ** 3)}GB"

            return (
                f"🖥️ 系统信息\n"
                f"系统：{system} {release}\n"
                f"CPU 核心：{cpu_count} | 占用：{cpu_usage}\n"
                f"内存：{memory_used}/{memory_total}\n"
                f"磁盘：{disk_total}"
            )
        except Exception as e:
            return f"获取系统信息失败：{str(e)}"
