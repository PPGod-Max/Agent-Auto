# base_tool.py
class BaseTool:
    """工具基类：所有工具必须继承此类"""
    name: str = ""
    description: str = ""

    def run(self, **kwargs):
        raise NotImplementedError("子类必须实现 run 方法")


# 全局单例存储
_tool_registry_instance = None


class ToolRegistry:
    """工具注册中心：统一管理所有工具（单例模式）"""

    def __new__(cls):
        global _tool_registry_instance
        if _tool_registry_instance is None:
            _tool_registry_instance = super().__new__(cls)
            _tool_registry_instance._initialized = False
        return _tool_registry_instance

    def __init__(self):
        # 避免重复初始化
        if getattr(self, '_initialized', False):
            return
        self._initialized = True
        self.tools = {}
        self._register_all()

    def _register_all(self):
        """自动注册所有工具（只执行一次）"""
        if self.tools:  # 如果已经注册过，跳过
            return

        # 导入所有工具类
        from tools.calculator import CalculatorTool
        from tools.time_tool import TimeTool
        from tools.search_tool import SearchTool
        from tools.uiautomation_tool import UIAutomationTool
        from tools.adb_tool import AdbTool
        from tools.step_scheduler import StepSchedulerTool
        from tools.system_info_tool import SystemInfoTool
        from tools.opencv_tool import OpenCVTool
        from tools.app_installer import AppInstallerTool

        # 注册普通工具
        tool_classes = [
            CalculatorTool,
            TimeTool,
            SearchTool,
            UIAutomationTool,
            AdbTool,
            SystemInfoTool,
            OpenCVTool,
            AppInstallerTool,
        ]
        for cls in tool_classes:
            tool = cls()
            self.tools[tool.name] = tool

        # 注册 StepSchedulerTool
        step_scheduler = StepSchedulerTool(tool_registry=self)
        self.tools[step_scheduler.name] = step_scheduler

    def call_tool(self, tool_name: str, params: dict):
        """调用指定工具"""
        if tool_name not in self.tools:
            return f"错误：未找到工具 -> {tool_name}"
        try:
            return self.tools[tool_name].run(**params)
        except Exception as e:
            return f"工具执行失败：{str(e)}"

    def get_tool_descriptions(self):
        """获取所有工具描述"""
        desc_list = []
        for tool in self.tools.values():
            desc_list.append(f"- {tool.name}：{tool.description}")
        return "\n".join(desc_list)
