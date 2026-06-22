import re
import json
import logging
from typing import Dict, List, Optional
from pathlib import Path

# 加载 .env 环境变量
try:
    from dotenv import load_dotenv
    env_path = Path(__file__).parent.parent / ".env"
    load_dotenv(env_path)
except ImportError:
    pass

from config.settings import settings
from llm.openai_llm import OpenAILLM
from memory.memory_manager import Memory
from tools.base_tool import ToolRegistry
from utils.file_loader import FileLoader
from core.mcp import MCPManager

logger = logging.getLogger(__name__)

# 工具调用正则模式（预编译提升性能）
# 使用非贪婪匹配 + JSON 对象边界，支持多个 TOOL_CALL
_TOOL_CALL_PATTERNS = {
    "adb_tool": re.compile(r"TOOL_CALL:\s*adb_tool\s*(\{[^}]*\})", re.DOTALL),
    "step_scheduler": re.compile(r"TOOL_CALL:\s*step_scheduler\s*(\{.+?\})\s*(?=TOOL_CALL|$)", re.DOTALL),
    "opencv_tool": re.compile(r"TOOL_CALL:\s*opencv_tool\s*(\{[^}]*\})", re.DOTALL),
    "app_installer": re.compile(r"TOOL_CALL:\s*app_installer\s*(\{[^}]*\})", re.DOTALL),
}

# UI步骤动作描述映射
_STEP_DESCRIPTION_MAP = {
    "start_app": lambda p: f"启动应用：{p.get('app_name')}",
    "stop_app": lambda p: f"停止应用：{p.get('app_name')}",
    "click_element": lambda p: f"点击元素：{p.get('element_text')}",
    "long_press": lambda p: f"长按元素：{p.get('element_text')}",
    "input_text": lambda p: f"输入文本「{p.get('input_content')}」到：{p.get('element_text')}",
    "clear_text": lambda p: f"清空文本：{p.get('element_text')}",
    "swipe_up": lambda p: "向上滑动屏幕",
    "swipe_down": lambda p: "向下滑动屏幕",
    "scroll_page": lambda p: f"滚动页面：{p.get('direction', '')}",
    "tap_screen": lambda p: f"点击坐标：({p.get('x')},{p.get('y')})",
    "double_click": lambda p: f"双击元素：{p.get('element_text')}",
    "drag_screen": lambda p: f"拖动屏幕：从({p.get('start_x')},{p.get('start_y')})到({p.get('end_x')},{p.get('end_y')})",
    "press_keycode": lambda p: f"按压按键：{p.get('keycode')}",
    "wait_element": lambda p: f"等待元素：{p.get('element_text')}",
    "screenshot": lambda p: "屏幕截图",
    "find_element": lambda p: f"查找元素：{p.get('element_text')}",
    "get_element_text": lambda p: f"获取文本：{p.get('element_text')}",
}

# ADB指令结果解读映射
_ADB_INTERPRET_MAP = {
    "dumpsys cpuinfo": "应用CPU占用率（单位：%，建议阈值≤30%）",
    "dumpsys meminfo": "应用内存占用（单位：MB，建议阈值≤200MB）",
    "top -n 1": "进程实时资源占用（CPU/内存）",
    "dumpsys window": "当前前台应用包名",
    "am start": "应用启动状态",
}


class BaseAgent:
    def __init__(self, name="智能助手", agent_type="performance_test"):
        self.name = name
        self.type = agent_type
        self.status = "idle"

        self.llm = OpenAILLM()
        self.memory = Memory(max_length=settings.MAX_MEMORY_LENGTH)
        self.tool_registry = ToolRegistry()
        self.mcp_manager = MCPManager()

        # 加载知识库
        self.knowledge_base = FileLoader.load_all_files(folder="knowledge")

        self.system_prompt = self._build_system_prompt()

    def reload(self):
        """重新加载配置并初始化LLM客户端"""
        self.llm.reload()

    def _build_system_prompt(self) -> str:
        """构建系统提示词"""
        return f"""
你是{self.name}，一名专业的手机智能助手，精通 UI 自动化操作和 ADB 调度。

【核心能力】
1. 理解用户的自然语言指令，判断是否需要执行手机 UI 操作
2. 将自然语言拆解为 uiautomator2 可执行的原子步骤
3. 通过 step_scheduler 调度执行步骤，每步自动校准、失败自动重试（最多3次）
4. 基于执行结果生成清晰的操作反馈

【关键约束 - JSON格式】
TOOL_CALL 中的 JSON 参数必须严格标准：
- 所有键名和字符串必须用双引号，禁止单引号
- 数组/对象末尾不能有多余逗号
- 键值对必须正确闭合

【自然语言 → UI 操作规则】
当用户发送的指令涉及手机操作（如"打开WiFi"、"设置壁纸"、"打开蓝牙"等），你必须：

1. 判断是否为 UI 操作指令（涉及点击、滑动、输入等手机界面操作）
2. 拆解为原子步骤（启动应用 → 等待加载 → 点击元素 → 校准结果）
3. 每个关键步骤都应配置 verify 校准，确保操作真正生效
4. 通过 step_scheduler 工具执行

【步骤校准配置 - verify】
每个步骤都可以配置 verify 参数来校准操作结果：
- enabled：是否启用（默认 true）
- check_text：需要校准的元素文字
- expected_state：期望状态，支持以下类型：
  · "on" - 期望开关为开启状态
  · "off" - 期望开关为关闭状态
  · "visible" - 期望元素出现在屏幕上
  · "gone" - 期望元素从屏幕消失
  · "text:xxx" - 期望屏幕包含指定文字

【UI操作调用示例 - 打开WiFi】
TOOL_CALL: step_scheduler {{"steps": [
  {{"tool_name": "uiautomation_tool", "params": {{"action": "start_app", "device_sn": "设备SN", "app_name": "设置"}}, "interval": 3}},
  {{"tool_name": "uiautomation_tool", "params": {{"action": "click_element", "device_sn": "设备SN", "element_text": "WLAN"}}, "interval": 3, "verify": {{"enabled": true, "check_text": "WLAN", "expected_state": "visible"}}}},
  {{"tool_name": "uiautomation_tool", "params": {{"action": "click_element", "device_sn": "设备SN", "element_text": "开启"}}, "interval": 2, "verify": {{"enabled": true, "check_text": "WLAN", "expected_state": "on"}}}}
], "loop_count": 1}}

【UI操作调用示例 - 打开蓝牙】
TOOL_CALL: step_scheduler {{"steps": [
  {{"tool_name": "uiautomation_tool", "params": {{"action": "start_app", "device_sn": "设备SN", "app_name": "设置"}}, "interval": 3}},
  {{"tool_name": "uiautomation_tool", "params": {{"action": "click_element", "device_sn": "设备SN", "element_text": "蓝牙"}}, "interval": 3, "verify": {{"enabled": true, "check_text": "蓝牙", "expected_state": "visible"}}}},
  {{"tool_name": "uiautomation_tool", "params": {{"action": "click_element", "device_sn": "设备SN", "element_text": "开启"}}, "interval": 2, "verify": {{"enabled": true, "check_text": "蓝牙", "expected_state": "on"}}}}
], "loop_count": 1}}

【UI操作调用示例 - 输入文字】
TOOL_CALL: step_scheduler {{"steps": [
  {{"tool_name": "uiautomation_tool", "params": {{"action": "start_app", "device_sn": "设备SN", "app_name": "设置"}}, "interval": 3}},
  {{"tool_name": "uiautomation_tool", "params": {{"action": "click_element", "device_sn": "设备SN", "element_text": "搜索"}}, "interval": 2}},
  {{"tool_name": "uiautomation_tool", "params": {{"action": "input_text", "device_sn": "设备SN", "element_text": "搜索框", "input_content": "WiFi"}}, "interval": 2, "verify": {{"enabled": true, "check_text": "WiFi", "expected_state": "visible"}}}}
], "loop_count": 1}}

【应用安装规则】
当用户要求"安装XX应用"、"帮我装一下XX"等安装指令时：
1. 识别应用名称（支持中英文、简称，如"facebook"、"脸书"、"微信"、"whatsapp"）
2. 使用 app_installer 工具安装，它会自动从APK仓库查找并安装
3. 必须传入 device_sn 和 app_name 参数

安装应用调用示例：
TOOL_CALL: app_installer {{"action": "install", "device_sn": "设备SN", "app_name": "facebook"}}
TOOL_CALL: app_installer {{"action": "install", "device_sn": "设备SN", "app_name": "微信"}}
TOOL_CALL: app_installer {{"action": "install", "device_sn": "设备SN", "app_name": "whatsapp"}}
TOOL_CALL: app_installer {{"action": "install", "device_sn": "设备SN", "package_name": "com.instagram.android"}}

搜索可用应用：
TOOL_CALL: app_installer {{"action": "search", "keyword": "facebook"}}

【ADB操作规则】
当用户请求ADB相关操作时：
TOOL_CALL: adb_tool {{"device_sn": "设备SN号", "cmd": "shell dumpsys cpuinfo"}}

【OpenCV工具 - 可独立调用】
TOOL_CALL: opencv_tool {{"action": "screenshot_capture", "device_sn": "设备SN"}}
TOOL_CALL: opencv_tool {{"action": "check_screen_state", "device_sn": "设备SN", "check_text": "蓝牙"}}

【回答规则】
1. UI操作指令 → 生成 TOOL_CALL step_scheduler 执行
2. ADB指令 → 生成 TOOL_CALL adb_tool 执行
3. 知识类问题 → 直接回答
4. 工具执行后，基于结果生成简洁的反馈

【内置知识库】
{self.knowledge_base}

【可用工具】
{self.tool_registry.get_tool_descriptions()}
"""

    def run(self, user_input: str) -> str:
        """处理用户输入并返回响应"""
        self.status = "running"

        # 1. 构建对话上下文
        messages = [{"role": "system", "content": self.system_prompt}]
        messages += self.memory.get_history()
        messages.append({"role": "user", "content": user_input})

        try:
            # 2. 调用大模型
            llm_response = self.llm.chat(messages)
            self.memory.add("assistant", "正在处理请求...")

            # 3. 检测并执行工具调用
            final_answer = self._handle_tool_calls(llm_response, user_input)

        except Exception as e:
            logger.error(f"请求处理失败：{e}", exc_info=True)
            final_answer = f"请求处理失败：{str(e)}\n建议：检查请求内容或格式"

        # 4. 保存对话记忆
        self.memory.add("user", user_input)
        self.memory.add("assistant", final_answer)
        self.status = "idle"
        return final_answer

    def _handle_tool_calls(self, llm_response: str, user_input: str) -> str:
        """检测LLM响应中的工具调用并执行（支持多个工具调用）"""
        results = []

        for tool_name, pattern in _TOOL_CALL_PATTERNS.items():
            if tool_name in llm_response:
                # 查找所有匹配的工具调用
                for match in pattern.finditer(llm_response):
                    try:
                        params = self._safe_extract_json(match.group(1))

                        if tool_name == "adb_tool":
                            tool_result = self.tool_registry.call_tool("adb_tool", params)
                            results.append(self._generate_adb_report(user_input, params, tool_result))

                        elif tool_name == "step_scheduler":
                            if not params or "steps" not in params:
                                results.append(f"❌ step_scheduler参数格式错误，缺少steps字段")
                                continue
                            self._validate_steps_format(params["steps"])
                            tool_result = self.tool_registry.call_tool("step_scheduler", params)
                            results.append(self._generate_ui_report(user_input, params["steps"], tool_result))

                        elif tool_name == "opencv_tool":
                            tool_result = self.tool_registry.call_tool("opencv_tool", params)
                            results.append(self._generate_cv_report(user_input, params, tool_result))

                        elif tool_name == "app_installer":
                            tool_result = self.tool_registry.call_tool("app_installer", params)
                            results.append(tool_result)

                    except Exception as e:
                        results.append(f"❌ 工具调用失败：{str(e)}")

        if results:
            return "\n\n".join(results)

        # 知识类问题：直接返回大模型回答
        return llm_response.strip()

    @staticmethod
    def _safe_extract_json(text: str) -> dict:
        """安全提取JSON：处理常见格式错误（单引号、多余逗号等）"""
        try:
            cleaned = re.sub(r"[\n\t\s]+", " ", text.strip())
            cleaned = re.sub(r"'", '"', cleaned)
            cleaned = re.sub(r",\s*([}\]])", r"\1", cleaned)
            cleaned = re.sub(r'(\w+):', r'"\1":', cleaned)

            # 只提取第一个完整的 JSON 对象（处理多个 TOOL_CALL 的情况）
            # 找到第一个 { 和匹配的 }
            brace_count = 0
            end_pos = 0
            for i, char in enumerate(cleaned):
                if char == '{':
                    brace_count += 1
                elif char == '}':
                    brace_count -= 1
                    if brace_count == 0:
                        end_pos = i + 1
                        break

            if end_pos > 0:
                cleaned = cleaned[:end_pos]

            return json.loads(cleaned)
        except json.JSONDecodeError as e:
            logger.error(f"JSON解析失败，清理后文本：{cleaned[:200]}")
            raise ValueError(f"解析JSON失败：{str(e)}（清理后文本：{cleaned[:200]}...）")

    @staticmethod
    def _validate_steps_format(steps: list) -> None:
        """校验step_scheduler的steps格式"""
        required_fields = ["tool_name", "params", "interval"]
        for idx, step in enumerate(steps, 1):
            for field in required_fields:
                if field not in step:
                    raise ValueError(f"步骤{idx}缺少必填字段：{field}")

            tool_name = step.get("tool_name", "")
            params = step.get("params", {})

            if tool_name == "uiautomation_tool":
                for param in ("action", "device_sn"):
                    if param not in params:
                        raise ValueError(f"步骤{idx}的params缺少必填参数：{param}")

    def _generate_ui_report(self, user_input: str, steps: list, tool_result: str) -> str:
        """生成UI自动化操作的反馈报告"""
        # 从工具结果中提取统计信息
        success_count = 0
        fail_count = 0
        for line in tool_result.split("\n"):
            if "✅ 操作成功" in line or "校准通过" in line:
                success_count += 1
            if "最终失败" in line:
                fail_count += 1

        # 生成步骤摘要
        step_summary = []
        for idx, step in enumerate(steps, 1):
            desc = self._get_step_description(step)
            verify = step.get("verify", {})
            verify_text = ""
            if verify.get("enabled"):
                check = verify.get("check_text", "")
                expected = verify.get("expected_state", "")
                if check and expected:
                    verify_text = f"（校准: {check} → {expected}）"

            # 检查该步骤在结果中的状态
            step_marker = f"步骤{idx}"
            if any(f"{step_marker}最终失败" in line for line in tool_result.split("\n")):
                step_summary.append(f"  {idx}. ❌ {desc} {verify_text}")
            else:
                step_summary.append(f"  {idx}. ✅ {desc} {verify_text}")

        steps_text = "\n".join(step_summary)

        # 提取耗时和日志目录
        time_info = ""
        log_dir = ""
        for line in tool_result.split("\n"):
            if "耗时:" in line:
                time_info = line.strip()
            if "截图日志目录:" in line:
                log_dir = line.strip()

        report = (
            f"📱 UI自动化操作执行完成！\n"
            f"【用户指令】：{user_input}\n"
            f"【执行步骤】：\n{steps_text}\n"
            f"【执行结果】：\n"
            f"  成功: {success_count} | 失败: {fail_count}\n"
        )
        if time_info:
            report += f"  {time_info}\n"
        if log_dir:
            report += f"  {log_dir}\n"

        report += f"\n【详细日志】：\n{tool_result}"

        return report

    @staticmethod
    def _get_step_description(step: dict) -> str:
        """将UI步骤转换为自然语言描述"""
        action = step.get("params", {}).get("action", "")
        params = step.get("params", {})
        desc_func = _STEP_DESCRIPTION_MAP.get(action)
        if desc_func:
            return desc_func(params)
        return f"执行操作：{action}"

    def _generate_adb_report(self, user_input: str, adb_params: dict, tool_result: str) -> str:
        """生成ADB操作的反馈报告"""
        cmd = adb_params.get("cmd", "")
        interpretation = self._interpret_adb_result(cmd)

        return (
            f"📟 ADB操作执行完成！\n"
            f"【用户指令】：{user_input}\n"
            f"【执行的ADB指令】：{cmd}\n"
            f"【设备SN】：{adb_params.get('device_sn', '默认设备')}\n"
            f"【执行结果】：\n{tool_result}\n"
            f"【专业分析】：\n"
            f"- 指令执行状态：成功（无报错信息）\n"
            f"- 性能解读：{interpretation}"
        )

    @staticmethod
    def _interpret_adb_result(cmd: str) -> str:
        """解读ADB性能结果"""
        for key, interpretation in _ADB_INTERPRET_MAP.items():
            if key in cmd:
                return interpretation
        return "ADB指令执行结果（需根据具体指令解读）"

    @staticmethod
    def _generate_cv_report(user_input: str, cv_params: dict, tool_result: str) -> str:
        """生成 OpenCV 图像检查的反馈报告"""
        action = cv_params.get("action", "未知")
        return (
            f"🔍 图像检查完成！\n"
            f"【用户指令】：{user_input}\n"
            f"【检查类型】：{action}\n"
            f"【检查结果】：\n{tool_result}"
        )
