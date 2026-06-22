"""
OpenCV 图像检查工具
提供截图对比、差异检测、OCR 文字识别、模板匹配等能力，
用于 UI 自动化过程中的行为校准。
"""
import os
import time
import logging
import subprocess
import sys
from typing import Optional, Dict, Tuple, List

from tools.base_tool import BaseTool

logger = logging.getLogger(__name__)

# 延迟导入 cv2 和 numpy，避免模块加载时失败
try:
    import cv2
    import numpy as np
    _CV2_AVAILABLE = True
except ImportError:
    logger.warning("opencv-python 未安装，正在尝试自动安装...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "opencv-python", "-q"])
        import cv2
        import numpy as np
        _CV2_AVAILABLE = True
    except Exception:
        _CV2_AVAILABLE = False
        logger.error("opencv-python 安装失败，请手动安装: pip install opencv-python")


class OpenCVTool(BaseTool):
    name = "opencv_tool"
    description = """基于OpenCV的图像检查工具，用于UI自动化过程中的行为校准，支持以下action：
    - screenshot_capture（截取设备屏幕，需device_sn，可选save_path）
    - compare_screenshots（对比两张截图差异，需image_path1、image_path2，可选threshold差异阈值0-1默认0.05）
    - detect_text（OCR文字识别，需image_path，可选lang语言默认ch_sim）
    - find_template（模板匹配，需image_path截图路径、template_path模板图片路径，可选threshold匹配阈值0-1默认0.8）
    - check_screen_state（综合校准：截图+OCR+对比，需device_sn，可选check_text检查文字、baseline_path基准截图路径、threshold差异阈值）
    - verify_toggle_state（校验开关/按钮状态，需device_sn、element_text元素文字、expected_state期望状态on/off，可选region_x/region_y/region_w/region_h检测区域）
    必须参数：action（操作类型）
    """

    def __init__(self):
        super().__init__()
        self._ocr_reader = None

    def _get_ocr_reader(self, lang: str = "ch_sim"):
        """延迟初始化 OCR Reader（避免每次调用都重新加载）"""
        if self._ocr_reader is None:
            try:
                import easyocr
                self._ocr_reader = easyocr.Reader([lang, "en"], gpu=False)
                logger.info("OCR Reader 初始化成功")
            except ImportError:
                raise RuntimeError("easyocr 未安装，请执行：pip install easyocr")
            except Exception as e:
                raise RuntimeError(f"OCR Reader 初始化失败：{e}")
        return self._ocr_reader

    # ==================== 动作处理器注册 ====================

    _ACTION_HANDLERS = {
        "screenshot_capture": {
            "handler": "_screenshot_capture",
            "required": ["device_sn"],
            "types": {},
        },
        "compare_screenshots": {
            "handler": "_compare_screenshots",
            "required": ["image_path1", "image_path2"],
            "types": {"threshold": float},
        },
        "detect_text": {
            "handler": "_detect_text",
            "required": ["image_path"],
            "types": {},
        },
        "find_template": {
            "handler": "_find_template",
            "required": ["image_path", "template_path"],
            "types": {"threshold": float},
        },
        "check_screen_state": {
            "handler": "_check_screen_state",
            "required": ["device_sn"],
            "types": {"threshold": float},
        },
        "verify_toggle_state": {
            "handler": "_verify_toggle_state",
            "required": ["device_sn", "element_text", "expected_state"],
            "types": {
                "region_x": int, "region_y": int,
                "region_w": int, "region_h": int,
            },
        },
    }

    def run(self, **kwargs) -> str:
        if not _CV2_AVAILABLE:
            return "错误：opencv-python 未安装，请执行 pip install opencv-python"

        action = kwargs.get("action")
        if not action:
            return "错误：缺少必填参数【action】（操作类型）"

        handler_info = self._ACTION_HANDLERS.get(action)
        if not handler_info:
            return f"错误：opencv_tool 不支持的操作类型【{action}】"

        # 校验必填参数
        handler_name = handler_info["handler"]
        required = handler_info["required"]
        param_types = handler_info["types"]

        for param_name in required:
            if not kwargs.get(param_name):
                return f"错误：操作【{action}】需传递参数【{param_name}】"

        # 类型转换
        converted = {}
        for key, value in kwargs.items():
            if key in param_types and value is not None:
                try:
                    converted[key] = param_types[key](value)
                except (ValueError, TypeError):
                    return f"错误：【{action}】的{key}参数类型错误"
            else:
                converted[key] = value

        # 执行
        try:
            handler = getattr(self, handler_name)
            return handler(**converted)
        except Exception as e:
            logger.error(f"opencv_tool [{action}] 执行失败：{e}", exc_info=True)
            return f"图像检查失败 [{action}]：{str(e)}"

    # ==================== 核心方法 ====================

    def _screenshot_capture(self, device_sn: str, save_path: str = "", **kwargs) -> str:
        """截取设备屏幕并保存（使用纯 ADB 避免 u2 版本问题）"""
        try:
            import subprocess
            if not save_path:
                save_path = os.path.join(
                    os.path.dirname(os.path.abspath(__file__)),
                    "..", "screenshots",
                    f"capture_{int(time.time())}.png"
                )
            save_dir = os.path.dirname(save_path)
            if save_dir and not os.path.exists(save_dir):
                os.makedirs(save_dir)

            # 使用 ADB 截图并拉取到本地
            subprocess.run(["adb", "-s", device_sn, "shell", "screencap", "-p", "/sdcard/screen.png"],
                          capture_output=True, timeout=10)
            result = subprocess.run(["adb", "-s", device_sn, "pull", "/sdcard/screen.png", save_path],
                                  capture_output=True, timeout=10)
            if result.returncode == 0 and os.path.exists(save_path):
                return f"截图成功，保存路径：{os.path.abspath(save_path)}"
            else:
                return f"截图失败：{result.stderr}"
        except Exception as e:
            return f"截图失败：{str(e)}"

    def _compare_screenshots(
        self,
        image_path1: str,
        image_path2: str,
        threshold: float = 0.05,
        **kwargs
    ) -> str:
        """对比两张截图，计算差异比例"""
        if not os.path.exists(image_path1):
            return f"错误：图片不存在 -> {image_path1}"
        if not os.path.exists(image_path2):
            return f"错误：图片不存在 -> {image_path2}"

        img1 = cv2.imread(image_path1)
        img2 = cv2.imread(image_path2)

        if img1 is None:
            return f"错误：无法读取图片 -> {image_path1}"
        if img2 is None:
            return f"错误：无法读取图片 -> {image_path2}"

        # 尺寸不一致时调整
        if img1.shape != img2.shape:
            img2 = cv2.resize(img2, (img1.shape[1], img1.shape[0]))

        # 计算差异
        diff = cv2.absdiff(img1, img2)
        gray_diff = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY)
        _, binary_diff = cv2.threshold(gray_diff, 30, 255, cv2.THRESH_BINARY)

        diff_ratio = np.count_nonzero(binary_diff) / binary_diff.size
        diff_percent = f"{diff_ratio * 100:.2f}%"

        # 生成差异图
        diff_save_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "..", "screenshots",
            f"diff_{int(time.time())}.png"
        )
        diff_dir = os.path.dirname(diff_save_path)
        if diff_dir and not os.path.exists(diff_dir):
            os.makedirs(diff_dir)
        # 差异区域标红
        diff_highlight = img2.copy()
        diff_highlight[binary_diff > 0] = [0, 0, 255]
        cv2.imwrite(diff_save_path, diff_highlight)

        is_similar = diff_ratio <= threshold
        status = "相似" if is_similar else "存在差异"

        return (
            f"截图对比结果：【{status}】\n"
            f"- 差异比例：{diff_percent}（阈值：{threshold * 100:.1f}%）\n"
            f"- 对比图片1：{os.path.abspath(image_path1)}\n"
            f"- 对比图片2：{os.path.abspath(image_path2)}\n"
            f"- 差异高亮图：{os.path.abspath(diff_save_path)}"
        )

    def _detect_text(self, image_path: str, lang: str = "ch_sim", **kwargs) -> str:
        """OCR 文字识别"""
        if not os.path.exists(image_path):
            return f"错误：图片不存在 -> {image_path}"

        img = cv2.imread(image_path)
        if img is None:
            return f"错误：无法读取图片 -> {image_path}"

        try:
            reader = self._get_ocr_reader(lang)
            results = reader.readtext(image_path, detail=1)

            if not results:
                return f"OCR识别结果：未检测到文字（图片：{image_path}）"

            text_lines = []
            for (bbox, text, confidence) in results:
                conf = f"{confidence * 100:.1f}%"
                text_lines.append(f"  [{conf}] {text}")

            all_text = " ".join(item[1] for item in results)
            return (
                f"OCR识别结果（共{len(results)}处）：\n"
                + "\n".join(text_lines)
                + f"\n\n完整文本：{all_text}"
            )
        except Exception as e:
            return f"OCR识别失败：{str(e)}"

    def _find_template(
        self,
        image_path: str,
        template_path: str,
        threshold: float = 0.8,
        **kwargs
    ) -> str:
        """模板匹配：在截图中查找模板图片的位置"""
        if not os.path.exists(image_path):
            return f"错误：截图不存在 -> {image_path}"
        if not os.path.exists(template_path):
            return f"错误：模板图片不存在 -> {template_path}"

        img = cv2.imread(image_path)
        template = cv2.imread(template_path)

        if img is None:
            return f"错误：无法读取截图 -> {image_path}"
        if template is None:
            return f"错误：无法读取模板 -> {template_path}"

        if template.shape[0] > img.shape[0] or template.shape[1] > img.shape[1]:
            return "错误：模板图片尺寸大于截图，无法匹配"

        # 多尺度模板匹配
        best_match = self._multi_scale_match(img, template, threshold)

        if best_match:
            max_val, max_loc, scale = best_match
            top_left = max_loc
            h, w = template.shape[:2]
            bottom_right = (top_left[0] + w, top_left[1] + h)

            # 在截图上标注匹配位置
            result_img = img.copy()
            cv2.rectangle(result_img, top_left, bottom_right, (0, 255, 0), 2)

            result_path = os.path.join(
                os.path.dirname(os.path.abspath(__file__)),
                "..", "screenshots",
                f"match_{int(time.time())}.png"
            )
            result_dir = os.path.dirname(result_path)
            if result_dir and not os.path.exists(result_dir):
                os.makedirs(result_dir)
            cv2.imwrite(result_path, result_img)

            return (
                f"模板匹配成功！\n"
                f"- 匹配置信度：{max_val * 100:.1f}%（阈值：{threshold * 100:.1f}%）\n"
                f"- 匹配位置：左上角({top_left[0]}, {top_left[1]})，"
                f"右下角({bottom_right[0]}, {bottom_right[1]})\n"
                f"- 匹配尺度：{scale:.2f}\n"
                f"- 结果图片：{os.path.abspath(result_path)}"
            )
        else:
            return (
                f"模板匹配失败：未找到匹配项\n"
                f"- 匹配阈值：{threshold * 100:.1f}%\n"
                f"- 截图：{os.path.abspath(image_path)}\n"
                f"- 模板：{os.path.abspath(template_path)}"
            )

    def _check_screen_state(
        self,
        device_sn: str,
        check_text: str = "",
        baseline_path: str = "",
        threshold: float = 0.05,
        **kwargs
    ) -> str:
        """综合校准：截图 + OCR + 可选对比"""
        # 1. 截图
        screenshot_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "..", "screenshots",
            f"check_{int(time.time())}.png"
        )
        screenshot_dir = os.path.dirname(screenshot_path)
        if screenshot_dir and not os.path.exists(screenshot_dir):
            os.makedirs(screenshot_dir)

        # 使用 ADB 截图
        try:
            import subprocess
            subprocess.run(["adb", "-s", device_sn, "shell", "screencap", "-p", "/sdcard/screen.png"],
                          capture_output=True, timeout=10)
            result = subprocess.run(["adb", "-s", device_sn, "pull", "/sdcard/screen.png", screenshot_path],
                                  capture_output=True, timeout=10)
            if result.returncode != 0 or not os.path.exists(screenshot_path):
                return f"截图失败"
        except Exception as e:
            return f"截图失败：{str(e)}"

        result_parts = [f"屏幕校准结果（设备：{device_sn}）："]
        result_parts.append(f"- 截图路径：{os.path.abspath(screenshot_path)}")

        # 2. OCR 文字检测
        try:
            reader = self._get_ocr_reader()
            ocr_results = reader.readtext(screenshot_path, detail=0)
            if ocr_results:
                all_text = " ".join(ocr_results)
                result_parts.append(f"- 屏幕文字：{all_text}")

                # 检查目标文字是否存在
                if check_text:
                    found = any(check_text in t for t in ocr_results)
                    status = "✅ 已找到" if found else "❌ 未找到"
                    result_parts.append(f"- 目标文字「{check_text}」：{status}")
            else:
                result_parts.append("- 屏幕文字：未检测到文字")
                if check_text:
                    result_parts.append(f"- 目标文字「{check_text}」：❌ 未找到（屏幕无文字）")
        except Exception as e:
            result_parts.append(f"- OCR检测失败：{str(e)}")

        # 3. 可选：与基准截图对比
        if baseline_path and os.path.exists(baseline_path):
            compare_result = self._compare_screenshots(
                image_path1=baseline_path,
                image_path2=screenshot_path,
                threshold=threshold
            )
            result_parts.append(f"- 基准对比：{compare_result}")
        elif baseline_path:
            result_parts.append(f"- 基准对比：基准图片不存在 -> {baseline_path}")

        return "\n".join(result_parts)

    def _verify_toggle_state(
        self,
        device_sn: str,
        element_text: str,
        expected_state: str,
        region_x: int = 0,
        region_y: int = 0,
        region_w: int = 0,
        region_h: int = 0,
        max_retries: int = 3,
        retry_interval: float = 1.5,
        **kwargs
    ) -> str:
        """
        校验开关/按钮状态（核心校准方法）
        通过 OCR 检测元素附近的关键词（开/关/已开启/已关闭等）判断当前状态
        支持自动重试校准
        """
        if expected_state not in ("on", "off"):
            return "错误：expected_state 参数只能是 on 或 off"

        # 状态关键词映射
        on_keywords = ["开", "已开启", "启用", "ON", "打开"]
        off_keywords = ["关", "已关闭", "禁用", "OFF", "关闭"]

        import subprocess
        screenshot_dir = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "..", "screenshots"
        )
        if not os.path.exists(screenshot_dir):
            os.makedirs(screenshot_dir)

        for attempt in range(1, max_retries + 1):
            # 截图（使用 ADB）
            ts = int(time.time())
            screenshot_path = os.path.join(screenshot_dir, f"toggle_{ts}_{attempt}.png")
            try:
                subprocess.run(["adb", "-s", device_sn, "shell", "screencap", "-p", "/sdcard/screen.png"],
                              capture_output=True, timeout=10)
                subprocess.run(["adb", "-s", device_sn, "pull", "/sdcard/screen.png", screenshot_path],
                              capture_output=True, timeout=10)
                if not os.path.exists(screenshot_path):
                    raise Exception("截图文件不存在")
            except Exception as e:
                return f"截图失败：{str(e)}"

            # 裁剪检测区域（如果指定了）
            img = cv2.imread(screenshot_path)
            if region_w > 0 and region_h > 0:
                img = img[region_y:region_y + region_h, region_x:region_x + region_w]
                crop_path = os.path.join(screenshot_dir, f"toggle_crop_{ts}_{attempt}.png")
                cv2.imwrite(crop_path, img)
                ocr_target = crop_path
            else:
                ocr_target = screenshot_path

            # OCR 检测
            try:
                reader = self._get_ocr_reader()
                ocr_results = reader.readtext(ocr_target, detail=0)
                detected_text = " ".join(ocr_results) if ocr_results else ""
            except Exception as e:
                return f"OCR检测失败：{str(e)}"

            # 判断当前状态
            current_state = self._determine_toggle_state(
                detected_text, element_text, on_keywords, off_keywords
            )

            if current_state is None:
                if attempt < max_retries:
                    time.sleep(retry_interval)
                    continue
                return (
                    f"⚠️ 无法确定元素「{element_text}」的状态\n"
                    f"- OCR检测文本：{detected_text}\n"
                    f"- 已重试{max_retries}次\n"
                    f"- 截图：{os.path.abspath(screenshot_path)}"
                )

            is_correct = (current_state == "on" and expected_state == "on") or \
                         (current_state == "off" and expected_state == "off")

            if is_correct:
                state_text = "开启" if current_state == "on" else "关闭"
                expected_text = "开启" if expected_state == "on" else "关闭"
                return (
                    f"✅ 校准通过：元素「{element_text}」状态正确\n"
                    f"- 期望状态：{expected_text}\n"
                    f"- 实际状态：{state_text}\n"
                    f"- OCR检测文本：{detected_text}\n"
                    f"- 校准次数：第{attempt}次\n"
                    f"- 截图：{os.path.abspath(screenshot_path)}"
                )

            # 状态不对，等待后重试
            if attempt < max_retries:
                time.sleep(retry_interval)

        # 所有重试都失败
        state_text = "开启" if current_state == "on" else "关闭"
        expected_text = "开启" if expected_state == "on" else "关闭"
        return (
            f"❌ 校准失败：元素「{element_text}」状态不正确\n"
            f"- 期望状态：{expected_text}\n"
            f"- 实际状态：{state_text}\n"
            f"- OCR检测文本：{detected_text}\n"
            f"- 已重试{max_retries}次均失败\n"
            f"- 截图：{os.path.abspath(screenshot_path)}\n"
            f"- 建议：请检查操作步骤是否正确，或手动确认设备状态"
        )

    # ==================== 辅助方法 ====================

    @staticmethod
    def _multi_scale_match(
        img: np.ndarray,
        template: np.ndarray,
        threshold: float,
        scales: Optional[List[float]] = None
    ) -> Optional[Tuple[float, Tuple[int, int], float]]:
        """多尺度模板匹配"""
        if scales is None:
            scales = [0.5, 0.75, 1.0, 1.25, 1.5]

        best_match = None
        best_val = 0

        for scale in scales:
            if scale != 1.0:
                resized_template = cv2.resize(
                    template, None, fx=scale, fy=scale,
                    interpolation=cv2.INTER_AREA
                )
                if resized_template.shape[0] > img.shape[0] or \
                   resized_template.shape[1] > img.shape[1]:
                    continue
            else:
                resized_template = template

            result = cv2.matchTemplate(img, resized_template, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(result)

            if max_val > best_val:
                best_val = max_val
                best_match = (max_val, max_loc, scale)

        if best_match and best_match[0] >= threshold:
            return best_match
        return None

    @staticmethod
    def _determine_toggle_state(
        detected_text: str,
        element_text: str,
        on_keywords: List[str],
        off_keywords: List[str]
    ) -> Optional[str]:
        """
        根据 OCR 文本判断开关状态
        优先查找元素文字附近的上下文关键词
        """
        text_lower = detected_text.lower()

        # 查找元素文字在文本中的位置，分析其附近的上下文
        element_pos = text_lower.find(element_text.lower())
        if element_pos >= 0:
            # 取元素文字前后50个字符作为上下文
            context_start = max(0, element_pos - 50)
            context_end = min(len(text_lower), element_pos + len(element_text) + 50)
            context = text_lower[context_start:context_end]
        else:
            context = text_lower

        # 统计开/关关键词出现次数
        on_count = sum(1 for kw in on_keywords if kw.lower() in context)
        off_count = sum(1 for kw in off_keywords if kw.lower() in context)

        if on_count > off_count:
            return "on"
        elif off_count > on_count:
            return "off"
        return None
