from tools.base_tool import BaseTool
import subprocess
import shlex


class AdbTool(BaseTool):
    name = "adb_tool"
    description = "用于执行ADB指令（操作Android设备），支持参数：device_sn（设备SN号，可选，多设备时必填）、cmd（ADB指令内容，例如'shell dumpsys window | grep mCurrentFocus'）"

    def run(self, **kwargs):
        # 获取参数：设备SN（可选）、ADB指令（必填）
        device_sn = kwargs.get("device_sn")
        adb_cmd = kwargs.get("cmd")

        if not adb_cmd:
            return "错误：缺少ADB指令参数（cmd）"

        # 拼接完整ADB指令（带设备SN）
        full_cmd = ["adb"]
        if device_sn:
            full_cmd.extend(["-s", device_sn])
        full_cmd.extend(shlex.split(adb_cmd))  # 拆分指令避免注入风险

        try:
            # 执行ADB指令
            result = subprocess.run(
                full_cmd,
                capture_output=True,
                check=True
            )
            # 提取应用包名（针对`dumpsys window`的结果）
            output = result.stdout.decode('utf-8', errors='ignore').strip()
            if "mCurrentFocus" in adb_cmd:
                # 解析包名（例如从"mCurrentFocus=Window{... u0 com.android.clock/com.android.clock.ClockActivity}"中提取）
                package_name = output.split(" ")[-1].split("/")[0]
                return f"当前页面应用包名：{package_name}"
            return f"ADB指令执行结果：\n{output}"

        except subprocess.CalledProcessError as e:
            stderr = e.stderr.decode('utf-8', errors='ignore').strip() if e.stderr else ""
            return f"ADB执行失败：\n错误输出：{stderr}"
        except Exception as e:
            return f"ADB工具异常：{str(e)}"