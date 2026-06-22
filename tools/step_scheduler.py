"""
步骤调度器 - 核心执行引擎
负责按步骤执行 UI 自动化操作，每步执行后自动校准，
失败时自动重试（最多3次），并保留截图日志。
"""
from tools.base_tool import BaseTool
import time
import os
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

# 截图日志保存目录
SCREENSHOT_LOG_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..", "screenshots", "step_logs"
)


class StepSchedulerTool(BaseTool):
    name = "step_scheduler"
    description = """用于按步骤执行UI自动化操作，支持每步执行后自动校准、失败重试和截图日志。
    参数：
    - steps（步骤列表，每个步骤包含）：
      - tool_name：工具名（如 uiautomation_tool、adb_tool）
      - params：工具参数（必须包含 action、device_sn）
      - interval：步间间隔秒数（默认3）
      - verify（可选，校准配置）：
        - enabled：是否启用校准（true/false，默认true）
        - check_text：校准文字（OCR检测目标，如"蓝牙"、"WLAN"）
        - expected_state：期望状态（on/off/visible/gone/text:xxx）
        - max_retries：最大重试次数（默认3）
    - loop_count：循环次数（默认1）
    
    校准模式说明：
    - expected_state 为 on/off：校验开关状态
    - expected_state 为 visible：校验元素是否可见
    - expected_state 为 gone：校验元素是否消失
    - expected_state 为 text:xxx：校验屏幕是否包含指定文字
    """

    def __init__(self, tool_registry):
        super().__init__()
        self.tool_registry = tool_registry

    def run(self, **kwargs):
        steps = kwargs.get("steps")
        loop_count = kwargs.get("loop_count", 1)

        if not steps:
            return "错误：缺少有效的步骤列表（steps）"

        if not isinstance(steps, list):
            return f"错误：steps 必须是列表，实际类型：{type(steps).__name__}"

        # 确保截图日志目录存在
        os.makedirs(SCREENSHOT_LOG_DIR, exist_ok=True)

        # 创建本次执行的日志目录
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_dir = os.path.join(SCREENSHOT_LOG_DIR, f"run_{timestamp}")
        os.makedirs(log_dir, exist_ok=True)

        result_log = []
        total_start = time.time()
        success_count = 0
        fail_count = 0

        try:
            for loop in range(loop_count):
                result_log.append(f"========== 第{loop + 1}/{loop_count}次循环 ==========")

                for idx, step in enumerate(steps):
                    # 防御性处理
                    if not isinstance(step, dict):
                        result_log.append(f"步骤{idx + 1}失败：步骤格式错误")
                        fail_count += 1
                        continue

                    tool_name = step.get("tool_name", "")
                    tool_params = step.get("params", {})
                    interval = step.get("interval", 3)
                    verify_config = step.get("verify", {})

                    if not tool_name:
                        result_log.append(f"步骤{idx + 1}失败：缺少工具名")
                        fail_count += 1
                        continue

                    if not isinstance(tool_params, dict):
                        result_log.append(f"步骤{idx + 1}失败：params格式错误")
                        fail_count += 1
                        continue

                    # 获取设备SN（用于截图日志命名）
                    device_sn = tool_params.get("device_sn", "unknown")
                    action_name = tool_params.get("action", "unknown")

                    # ===== 执行步骤（带重试） =====
                    step_success, step_result = self._execute_step_with_retry(
                        idx=idx,
                        tool_name=tool_name,
                        tool_params=tool_params,
                        verify_config=verify_config,
                        log_dir=log_dir,
                        device_sn=device_sn,
                        action_name=action_name,
                        max_retries=3
                    )

                    result_log.append(step_result)

                    if step_success:
                        success_count += 1
                    else:
                        fail_count += 1

                    # 步间间隔（最后一步不等待）
                    if idx < len(steps) - 1:
                        result_log.append(f"等待{interval}秒...")
                        time.sleep(interval)

            # ===== 汇总报告 =====
            total_time = time.time() - total_start
            result_log.append("")
            result_log.append("=" * 50)
            result_log.append(f"执行完毕 | 成功: {success_count} | 失败: {fail_count} | 耗时: {total_time:.1f}秒")
            result_log.append(f"截图日志目录: {os.path.abspath(log_dir)}")
            result_log.append("=" * 50)

            return "\n".join(result_log)

        except Exception as e:
            logger.error(f"步骤调度异常：{e}", exc_info=True)
            return f"步骤调度失败：{str(e)}\n已执行日志：\n" + "\n".join(result_log)

    def _execute_step_with_retry(
        self,
        idx: int,
        tool_name: str,
        tool_params: dict,
        verify_config: dict,
        log_dir: str,
        device_sn: str,
        action_name: str,
        max_retries: int = 3
    ) -> tuple:
        """
        执行单个步骤，支持失败重试和自动校准。
        返回: (success: bool, result_text: str)
        """
        step_label = f"步骤{idx + 1}"
        log_lines = []

        # 判断是否需要校准
        verify_enabled = verify_config.get("enabled", True)  # 默认启用校准

        for attempt in range(1, max_retries + 1):
            log_lines.append(f"--- {step_label}（第{attempt}/{max_retries}次尝试）---")
            log_lines.append(f"  调用: {tool_name} | 参数: {tool_params}")

            # 1. 执行操作
            try:
                tool_result = self.tool_registry.call_tool(tool_name, tool_params)
            except Exception as e:
                tool_result = f"执行异常：{str(e)}"

            log_lines.append(f"  结果: {tool_result}")

            # 2. 判断操作是否成功
            is_success = self._check_step_success(tool_result)

            if is_success:
                log_lines.append(f"  状态: ✅ 操作成功")
            else:
                # 操作失败，保存失败截图
                fail_screenshot = self._save_failure_screenshot(device_sn, log_dir, idx, attempt)
                if fail_screenshot:
                    log_lines.append(f"  状态: ❌ 操作失败（截图: {fail_screenshot}）")
                else:
                    log_lines.append(f"  状态: ❌ 操作失败")

            # 3. 如果操作成功且需要校准，执行校准
            if is_success and verify_enabled:
                verify_ok, verify_msg = self._run_verification(
                    tool_params, verify_config, idx, log_dir, attempt
                )
                log_lines.append(f"  {verify_msg}")

                if not verify_ok:
                    # 校准失败，记录截图
                    is_success = False

            # 4. 如果成功，直接返回
            if is_success:
                return True, "\n".join(log_lines)

            # 5. 失败后等待重试
            if attempt < max_retries:
                log_lines.append(f"  ⏳ 等待2秒后重试...")
                time.sleep(2)

        # 所有重试都失败
        log_lines.append(f"  ❌ {step_label}最终失败（已重试{max_retries}次）")
        return False, "\n".join(log_lines)

    def _check_step_success(self, tool_result: str) -> bool:
        """判断单步操作是否成功"""
        if not tool_result:
            return False

        # 失败关键词
        fail_keywords = [
            "失败", "错误", "超时", "未找到", "异常",
            "error", "fail", "timeout", "not found",
        ]

        result_lower = tool_result.lower()
        for kw in fail_keywords:
            if kw in result_lower:
                return False

        return True

    def _run_verification(
        self,
        tool_params: dict,
        verify_config: dict,
        step_idx: int,
        log_dir: str,
        attempt: int
    ) -> tuple:
        """
        执行 OpenCV 校准。
        返回: (success: bool, message: str)
        """
        device_sn = tool_params.get("device_sn", "")
        check_text = verify_config.get("check_text", "")
        expected_state = verify_config.get("expected_state", "")
        max_retries = verify_config.get("max_retries", 2)

        if not device_sn:
            return True, "🔍 校准跳过：无设备SN"

        if not check_text or not expected_state:
            return True, "🔍 校准跳过：未配置校准参数"

        # 根据期望状态类型选择校准方式
        if expected_state in ("on", "off"):
            # 开关状态校准
            return self._verify_toggle(device_sn, check_text, expected_state, max_retries, log_dir, step_idx, attempt)
        elif expected_state == "visible":
            # 元素可见性校准
            return self._verify_visible(device_sn, check_text, max_retries, log_dir, step_idx, attempt)
        elif expected_state == "gone":
            # 元素消失校准
            return self._verify_gone(device_sn, check_text, max_retries, log_dir, step_idx, attempt)
        elif expected_state.startswith("text:"):
            # 文字内容校准
            target_text = expected_state[5:]  # 去掉 "text:" 前缀
            return self._verify_text_contains(device_sn, target_text, max_retries, log_dir, step_idx, attempt)
        else:
            return True, f"🔍 校准跳过：不支持的期望状态类型「{expected_state}」"

    def _verify_toggle(self, device_sn, check_text, expected_state, max_retries, log_dir, step_idx, attempt):
        """校验开关状态（on/off）"""
        verify_params = {
            "action": "verify_toggle_state",
            "device_sn": device_sn,
            "element_text": check_text,
            "expected_state": expected_state,
            "max_retries": max_retries,
        }
        try:
            result = self.tool_registry.call_tool("opencv_tool", verify_params)
            if "✅" in result:
                return True, f"🔍 校准通过：{check_text} 状态正确（{expected_state}）"
            else:
                return False, f"🔍 校准失败：{result}"
        except Exception as e:
            return False, f"🔍 校准异常：{str(e)}"

    def _verify_visible(self, device_sn, check_text, max_retries, log_dir, step_idx, attempt):
        """校验元素是否可见"""
        verify_params = {
            "action": "check_screen_state",
            "device_sn": device_sn,
            "check_text": check_text,
        }
        try:
            result = self.tool_registry.call_tool("opencv_tool", verify_params)
            if "已找到" in result or "✅" in result:
                return True, f"🔍 校准通过：元素「{check_text}」已出现"
            else:
                return False, f"🔍 校准失败：元素「{check_text}」未出现"
        except Exception as e:
            return False, f"🔍 校准异常：{str(e)}"

    def _verify_gone(self, device_sn, check_text, max_retries, log_dir, step_idx, attempt):
        """校验元素是否消失"""
        verify_params = {
            "action": "check_screen_state",
            "device_sn": device_sn,
            "check_text": check_text,
        }
        try:
            result = self.tool_registry.call_tool("opencv_tool", verify_params)
            if "未找到" in result or "❌" in result:
                return True, f"🔍 校准通过：元素「{check_text}」已消失"
            else:
                return False, f"🔍 校准失败：元素「{check_text}」仍然存在"
        except Exception as e:
            return False, f"🔍 校准异常：{str(e)}"

    def _verify_text_contains(self, device_sn, target_text, max_retries, log_dir, step_idx, attempt):
        """校验屏幕是否包含指定文字"""
        verify_params = {
            "action": "check_screen_state",
            "device_sn": device_sn,
            "check_text": target_text,
        }
        try:
            result = self.tool_registry.call_tool("opencv_tool", verify_params)
            if "已找到" in result or "✅" in result:
                return True, f"🔍 校准通过：屏幕包含文字「{target_text}」"
            else:
                return False, f"🔍 校准失败：屏幕未包含文字「{target_text}」"
        except Exception as e:
            return False, f"🔍 校准异常：{str(e)}"

    def _save_failure_screenshot(self, device_sn: str, log_dir: str, step_idx: int, attempt: int) -> str:
        """操作失败时保存截图日志"""
        try:
            screenshot_path = os.path.join(log_dir, f"fail_step{step_idx + 1}_attempt{attempt}.png")
            screenshot_params = {
                "action": "screenshot_capture",
                "device_sn": device_sn,
                "save_path": screenshot_path,
            }
            result = self.tool_registry.call_tool("opencv_tool", screenshot_params)
            if "成功" in result:
                return os.path.abspath(screenshot_path)
        except Exception as e:
            logger.warning(f"保存失败截图失败: {e}")
        return ""
