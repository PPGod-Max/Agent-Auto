import os
import time
import threading
import subprocess
import logging
import uiautomator2 as u2
from typing import Optional, Tuple

logger = logging.getLogger(__name__)


class ScreenMirrorTool:
    """屏幕镜像工具 - 实时显示手机屏幕内容"""

    def __init__(self):
        self._is_running = False
        self._thread = None
        self._device_sn = None
        self._on_frame_callback = None
        self._screen_size = (0, 0)
        self._device = None

    def get_screen_size(self, device_sn: str) -> Tuple[int, int]:
        """获取手机屏幕尺寸"""
        try:
            result = subprocess.run(
                ["adb", "-s", device_sn, "shell", "wm", "size"],
                capture_output=True, timeout=5
            )
            stdout = result.stdout.decode('utf-8', errors='ignore')
            if result.returncode == 0 and 'x' in stdout:
                parts = stdout.strip().split('x')
                w = int(parts[0].split(':')[-1])
                h = int(parts[1])
                self._screen_size = (w, h)
                return w, h
        except subprocess.TimeoutExpired:
            logger.warning(f"获取屏幕尺寸超时: {device_sn}")
        except Exception as e:
            logger.error(f"获取屏幕尺寸失败: {e}")
        self._screen_size = (1080, 1920)
        return 1080, 1920

    def start_mirror(self, device_sn: str, on_frame_callback):
        """开始屏幕镜像"""
        if self._is_running:
            self.stop_mirror()

        self._device_sn = device_sn
        self._on_frame_callback = on_frame_callback
        self._is_running = True

        try:
            self._device = u2.connect(device_sn)
            logger.info(f"已连接设备: {device_sn}")
        except Exception as e:
            logger.error(f"连接设备失败: {e}")
            self._is_running = False
            return

        self._thread = threading.Thread(target=self._mirror_loop, daemon=True)
        self._thread.start()

    def stop_mirror(self):
        """停止屏幕镜像"""
        self._is_running = False
        if self._thread:
            self._thread.join(timeout=2)
            self._thread = None
        self._device = None
        logger.info("屏幕镜像已停止")

    def _mirror_loop(self):
        """屏幕镜像循环"""
        while self._is_running and self._device:
            try:
                img = self._device.screenshot()
                if img is not None and self._on_frame_callback:
                    self._on_frame_callback(img)
            except Exception as e:
                logger.warning(f"截图失败: {e}")
                time.sleep(0.5)
                continue

            time.sleep(0.1)

    @property
    def is_running(self) -> bool:
        """是否正在运行"""
        return self._is_running

    def click(self, x: int, y: int):
        """在指定坐标点击手机屏幕"""
        if self._device:
            try:
                self._device.click(x, y)
            except Exception as e:
                logger.error(f"点击失败: ({x}, {y}) - {e}")

    def press_back(self):
        """模拟返回键"""
        if self._device:
            try:
                self._device.press("back")
            except Exception as e:
                logger.error(f"返回键失败: {e}")

    def press_home(self):
        """模拟Home键"""
        if self._device:
            try:
                self._device.press("home")
            except Exception as e:
                logger.error(f"Home键失败: {e}")

    def press_recent(self):
        """模拟最近任务键"""
        if self._device:
            try:
                self._device.press("recent")
            except Exception as e:
                logger.error(f"最近任务键失败: {e}")

    def swipe(self, start_x: int, start_y: int, end_x: int, end_y: int, duration: float = 0.2):
        """在手机屏幕上滑动"""
        if self._device:
            try:
                self._device.swipe(start_x, start_y, end_x, end_y, duration=duration)
            except Exception as e:
                logger.warning(f"滑动失败(带duration): {e}")
                try:
                    self._device.swipe(start_x, start_y, end_x, end_y)
                except Exception as e2:
                    logger.error(f"滑动失败: {e2}")

    @property
    def screen_size(self) -> Tuple[int, int]:
        """获取屏幕尺寸"""
        return self._screen_size
