import re
import json


def parse_tool_call(response: str) -> tuple:
    """解析LLM响应中的工具调用指令

    Returns:
        (success: bool, tool_name: str, params: dict)
    """
    # 简单正则匹配启动应用的自然语言指令
    start_app_pattern = r"启动(\S+)功能(\d+)?次?"
    match = re.search(start_app_pattern, response)
    if match:
        app_name = match.group(1)
        count = match.group(2) if match.group(2) else 1
        params = {"action": "start_app", "app_name": app_name, "count": int(count)}
        return True, "uiautomation_tool", params

    # TOOL_CALL 格式解析
    pattern = r"TOOL_CALL:\s*(\w+)\s*(\{.*?\})"
    match = re.search(pattern, response, re.DOTALL)
    if not match:
        return False, "", {}

    tool_name = match.group(1)
    try:
        params = json.loads(match.group(2))
        return True, tool_name, params
    except json.JSONDecodeError:
        return False, "", {}
