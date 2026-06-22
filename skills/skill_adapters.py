"""技能适配类：将工具封装为面向用户的技能，补充自然语言描述"""

from .base_skill import BaseSkill


# ------------------------------
# 计算器技能
# ------------------------------
class CalculatorSkill(BaseSkill):
    name = "calculator"
    description = "数学计算技能，支持加减乘除、括号等常见数学表达式计算，需要传入计算表达式参数"
    tool_name = "calculator"

    def run(self, **kwargs):
        expression = kwargs.get("expression")
        if not expression:
            return "错误：计算技能需要传入「expression」参数（例如：1+2*3）"
        return self._call_tool({"expression": expression})


# ------------------------------
# 时间技能
# ------------------------------
class TimeSkill(BaseSkill):
    name = "current_time"
    description = "获取当前系统时间技能，无需传入任何参数，返回格式为YYYY-MM-DD HH:MM:SS的当前时间"
    tool_name = "current_time"

    def run(self, **kwargs):
        return self._call_tool({})


# ------------------------------
# 搜索技能
# ------------------------------
class SearchSkill(BaseSkill):
    name = "search"
    description = "联网搜索技能，用于查询实时信息、新闻、知识、未知内容等，需要传入「query」参数（搜索关键词）"
    tool_name = "search"

    def run(self, **kwargs):
        query = kwargs.get("query")
        if not query:
            return "错误：搜索技能需要传入「query」参数（搜索关键词）"
        return self._call_tool({"query": query})


# ------------------------------
# 系统信息技能
# ------------------------------
class SystemInfoSkill(BaseSkill):
    name = "system_info"
    description = "获取电脑系统信息技能，无需传入参数，返回系统版本、CPU核心数及占用率、内存使用情况、磁盘总容量等信息"
    tool_name = "system_info"

    def run(self, **kwargs):
        return self._call_tool({})


# ------------------------------
# ADB技能
# ------------------------------
class AdbSkill(BaseSkill):
    name = "adb_tool"
    description = "Android设备ADB操作技能，用于执行ADB指令操作Android设备，必填参数：「cmd」（ADB指令内容）；可选参数：「device_sn」（设备SN号，多设备时必填）"
    tool_name = "adb_tool"

    def run(self, **kwargs):
        cmd = kwargs.get("cmd")
        if not cmd:
            return "错误：ADB技能需要传入「cmd」参数（ADB指令内容，例如：shell dumpsys window | grep mCurrentFocus）"
        device_sn = kwargs.get("device_sn", "")
        return self._call_tool({"device_sn": device_sn, "cmd": cmd})


# ------------------------------
# UI自动化技能
# ------------------------------
class UIAutomationSkill(BaseSkill):
    name = "uiautomation_tool"
    description = """Android设备UI自动化操作技能，支持启动应用、停止应用、滑动屏幕、点击元素等操作，
必填参数：
- action：操作类型（start_app/stop_app/swipe_up/swipe_down/click_element/find_element/drag_screen/long_press）
- device_sn：设备SN号
可选参数（根据action适配）：
- app_name：应用名称（start_app/stop_app时必填）
- element_text：元素文本（click_element/find_element/long_press时必填）
- start_x/start_y/end_x/end_y：拖动坐标（drag_screen时必填）
- duration：长按时长（long_press时可选，默认2秒）"""
    tool_name = "uiautomation_tool"

    def run(self, **kwargs):
        # 必选参数校验
        action = kwargs.get("action")
        device_sn = kwargs.get("device_sn")
        if not action:
            return "错误：UI自动化技能需要传入「action」参数（操作类型）"
        if not device_sn:
            return "错误：UI自动化技能需要传入「device_sn」参数（设备SN号）"

        # 补充参数适配
        params = {
            "action": action,
            "device_sn": device_sn,
            "app_name": kwargs.get("app_name", ""),
            "element_text": kwargs.get("element_text", ""),
            "start_x": kwargs.get("start_x", ""),
            "start_y": kwargs.get("start_y", ""),
            "end_x": kwargs.get("end_x", ""),
            "end_y": kwargs.get("end_y", ""),
            "duration": kwargs.get("duration", 2)
        }
        return self._call_tool(params)


# ------------------------------
# 步骤调度技能
# ------------------------------
class StepSchedulerSkill(BaseSkill):
    name = "step_scheduler"
    description = """步骤调度技能，用于按指定步骤和时间间隔循环执行操作，
必填参数：
- steps：步骤列表（每个步骤包含tool_name（工具名）、params（工具参数）、interval（步间间隔秒数，可选，默认5秒））
可选参数：
- loop_count：循环次数（默认1次）"""
    tool_name = "step_scheduler"

    def run(self, **kwargs):
        steps = kwargs.get("steps")
        if not steps or not isinstance(steps, list):
            return "错误：步骤调度技能需要传入有效的「steps」参数（步骤列表，类型为数组）"
        loop_count = kwargs.get("loop_count", 1)
        return self._call_tool({"steps": steps, "loop_count": loop_count})