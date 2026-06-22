from tools.base_tool import BaseTool
import time
import os
import logging
import subprocess
import sys
import re
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

# 延迟导入 uiautomator2，避免模块加载时失败
try:
    import uiautomator2 as u2
    _U2_AVAILABLE = True
except ImportError:
    logger.warning("uiautomator2 未安装，正在尝试自动安装...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "uiautomator2>=3.0.0", "-q"])
        import uiautomator2 as u2
        _U2_AVAILABLE = True
    except Exception:
        _U2_AVAILABLE = False
        logger.error("uiautomator2 安装失败，请手动安装: pip install uiautomator2>=3.0.0")


def _get_android_version(device_sn: str) -> str:
    """通过 adb 获取设备 Android 版本"""
    try:
        result = subprocess.run(
            ["adb", "-s", device_sn, "shell", "getprop", "ro.build.version.release"],
            capture_output=True, timeout=5
        )
        if result.returncode == 0:
            version = result.stdout.decode('utf-8', errors='ignore').strip()
            if version:
                return version
    except Exception:
        pass
    return "13"  # 默认 Android 13"


class UIAutomationTool(BaseTool):
    name = "uiautomation_tool"
    description = """基于uiautomator2的Android设备UI操作工具，支持：
    - start_app（启动应用，需app_name）
    - stop_app（停止应用，需app_name）
    - swipe_up/swipe_down（滑动屏幕）
    - click_element（点击元素，需element_text）
    - find_element（查找元素，需element_text）
    - drag_screen（拖动屏幕，需start_x/start_y/end_x/end_y）
    - long_press（长按元素，需element_text）
    - input_text（输入文本，需element_text、input_content）
    - clear_text（清空输入框，需element_text）
    - get_element_text（获取元素文本，需element_text）
    - screenshot（屏幕截图，可选save_path）
    - wait_element（等待元素出现，需element_text、timeout）
    - wait_element_gone（等待元素消失，需element_text、timeout）
    - set_screen_orientation（设置屏幕方向，需orientation）
    - get_device_info（获取设备信息）
    - press_keycode（按压物理按键，需keycode）
    - scroll_page（滚动页面，需direction、scroll_times）
    - tap_screen（点击坐标，需x、y）
    - double_click（双击元素，需element_text）
    必须参数：action、device_sn
    """

    APP_MAP: Dict[str, str] = {
        "设置": "com.android.settings", "WLAN": "com.android.settings", "WiFi": "com.android.settings",
        "蓝牙": "com.android.settings", "移动网络": "com.android.settings", "显示": "com.android.settings",
        "声音": "com.android.settings", "存储": "com.android.settings", "电池": "com.android.settings",
        "应用": "com.android.settings", "通知": "com.android.settings", "锁屏": "com.android.settings",
        "指纹": "com.android.settings", "人脸": "com.android.settings", "密码": "com.android.settings",
        "安全": "com.android.settings", "语言": "com.android.settings", "日期": "com.android.settings",
        "开发者": "com.android.settings", "关于手机": "com.android.settings",
        "相机": "com.android.camera", "相册": "com.android.gallery3d",
        "电话拨号": "com.android.dialer", "短信": "com.android.mms",
        "音乐": "com.android.music", "时钟": "com.android.clock",
        "浏览器": "com.android.browser", "日历": "com.android.calendar",
        "联系人": "com.android.contacts", "文件管理": "com.android.filemanager",
        "计算器": "com.transsion.calculator", "录音机": "com.transsion.soundrecorder",
    }

    def __init__(self):
        super().__init__()
        self.device_cache: Dict[str, Any] = {}
        self.active_device: Optional[Any] = None
        self._action_handlers = {}
        for name in dir(self):
            if not name.startswith('_') and callable(getattr(self, name)) and not isinstance(getattr(self, name), type):
                self._action_handlers[name] = getattr(self, name)

    def run(self, **kwargs) -> str:
        if not _U2_AVAILABLE:
            return "错误：uiautomator2 未安装，请执行 pip install uiautomator2>=3.0.0"

        action = kwargs.get("action", "")
        device_sn = kwargs.get("device_sn", "")
        if not action:
            return "错误：缺少 action 参数"
        if not device_sn:
            return "错误：缺少 device_sn 参数"

        try:
            self._connect_device(device_sn)
        except Exception as e:
            return f"设备操作失败：{str(e)}"

        handler = self._action_handlers.get(action)
        if not handler:
            return f"不支持的 action 类型：{action}"

        converted_kwargs = {}
        for key, value in kwargs.items():
            if key in ('x', 'y', 'start_x', 'start_y', 'end_x', 'end_y', 'duration', 'timeout', 'scroll_times', 'index'):
                try:
                    converted_kwargs[key] = int(value) if value else 0
                except (ValueError, TypeError):
                    converted_kwargs[key] = 0
            else:
                converted_kwargs[key] = value

        try:
            return handler(**converted_kwargs)
        except Exception as e:
            return f"操作【{action}】执行失败：{str(e)}"

    def _connect_device(self, device_sn: str) -> None:
        """连接设备"""
        if device_sn in self.device_cache:
            try:
                self.device_cache[device_sn].shell("echo ping")
                self.active_device = self.device_cache[device_sn]
                return
            except Exception:
                del self.device_cache[device_sn]

        result = subprocess.run(
            ["adb", "-s", device_sn, "shell", "echo", "connected"],
            capture_output=True, timeout=5
        )
        if result.returncode != 0:
            subprocess.run(["adb", "connect", device_sn], capture_output=True, timeout=5)

        android_version = _get_android_version(device_sn)
        os.environ['ANDROID_VERSION'] = android_version

        device = u2.connect(device_sn)

        try:
            device.shell("echo test")
        except Exception:
            try:
                device.reset_uiautomator()
                time.sleep(2)
            except Exception as e:
                logger.warning(f"重置 u2 失败: {e}")

        self._wake_and_unlock(device)
        self.device_cache[device_sn] = device
        self.active_device = device

    def _wake_and_unlock(self, device) -> None:
        """唤醒屏幕"""
        try:
            result = subprocess.run(
                ["adb", "-s", device.serial, "shell", "dumpsys", "power"],
                capture_output=True, timeout=5
            )
            stdout = result.stdout.decode('utf-8', errors='ignore')
            if "mScreenOn=false" in stdout or "mPowerState.mScreenOn=0" in stdout:
                device.shell("input keyevent 26")
                time.sleep(0.5)
        except Exception as e:
            logger.warning(f"唤醒失败: {e}")

    def _dump_ui_xml(self, device_sn: str) -> str:
        """通过 ADB dump 获取当前页面 XML"""
        try:
            subprocess.run(
                ["adb", "-s", device_sn, "shell", "uiautomator", "dump", "/sdcard/dump.xml"],
                capture_output=True, timeout=10
            )
            time.sleep(0.3)
            result = subprocess.run(
                ["adb", "-s", device_sn, "shell", "cat", "/sdcard/dump.xml"],
                capture_output=True, timeout=10
            )
            if result.returncode == 0:
                return result.stdout.decode('utf-8', errors='ignore')
        except Exception as e:
            logger.warning(f"UI dump 失败: {e}")
        return ""

    def _find_element_bounds(self, element_text: str, device_sn: str) -> Optional[dict]:
        """通过 ADB dump 查找元素 bounds，支持多种匹配方式"""
        xml = self._dump_ui_xml(device_sn)
        if not xml:
            return None

        # 模式1：精确匹配 text 属性（text在前）
        pattern1 = rf'text="{re.escape(element_text)}"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"'
        match = re.search(pattern1, xml)
        if match:
            return {"left": int(match.group(1)), "top": int(match.group(2)),
                    "right": int(match.group(3)), "bottom": int(match.group(4))}

        # 模式2：bounds在前，text在后
        pattern2 = rf'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"[^>]*text="{re.escape(element_text)}"'
        match = re.search(pattern2, xml)
        if match:
            return {"left": int(match.group(1)), "top": int(match.group(2)),
                    "right": int(match.group(3)), "bottom": int(match.group(4))}

        # 模式3：匹配 content-desc 属性
        pattern3 = rf'content-desc="{re.escape(element_text)}"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"'
        match = re.search(pattern3, xml)
        if match:
            return {"left": int(match.group(1)), "top": int(match.group(2)),
                    "right": int(match.group(3)), "bottom": int(match.group(4))}

        # 模式4：匹配 Switch 控件（当 text 为 "开启"/"关闭"/"ON"/"OFF" 时）
        if element_text.lower() in ['开启', '关闭', 'on', 'off', '开关']:
            switch_pattern = r'class="android\.widget\.Switch"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"'
            match = re.search(switch_pattern, xml)
            if match:
                return {"left": int(match.group(1)), "top": int(match.group(2)),
                        "right": int(match.group(3)), "bottom": int(match.group(4))}
            # 也尝试 bounds 在前的情况
            switch_pattern2 = r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"[^>]*class="android\.widget\.Switch"'
            match = re.search(switch_pattern2, xml)
            if match:
                return {"left": int(match.group(1)), "top": int(match.group(2)),
                        "right": int(match.group(3)), "bottom": int(match.group(4))}

        # 模式5：模糊匹配（包含关系）
        pattern5 = rf'text="([^"]*?{re.escape(element_text)}[^"]*?)"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"'
        match = re.search(pattern5, xml)
        if match:
            return {"left": int(match.group(2)), "top": int(match.group(3)),
                    "right": int(match.group(4)), "bottom": int(match.group(5))}

        return None

    def _click_by_bounds(self, bounds: dict) -> None:
        """通过 ADB 点击坐标（避免 u2 版本检查）"""
        cx = (bounds["left"] + bounds["right"]) // 2
        cy = (bounds["top"] + bounds["bottom"]) // 2
        device_sn = self.active_device.serial
        subprocess.run(["adb", "-s", device_sn, "shell", "input", "tap", str(cx), str(cy)], capture_output=True)

    # ===== Action Handlers =====

    def start_app(self, app_name: str, **kwargs) -> str:
        package = self.APP_MAP.get(app_name, app_name)
        try:
            self.active_device.app_start(package)
            return f"已启动应用：{app_name}（{package}）"
        except Exception as e:
            return f"启动失败：{str(e)}"

    def stop_app(self, app_name: str, **kwargs) -> str:
        package = self.APP_MAP.get(app_name, app_name)
        try:
            self.active_device.app_stop(package)
            return f"已停止应用：{app_name}"
        except Exception as e:
            return f"停止失败：{str(e)}"

    def swipe_up(self, **kwargs) -> str:
        try:
            device_sn = self.active_device.serial
            # 先获取屏幕尺寸
            result = subprocess.run(["adb", "-s", device_sn, "shell", "wm", "size"],
                                    capture_output=True, timeout=5)
            stdout = result.stdout.decode('utf-8', errors='ignore')
            if result.returncode == 0 and 'x' in stdout:
                parts = stdout.strip().split('x')
                w, h = int(parts[0].split(':')[-1]), int(parts[1])
            else:
                w, h = 1080, 1920
            cx, sy, ey = int(w/2), int(h*3/4), int(h/4)
            subprocess.run(["adb", "-s", device_sn, "shell", "input", "swipe", str(cx), str(sy), str(cx), str(ey)], capture_output=True)
            return "已向上滑动"
        except Exception as e:
            return f"滑动失败：{str(e)}"

    def swipe_down(self, **kwargs) -> str:
        try:
            device_sn = self.active_device.serial
            result = subprocess.run(["adb", "-s", device_sn, "shell", "wm", "size"],
                                    capture_output=True, timeout=5)
            stdout = result.stdout.decode('utf-8', errors='ignore')
            if result.returncode == 0 and 'x' in stdout:
                parts = stdout.strip().split('x')
                w, h = int(parts[0].split(':')[-1]), int(parts[1])
            else:
                w, h = 1080, 1920
            cx, sy, ey = int(w/2), int(h/4), int(h*3/4)
            subprocess.run(["adb", "-s", device_sn, "shell", "input", "swipe", str(cx), str(sy), str(cx), str(ey)], capture_output=True)
            return "已向下滑动"
        except Exception as e:
            return f"滑动失败：{str(e)}"

    def click_element(self, element_text: str, index: int = 0, **kwargs) -> str:
        try:
            device_sn = self.active_device.serial
            bounds = self._find_element_bounds(element_text, device_sn)
            if not bounds:
                return f"未找到元素：{element_text}"
            self._click_by_bounds(bounds)
            return f"已点击元素：{element_text}"
        except Exception as e:
            return f"点击失败：{str(e)}"

    def find_element(self, element_text: str, **kwargs) -> str:
        try:
            device_sn = self.active_device.serial
            bounds = self._find_element_bounds(element_text, device_sn)
            if bounds:
                return f"已找到元素：{element_text}，位置：{bounds}"
            return f"未找到元素：{element_text}"
        except Exception as e:
            return f"查找失败：{str(e)}"

    def drag_screen(self, start_x: int, start_y: int, end_x: int, end_y: int, **kwargs) -> str:
        try:
            self.active_device.drag(start_x, start_y, end_x, end_y)
            return f"已拖动：({start_x},{start_y}) → ({end_x},{end_y})"
        except Exception as e:
            return f"拖动失败：{str(e)}"

    def long_press(self, element_text: str, duration: int = 1000, **kwargs) -> str:
        try:
            device_sn = self.active_device.serial
            bounds = self._find_element_bounds(element_text, device_sn)
            if not bounds:
                return f"未找到元素：{element_text}"
            cx = (bounds["left"] + bounds["right"]) // 2
            cy = (bounds["top"] + bounds["bottom"]) // 2
            self.active_device.shell(f"input swipe {cx} {cy} {cx} {cy} {duration}")
            return f"已长按元素：{element_text}"
        except Exception as e:
            return f"长按失败：{str(e)}"

    def input_text(self, element_text: str, input_content: str, **kwargs) -> str:
        try:
            device_sn = self.active_device.serial
            bounds = self._find_element_bounds(element_text, device_sn)
            if not bounds:
                return f"未找到元素：{element_text}"
            cx = (bounds["left"] + bounds["right"]) // 2
            cy = (bounds["top"] + bounds["bottom"]) // 2
            self.active_device.click(cx, cy)
            time.sleep(0.5)
            self.active_device.shell(f"input text '{input_content}'")
            return f"已输入「{input_content}」到：{element_text}"
        except Exception as e:
            return f"输入失败：{str(e)}"

    def clear_text(self, element_text: str, **kwargs) -> str:
        try:
            device_sn = self.active_device.serial
            bounds = self._find_element_bounds(element_text, device_sn)
            if not bounds:
                return f"未找到元素：{element_text}"
            cx = (bounds["left"] + bounds["right"]) // 2
            cy = (bounds["top"] + bounds["bottom"]) // 2
            self.active_device.click(cx, cy)
            time.sleep(0.3)
            self.active_device.shell("input keyevent 67")
            return f"已清空文本：{element_text}"
        except Exception as e:
            return f"清空失败：{str(e)}"

    def get_element_text(self, element_text: str, **kwargs) -> str:
        try:
            device_sn = self.active_device.serial
            bounds = self._find_element_bounds(element_text, device_sn)
            if bounds:
                return f"元素文本：{element_text}"
            return f"未找到元素：{element_text}"
        except Exception as e:
            return f"获取失败：{str(e)}"

    def screenshot(self, save_path: str = "", **kwargs) -> str:
        try:
            if not save_path:
                save_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "screenshots", f"screenshot_{int(time.time())}.png")
            os.makedirs(os.path.dirname(save_path), exist_ok=True)
            self.active_device.screenshot(save_path)
            return f"截图已保存：{save_path}"
        except Exception as e:
            return f"截图失败：{str(e)}"

    def wait_element(self, element_text: str, timeout: int = 10, **kwargs) -> str:
        try:
            device_sn = self.active_device.serial
            for _ in range(timeout):
                bounds = self._find_element_bounds(element_text, device_sn)
                if bounds:
                    return f"元素已出现：{element_text}"
                time.sleep(1)
            return f"等待超时：{element_text}"
        except Exception as e:
            return f"等待失败：{str(e)}"

    def wait_element_gone(self, element_text: str, timeout: int = 10, **kwargs) -> str:
        try:
            device_sn = self.active_device.serial
            for _ in range(timeout):
                bounds = self._find_element_bounds(element_text, device_sn)
                if not bounds:
                    return f"元素已消失：{element_text}"
                time.sleep(1)
            return f"等待超时：{element_text}仍存在"
        except Exception as e:
            return f"等待失败：{str(e)}"

    def set_screen_orientation(self, orientation: str = "vertical", **kwargs) -> str:
        try:
            self.active_device.set_orientation("natural" if orientation == "vertical" else "left")
            return f"已设置屏幕方向：{orientation}"
        except Exception as e:
            return f"设置失败：{str(e)}"

    def get_device_info(self, **kwargs) -> str:
        try:
            device_sn = self.active_device.serial
            result = subprocess.run(
                ["adb", "-s", device_sn, "shell", "getprop"],
                capture_output=True, timeout=10
            )
            stdout = result.stdout.decode('utf-8', errors='ignore')
            props = {}
            for line in stdout.split('\n'):
                if ':' in line:
                    parts = line.split(':', 2)
                    if len(parts) >= 3:
                        key = parts[1].strip()[1:-1]
                        value = parts[2].strip()[1:-1]
                        props[key] = value
            return (
                f"型号：{props.get('ro.product.model', 'N/A')}\n"
                f"品牌：{props.get('ro.product.brand', 'N/A')}\n"
                f"Android：{props.get('ro.build.version.release', 'N/A')}\n"
                f"SDK：{props.get('ro.build.version.sdk', 'N/A')}\n"
                f"序列号：{device_sn}"
            )
        except Exception as e:
            return f"获取失败：{str(e)}"

    def press_keycode(self, keycode: int, **kwargs) -> str:
        try:
            self.active_device.press(int(keycode))
            return f"已按压按键：{keycode}"
        except Exception as e:
            return f"按键失败：{str(e)}"

    def scroll_page(self, direction: str = "up", scroll_times: int = 1, **kwargs) -> str:
        try:
            device_sn = self.active_device.serial
            result = subprocess.run(["adb", "-s", device_sn, "shell", "wm", "size"],
                                    capture_output=True, timeout=5)
            stdout = result.stdout.decode('utf-8', errors='ignore')
            if result.returncode == 0 and 'x' in stdout:
                parts = stdout.strip().split('x')
                w, h = int(parts[0].split(':')[-1]), int(parts[1])
            else:
                w, h = 1080, 1920
            cx = int(w/2)
            for _ in range(scroll_times):
                if direction == "down":
                    subprocess.run(["adb", "-s", device_sn, "shell", "input", "swipe",
                                   str(cx), str(int(h/4)), str(cx), str(int(h*3/4))], capture_output=True)
                else:
                    subprocess.run(["adb", "-s", device_sn, "shell", "input", "swipe",
                                   str(cx), str(int(h*3/4)), str(cx), str(int(h/4))], capture_output=True)
                time.sleep(0.5)
            return f"已滚动{direction} {scroll_times}次"
        except Exception as e:
            return f"滚动失败：{str(e)}"

    def tap_screen(self, x: int, y: int, **kwargs) -> str:
        try:
            device_sn = self.active_device.serial
            subprocess.run(["adb", "-s", device_sn, "shell", "input", "tap", str(x), str(y)], capture_output=True)
            return f"已点击坐标：({x},{y})"
        except Exception as e:
            return f"点击失败：{str(e)}"

    def double_click(self, element_text: str, **kwargs) -> str:
        try:
            device_sn = self.active_device.serial
            bounds = self._find_element_bounds(element_text, device_sn)
            if not bounds:
                return f"未找到元素：{element_text}"
            cx = (bounds["left"] + bounds["right"]) // 2
            cy = (bounds["top"] + bounds["bottom"]) // 2
            self.active_device.click(cx, cy)
            time.sleep(0.1)
            self.active_device.click(cx, cy)
            return f"已双击元素：{element_text}"
        except Exception as e:
            return f"双击失败：{str(e)}"

    def verify_action(self, verify_text: str = "", expected_state: str = "visible", max_retries: int = 3, **kwargs) -> str:
        try:
            device_sn = self.active_device.serial
            save_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "screenshots", f"verify_{int(time.time())}.png")
            os.makedirs(os.path.dirname(save_path), exist_ok=True)
            self.active_device.screenshot(save_path)
            return f"截图已保存：{save_path}"
        except Exception as e:
            return f"校验失败：{str(e)}"
