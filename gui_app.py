# -*- coding: utf-8 -*-
"""
智能Agent控制台 - CustomTkinter 桌面版
完全移植 Vue 版本布局
直接双击运行或: python gui_app.py
"""
import os
import sys
import uuid
import subprocess
import threading
import re
import webbrowser
import tkinter as tk
import logging
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

# 添加项目根目录到路径（必须在最前面）
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

# 配置日志
logger = logging.getLogger(__name__)

# 尝试导入 CustomTkinter，如果没有则安装
try:
    import customtkinter as ctk
except ImportError:
    print("正在安装 customtkinter...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "customtkinter", "-q"])
    import customtkinter as ctk

try:
    from PIL import Image, ImageTk, ImageDraw
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "Pillow", "-q"])
    from PIL import Image, ImageTk, ImageDraw

from config.ui_config import ui_config
from config.settings import settings
from tools.screen_mirror_tool import ScreenMirrorTool

# 使用统一配置的颜色字典
COLORS = ui_config.get_colors_dict()


# ================== ADB 工具函数 ==================

def run_adb(cmd, timeout=10):
    """执行 ADB 命令"""
    try:
        r = subprocess.run(f"adb {cmd}", shell=True, capture_output=True,
                          text=True, timeout=timeout, encoding="utf-8", errors="replace")
        return r.stdout.strip()
    except Exception:
        return ""


def get_adb_devices():
    """获取 ADB 设备列表"""
    output = run_adb("devices")
    devices = []
    for line in output.split("\n")[1:]:
        line = line.strip()
        if not line:
            continue
        parts = line.split("\t")
        if len(parts) != 2:
            continue
        sn, status = parts
        if status == "device":
            model = run_adb(f"-s {sn} shell getprop ro.product.model")
            android_version = run_adb(f"-s {sn} shell getprop ro.build.version.release")
            battery_str = run_adb(f"-s {sn} shell dumpsys battery", timeout=5)
            battery = 0
            for bline in battery_str.split("\n"):
                if "level" in bline:
                    try:
                        battery = int(bline.split(":")[1].strip())
                    except (ValueError, IndexError):
                        pass
                    break
            devices.append({
                "sn": sn,
                "status": "connected",
                "model": model or sn,
                "android_version": android_version or "未知",
                "battery": battery,
            })
        elif status in ("unauthorized", "offline"):
            devices.append({
                "sn": sn,
                "status": status,
                "model": "",
                "android_version": "",
                "battery": 0,
            })
    return devices


def get_battery_color(level):
    """获取电池颜色"""
    if level > 60:
        return COLORS["success"]
    elif level > 20:
        return COLORS["warning"]
    return COLORS["danger"]


# ================== 主应用类 ==================

class AgentGUI(ctk.CTk):
    """智能Agent控制台主窗口 - 支持响应式布局"""

    # 响应式断点配置
    BREAKPOINTS = {
        "mobile": 768,      # 手机/小平板
        "tablet": 1024,     # 平板
        "desktop": 1200,    # 桌面
        "large": 1440,      # 大屏幕
    }

    def __init__(self):
        super().__init__()

        # 窗口配置
        self.title("智能Agent控制台")
        self.geometry("1200x800")
        self.minsize(800, 500)

        # 设置主题
        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")

        # 状态变量
        self.agent = None
        self.messages = []
        self.device_list = []
        self.selected_device_sn = ""
        self.is_loading = False
        self.chat_history = {}
        self.current_chat = str(uuid.uuid4())

        # 屏幕镜像工具
        self.screen_mirror_tool = ScreenMirrorTool()
        self.screen_mirror_window = None

        # 响应式状态
        self.current_breakpoint = "desktop"
        self.sidebar_visible = True
        self.sidebar_width = ui_config.size.SIDEBAR_WIDTH

        # 初始化 Agent
        self._init_agent()

        # 构建界面
        self._setup_ui()

        # 绑定窗口大小变化事件
        self.bind("<Configure>", self._on_window_resize)

        # 加载设备
        self.after(500, self.refresh_devices)

    def _init_agent(self):
        """初始化 Agent"""
        try:
            from core.agent import BaseAgent
            self.agent = BaseAgent(name="猪包助手")
        except Exception as e:
            print(f"Agent 初始化失败: {e}")
            self.agent = None

    def _setup_ui(self):
        """构建界面"""
        # 允许调整大小
        self.resizable(True, True)

        # 配置网格 - 顶部Header固定，中间内容区自适应
        self.grid_rowconfigure(0, weight=0)  # Header
        self.grid_rowconfigure(1, weight=1)  # 内容区（侧边栏+聊天）
        self.grid_columnconfigure(0, weight=0)  # 侧边栏
        self.grid_columnconfigure(1, weight=1)  # 聊天区

        # 创建各区域
        self._create_header()
        self._create_sidebar()
        self._create_chat_area()

        # 初始欢迎消息
        self._add_welcome_message()

    def _on_window_resize(self, event=None):
        """窗口大小变化时响应"""
        # 获取当前窗口尺寸
        width = self.winfo_width()
        height = self.winfo_height()

        # 确定当前断点
        new_breakpoint = self._get_breakpoint(width)

        # 断点变化时调整布局
        if new_breakpoint != self.current_breakpoint:
            self.current_breakpoint = new_breakpoint
            self._apply_responsive_layout()

        # 动态调整消息气泡宽度
        self._adjust_message_width(width)

    def _get_breakpoint(self, width):
        """根据宽度获取当前断点"""
        if width < self.BREAKPOINTS["mobile"]:
            return "mobile"
        elif width < self.BREAKPOINTS["tablet"]:
            return "tablet"
        elif width < self.BREAKPOINTS["desktop"]:
            return "desktop"
        else:
            return "large"

    def _apply_responsive_layout(self):
        """应用响应式布局调整"""
        bp = self.current_breakpoint

        if bp == "mobile":
            # 手机模式：显示侧边栏切换按钮
            self.sidebar_toggle_btn.pack(side="right", padx=(0, 8), pady=12)
            # 隐藏侧边栏
            self.sidebar_width = 0
            self.sidebar.grid_remove()
            self.sidebar_visible = False
            # 调整聊天区域占满
            self.chat_frame.grid(column=0, columnspan=2)

        elif bp == "tablet":
            # 平板模式：隐藏切换按钮
            self.sidebar_toggle_btn.pack_forget()
            # 缩小侧边栏
            self.sidebar_width = ui_config.size.SIDEBAR_WIDTH_TABLET
            if not self.sidebar_visible:
                self.sidebar.grid()
                self.sidebar_visible = True
            self.sidebar.configure(width=self.sidebar_width)
            self.chat_frame.grid(column=1)

        else:
            # 桌面/大屏：标准布局
            self.sidebar_toggle_btn.pack_forget()
            self.sidebar_width = ui_config.size.SIDEBAR_WIDTH
            if not self.sidebar_visible:
                self.sidebar.grid()
                self.sidebar_visible = True
            self.sidebar.configure(width=self.sidebar_width)
            self.chat_frame.grid(column=1)

        # 刷新布局
        self.update_idletasks()

    def _toggle_sidebar(self):
        """切换侧边栏显示（移动端用）"""
        if self.sidebar_visible:
            self.sidebar.grid_remove()
            self.sidebar_visible = False
        else:
            # 侧边栏作为浮动层显示
            self.sidebar.grid(row=0, rowspan=3, column=0, sticky="nsew")
            self.sidebar.lift()
            self.sidebar_visible = True
            # 点击聊天区域时关闭侧边栏
            self.chat_frame.bind("<Button-1>", lambda e: self._close_sidebar_if_mobile())

    def _close_sidebar_if_mobile(self):
        """移动端点击聊天区域关闭侧边栏"""
        if self.current_breakpoint == "mobile" and self.sidebar_visible:
            self.sidebar.grid_remove()
            self.sidebar_visible = False
            self.chat_frame.unbind("<Button-1>")

    def _show_settings_dialog(self):
        """显示 API 设置对话框 - Trae 风格"""
        dialog = ctk.CTkToplevel(self)
        dialog.title("")
        dialog.geometry("320x570")
        dialog.resizable(False, False)
        dialog.transient(self)
        dialog.grab_set()
        
        # 设置对话框背景色
        dialog.configure(fg_color=COLORS["bg_white"])
        
        # 主容器
        dialog_frame = ctk.CTkFrame(dialog, fg_color=COLORS["bg_white"])
        dialog_frame.pack(fill="both", expand=True, padx=20, pady=20)
        
        # 标题区域
        title_frame = ctk.CTkFrame(dialog_frame, fg_color="transparent")
        title_frame.pack(fill="x", pady=(0, 12))
        
        title_label = ctk.CTkLabel(title_frame, text="API 配置",
                                    font=(ui_config.font.FAMILY, 16, "bold"),
                                    text_color=COLORS["text_primary"])
        title_label.pack(anchor="w")
        
        # 分隔线
        separator = ctk.CTkFrame(dialog_frame, height=1, fg_color=COLORS["border"])
        separator.pack(fill="x", pady=(0, 16))
        
        # 平台选择区域
        platform_var = ctk.StringVar(value="deepseek")
        
        platform_label = ctk.CTkLabel(dialog_frame, text="平台",
                                       font=(ui_config.font.FAMILY, 13),
                                       text_color=COLORS["text_secondary"])
        platform_label.pack(anchor="w", pady=(0, 8))
        
        platform_radio_frame = ctk.CTkFrame(dialog_frame, fg_color="transparent")
        platform_radio_frame.pack(fill="x", pady=(0, 16))
        
        DEFAULT_URLS = {
            "deepseek": "https://api.deepseek.com/anthropic",
            "doubao": "https://ark.cn-beijing.volces.com/api/compatible"
        }
        
        def _on_platform_change():
            platform = platform_var.get()
            base_url_entry.delete(0, ctk.END)
            base_url_entry.insert(0, DEFAULT_URLS.get(platform, ""))
        
        deepseek_radio = ctk.CTkRadioButton(platform_radio_frame, text="DeepSeek",
                                              variable=platform_var, value="deepseek",
                                              font=(ui_config.font.FAMILY, 13),
                                              text_color=COLORS["text_primary"],
                                              fg_color=COLORS["primary"],
                                              hover_color=COLORS["primary_dark"],
                                              border_color=COLORS["border"],
                                              command=_on_platform_change)
        deepseek_radio.pack(side="left", padx=(0, 24))
        
        doubao_radio = ctk.CTkRadioButton(platform_radio_frame, text="豆包",
                                            variable=platform_var, value="doubao",
                                            font=(ui_config.font.FAMILY, 13),
                                            text_color=COLORS["text_primary"],
                                            fg_color=COLORS["primary"],
                                            hover_color=COLORS["primary_dark"],
                                            border_color=COLORS["border"],
                                            command=_on_platform_change)
        doubao_radio.pack(side="left")
        
        # API Key 输入框
        api_key_label = ctk.CTkLabel(dialog_frame, text="API Key",
                                      font=(ui_config.font.FAMILY, 13),
                                      text_color=COLORS["text_secondary"])
        api_key_label.pack(anchor="w", pady=(0, 6))
        
        api_key_entry = ctk.CTkEntry(dialog_frame, 
                                       font=(ui_config.font.FAMILY, 13),
                                       placeholder_text="请输入 API Key",
                                       height=36,
                                       border_width=1,
                                       border_color=COLORS["border"],
                                       fg_color=COLORS["bg_white"],
                                       text_color=COLORS["text_primary"],
                                       placeholder_text_color=COLORS["text_muted"])
        api_key_entry.pack(fill="x", pady=(0, 16))
        
        # Base URL 输入框
        base_url_label = ctk.CTkLabel(dialog_frame, text="Base URL",
                                       font=(ui_config.font.FAMILY, 13),
                                       text_color=COLORS["text_secondary"])
        base_url_label.pack(anchor="w", pady=(0, 6))
        
        base_url_entry = ctk.CTkEntry(dialog_frame,
                                        font=(ui_config.font.FAMILY, 13),
                                        placeholder_text="API 基础地址",
                                        height=36,
                                        border_width=1,
                                        border_color=COLORS["border"],
                                        fg_color=COLORS["bg_white"],
                                        text_color=COLORS["text_primary"],
                                        placeholder_text_color=COLORS["text_muted"])
        base_url_entry.pack(fill="x", pady=(0, 16))
        
        # 模型名称输入框
        model_label = ctk.CTkLabel(dialog_frame, text="模型名称",
                                     font=(ui_config.font.FAMILY, 13),
                                     text_color=COLORS["text_secondary"])
        model_label.pack(anchor="w", pady=(0, 6))
        
        model_entry = ctk.CTkEntry(dialog_frame,
                                     font=(ui_config.font.FAMILY, 13),
                                     placeholder_text="模型名称（可选）",
                                     height=36,
                                     border_width=1,
                                     border_color=COLORS["border"],
                                     fg_color=COLORS["bg_white"],
                                     text_color=COLORS["text_primary"],
                                     placeholder_text_color=COLORS["text_muted"])
        model_entry.pack(fill="x", pady=(0, 16))
        
        # 加载已有配置
        env_path = os.path.join(BASE_DIR, ".env")
        has_base_url = False
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("DEEPSEEK_API_KEY="):
                        platform_var.set("deepseek")
                        api_key_entry.insert(0, line.split("=", 1)[1].strip('"').strip("'"))
                    elif line.startswith("DOUBAO_API_KEY="):
                        platform_var.set("doubao")
                        api_key_entry.insert(0, line.split("=", 1)[1].strip('"').strip("'"))
                    elif line.startswith("DEEPSEEK_BASE_URL="):
                        base_url_entry.insert(0, line.split("=", 1)[1].strip('"').strip("'"))
                        has_base_url = True
                    elif line.startswith("DOUBAO_BASE_URL="):
                        base_url_entry.insert(0, line.split("=", 1)[1].strip('"').strip("'"))
                        has_base_url = True
                    elif line.startswith("DEEPSEEK_MODEL="):
                        model_entry.insert(0, line.split("=", 1)[1].strip('"').strip("'"))
                    elif line.startswith("DOUBAO_MODEL="):
                        model_entry.insert(0, line.split("=", 1)[1].strip('"').strip("'"))
        
        if not has_base_url:
            _on_platform_change()
        
        # 状态提示
        status_label = ctk.CTkLabel(dialog_frame, text="",
                                     font=(ui_config.font.FAMILY, 12),
                                     text_color=COLORS["success"])
        status_label.pack(pady=(0, 12))
        
        def _save_settings():
            platform = platform_var.get()
            api_key = api_key_entry.get().strip()
            base_url = base_url_entry.get().strip()
            model = model_entry.get().strip()
            
            if not api_key:
                status_label.configure(text="API Key 不能为空", text_color=COLORS["danger"])
                return
            
            config_lines = []
            if platform == "deepseek":
                if api_key:
                    config_lines.append(f"DEEPSEEK_API_KEY={api_key}")
                if base_url:
                    config_lines.append(f"DEEPSEEK_BASE_URL={base_url}")
                if model:
                    config_lines.append(f"DEEPSEEK_MODEL={model}")
            else:
                if api_key:
                    config_lines.append(f"DOUBAO_API_KEY={api_key}")
                if base_url:
                    config_lines.append(f"DOUBAO_BASE_URL={base_url}")
                if model:
                    config_lines.append(f"DOUBAO_MODEL={model}")
            
            existing_lines = []
            if os.path.exists(env_path):
                with open(env_path, "r", encoding="utf-8") as f:
                    existing_lines = f.readlines()
            
            new_lines = []
            skip_keys = ["DEEPSEEK_API_KEY", "DEEPSEEK_BASE_URL", "DEEPSEEK_MODEL",
                         "DOUBAO_API_KEY", "DOUBAO_BASE_URL", "DOUBAO_MODEL"]
            for line in existing_lines:
                keep = True
                for key in skip_keys:
                    if line.strip().startswith(key + "="):
                        keep = False
                        break
                if keep:
                    new_lines.append(line)
            
            new_lines.append("\n")
            new_lines.extend(line + "\n" for line in config_lines)
            
            with open(env_path, "w", encoding="utf-8") as f:
                f.writelines(new_lines)
            
            if self.agent:
                try:
                    self.agent.reload()
                    status_label.configure(text="配置已保存并生效", text_color=COLORS["success"])
                except Exception as e:
                    status_label.configure(text=f"保存成功，重载失败", text_color=COLORS["warning"])
            else:
                status_label.configure(text="配置已保存", text_color=COLORS["success"])
        
        # 按钮区域
        button_frame = ctk.CTkFrame(dialog_frame, fg_color="transparent")
        button_frame.pack(fill="x", pady=(8, 0))
        
        cancel_btn = ctk.CTkButton(button_frame, text="取消", width=80, height=36,
                                    fg_color=COLORS["bg_gray"],
                                    hover_color=COLORS["border"],
                                    text_color=COLORS["text_secondary"],
                                    font=(ui_config.font.FAMILY, 13),
                                    corner_radius=8,
                                    border_width=0,
                                    command=dialog.destroy)
        cancel_btn.pack(side="right", padx=(8, 0))
        
        save_btn = ctk.CTkButton(button_frame, text="保存", width=80, height=36,
                                  fg_color=COLORS["primary"],
                                  hover_color=COLORS["primary_dark"],
                                  text_color="white",
                                  font=(ui_config.font.FAMILY, 13),
                                  corner_radius=8,
                                  command=_save_settings)
        save_btn.pack(side="right")

    def _adjust_message_width(self, window_width):
        """调整消息气泡宽度 - 已改为自适应，此方法保留但不再强制调整"""
        # 气泡宽度现在自适应文字内容，无需根据窗口宽度强制调整
        pass

    def _create_header(self):
        """创建顶部 Header - 优化版渐变 + 阴影"""
        header = ctk.CTkFrame(self, height=60, fg_color=COLORS["primary"], corner_radius=0)
        header.grid(row=0, column=0, columnspan=2, sticky="ew")
        header.grid_propagate(False)

        # Logo 区域 - 带毛玻璃图标容器
        logo_frame = ctk.CTkFrame(header, fg_color="transparent")
        logo_frame.pack(side="left", padx=24, fill="y")

        # 图标容器 (模拟毛玻璃效果)
        icon_wrap = ctk.CTkFrame(logo_frame, width=38, height=38, corner_radius=10,
                                  fg_color="#2a6fff")  # 半透明蓝
        icon_wrap.pack(side="left", pady=11)
        icon_wrap.pack_propagate(False)
        logo_label = ctk.CTkLabel(icon_wrap, text="📱", font=("Segoe UI Emoji", 20))
        logo_label.place(relx=0.5, rely=0.5, anchor="center")

        title_label = ctk.CTkLabel(logo_frame, text="智能Agent控制台",
                                   font=(ui_config.font.FAMILY, 18, "bold"),
                                   text_color="white")
        title_label.pack(side="left", padx=12, pady=16)

        # 版本标签
        ver_label = ctk.CTkLabel(logo_frame, text="v1.0",
                                  font=ui_config.font.TIMESTAMP,
                                  text_color="#b8d4ff",
                                  fg_color="#2a6fff",
                                  corner_radius=10,
                                  padx=8, pady=2)
        ver_label.pack(side="left", pady=16)

        # 设置按钮
        self.settings_btn = ctk.CTkButton(logo_frame, text="⚙️ 设置", width=70, height=30,
                                          fg_color="#2a6fff",
                                          hover_color="#1a5fff",
                                          text_color="white",
                                          font=ui_config.font.TIMESTAMP,
                                          corner_radius=8,
                                          command=self._show_settings_dialog)
        self.settings_btn.pack(side="left", padx=(12, 0), pady=16)

        # 侧边栏切换按钮（移动端显示）
        self.sidebar_toggle_btn = ctk.CTkButton(header, text="☰", width=38, height=38,
                                                 fg_color="transparent",
                                                 text_color="white",
                                                 hover_color="#2a6fff",
                                                 font=ui_config.font.AVATAR,
                                                 corner_radius=10,
                                                 command=self._toggle_sidebar)
        self.sidebar_toggle_btn.pack(side="right", padx=(0, 8), pady=11)
        self.sidebar_toggle_btn.pack_forget()  # 默认隐藏

        # 设备徽章 - 更精致
        self.header_badge = ctk.CTkLabel(header, text="未连接设备",
                                         font=ui_config.font.STATUS,
                                         text_color=COLORS["text_disabled"],
                                         fg_color=COLORS["bg_info"],
                                         corner_radius=20,
                                         padx=14, pady=6)
        self.header_badge.pack(side="right", padx=16, pady=14)

    def _create_sidebar(self):
        """创建左侧边栏 - Claude/ChatGPT 风格"""
        self.sidebar_width = 260
        self.sidebar = ctk.CTkFrame(self, width=self.sidebar_width, fg_color=COLORS["bg_gray"],
                                    corner_radius=0)
        self.sidebar.grid(row=1, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        # 内部框架
        sidebar_content = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        sidebar_content.pack(fill="both", expand=True, padx=16, pady=20)

        # 设备连接标题 - 带图标背景
        self._create_section_title_v2(sidebar_content, "📶", "设备连接", "wifi")

        # 设备选择区域
        device_frame = ctk.CTkFrame(sidebar_content, fg_color="transparent")
        device_frame.pack(fill="x", pady=(0, 16))

        self.device_var = ctk.StringVar(value="选择设备")
        # 设备菜单宽度：侧边栏280px - 左右padding(32px) - 刷新按钮(36px) - 按钮间距(8px) = 204px
        self.device_menu = ctk.CTkOptionMenu(device_frame, variable=self.device_var,
                                             values=["未检测到设备"],
                                             width=200,
                                             fg_color=COLORS["bg_white"],
                                             button_color=COLORS["bg_gray"],
                                             button_hover_color=COLORS["border"],
                                             text_color=COLORS["text_primary"],
                                             dropdown_fg_color=COLORS["bg_white"],
                                             dropdown_text_color=COLORS["text_primary"],
                                             dropdown_hover_color=COLORS["bg_info"],
                                             corner_radius=10,
                                             font=ui_config.font.MESSAGE,
                                             command=self._on_device_select)
        self.device_menu.pack(side="left", fill="x", expand=True, ipady=6)

        # 刷新按钮 - 使用双箭头循环图标
        icon_size = 24
        refresh_icon_img = Image.new("RGBA", (icon_size, icon_size), (255, 255, 255, 0))
        refresh_draw = ImageDraw.Draw(refresh_icon_img)
        
        cx, cy = icon_size // 2, icon_size // 2
        r = 7
        
        # 上箭头（顺时针弧形 + 箭头）
        refresh_draw.arc([cx-r-1, cy-r-3, cx+r+1, cy+r-1], start=210, end=330, fill="#333333", width=2)
        refresh_draw.line([cx-1, cy-r-2, cx+3, cy-r-6], fill="#333333", width=2)
        refresh_draw.line([cx+3, cy-r-6, cx-1, cy-r-4], fill="#333333", width=2)
        
        # 下箭头（顺时针弧形 + 箭头）
        refresh_draw.arc([cx-r-1, cy-r+1, cx+r+1, cy+r+3], start=30, end=150, fill="#333333", width=2)
        refresh_draw.line([cx+1, cy+r+2, cx-3, cy+r+6], fill="#333333", width=2)
        refresh_draw.line([cx-3, cy+r+6, cx+1, cy+r+4], fill="#333333", width=2)
        
        self.refresh_icon = ctk.CTkImage(light_image=refresh_icon_img, dark_image=refresh_icon_img,
                                         size=(icon_size, icon_size))
        
        refresh_btn = ctk.CTkButton(device_frame, text="刷新", width=50, height=36,
                                     fg_color=COLORS["bg_white"],
                                     hover_color=COLORS["bg_info"],
                                     border_width=1,
                                     border_color=COLORS["border"],
                                     corner_radius=10,
                                     font=ui_config.font.SIDEBAR_ITEM,
                                     command=self.refresh_devices)
        refresh_btn.pack(side="left", padx=(8, 0))

        # 设备信息卡片（初始隐藏）
        self.device_info_frame = ctk.CTkFrame(sidebar_content, fg_color=COLORS["bg_gray"],
                                               corner_radius=10,
                                               border_width=1,
                                               border_color=COLORS["border"])
        # 不在初始化时 pack，由 _update_device_info_visibility 控制

        self.device_info_labels = {}
        info_items = [
            ("型号", ""),
            ("SN", ""),
            ("Android", ""),
            ("电池", ""),
        ]
        for i, (label, value) in enumerate(info_items):
            row = ctk.CTkFrame(self.device_info_frame, fg_color="transparent")
            row.pack(fill="x", padx=12, pady=4)
            lbl = ctk.CTkLabel(row, text=label, text_color=COLORS["text_muted"],
                                font=ui_config.font.STATUS, anchor="w")
            lbl.pack(side="left")
            val = ctk.CTkLabel(row, text=value, text_color=COLORS["text_primary"],
                                font=ui_config.font.SIDEBAR_ITEM, anchor="e")
            val.pack(side="right")
            self.device_info_labels[label] = val

        # 显示设备屏幕按钮
        self.screen_mirror_btn = ctk.CTkButton(self.device_info_frame, text="显示设备屏幕",
                                                 fg_color=COLORS["primary"],
                                                 text_color="white",
                                                 hover_color=COLORS["primary_light"],
                                                 height=36,
                                                 font=ui_config.font.SIDEBAR_ITEM,
                                                 corner_radius=8,
                                                 command=self._show_device_screen)
        self.screen_mirror_btn.pack(fill="x", padx=12, pady=(8, 4))

        # 分隔线
        self.device_separator = ctk.CTkFrame(sidebar_content, height=1, fg_color=COLORS["border_light"])
        self.device_separator.pack(fill="x", pady=12)

        self._update_device_info_visibility()

        # 快捷操作区域 - 白色背景
        quick_action_frame = ctk.CTkFrame(sidebar_content, fg_color=COLORS["bg_white"], corner_radius=12)
        quick_action_frame.pack(fill="x", pady=(0, 0), expand=True)
        quick_action_frame.pack_propagate(False)

        quick_action_inner = ctk.CTkFrame(quick_action_frame, fg_color="transparent")
        quick_action_inner.pack(fill="both", expand=True, padx=16, pady=16)

        # 快捷操作标题
        self._create_section_title_v2(quick_action_inner, "⚡", "快捷操作", "apps")

        btn_style = {
            "fg_color": COLORS["bg_gray"],
            "text_color": COLORS["text_primary"],
            "hover_color": COLORS["border"],
            "border_width": 1,
            "border_color": COLORS["border"],
            "height": 36,
            "font": ui_config.font.SIDEBAR_ITEM,
            "anchor": "w",
            "corner_radius": 8,
        }

        # 新建对话
        ctk.CTkButton(quick_action_inner, text="➕ 新建对话", **btn_style,
                      command=self._new_chat).pack(fill="x", pady=3)

    def _create_section_title_v2(self, parent, icon, text, style="wifi"):
        """创建分区标题 - 优化版带图标背景"""
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="x", pady=(0, 16))

        # 图标背景
        icon_colors = {
            "wifi": ("#e8f3ff", COLORS["primary"]),
            "apps": ("#e8ffea", COLORS["success"]),
        }
        icon_bg, icon_fg = icon_colors.get(style, ("#e8f3ff", COLORS["primary"]))

        icon_wrap = ctk.CTkFrame(frame, width=32, height=32, corner_radius=6,
                                  fg_color=icon_bg)
        icon_wrap.pack(side="left")
        icon_wrap.pack_propagate(False)
        icon_label = ctk.CTkLabel(icon_wrap, text=icon, font=("Segoe UI Emoji", 16),
                                    text_color=icon_fg)
        icon_label.place(relx=0.5, rely=0.5, anchor="center")

        text_label = ctk.CTkLabel(frame, text=text, text_color=COLORS["text_primary"],
                                   font=(ui_config.font.FAMILY, 15, "bold"))
        text_label.pack(side="left", padx=10)

    def _create_chat_area(self):
        """创建聊天区域 - 包含输入框"""
        self.chat_frame = ctk.CTkFrame(self, fg_color=COLORS["bg_main"], corner_radius=0)
        self.chat_frame.grid(row=1, column=1, sticky="nsew")
        self.chat_frame.grid_rowconfigure(0, weight=1)
        self.chat_frame.grid_rowconfigure(1, weight=0)
        self.chat_frame.grid_columnconfigure(0, weight=1)

        # 消息容器
        self.messages_scroll = ctk.CTkScrollableFrame(
            self.chat_frame,
            fg_color="transparent",
            corner_radius=0,
            scrollbar_button_color=COLORS["text_disabled"],
            scrollbar_button_hover_color=COLORS["text_muted"]
        )
        self.messages_scroll.grid(row=0, column=0, sticky="nsew", padx=28, pady=24)

        # 获取内部容器用于放置消息
        self.messages_container = self.messages_scroll

        # 绑定鼠标滚轮事件
        self._bind_mouse_wheel()

        # 空状态
        self.empty_label = ctk.CTkLabel(self.messages_scroll, text="暂无消息，输入指令开始对话",
                                        text_color=COLORS["text_muted"],
                                        font=ui_config.font.MESSAGE)
        self.empty_label.place(relx=0.5, rely=0.5, anchor="center")

        # 创建输入区域（原来的footer）
        self._create_footer()

    def _create_footer(self):
        """创建输入区域 - 在聊天区域内部"""
        footer = ctk.CTkFrame(self.chat_frame, fg_color="transparent")
        footer.grid(row=1, column=0, sticky="ew", padx=28, pady=(0, 24))

        # 输入容器（圆角背景）
        input_container = ctk.CTkFrame(footer, fg_color="#F7F8FA", corner_radius=12,
                                        border_width=1, border_color=COLORS["border"])
        input_container.pack(fill="x")

        # 文本输入框
        self.input_text = ctk.CTkTextbox(input_container, fg_color="transparent",
                                           border_width=0, text_color=COLORS["text_primary"],
                                           font=ui_config.font.INPUT, wrap="word",
                                           height=22)
        self.input_text.pack(side="left", fill="both", expand=True, padx=12, pady=6)
        self.input_text.insert("0.0", "")
        self.input_text.bind("<Return>", self._on_input_return)
        self.input_text.bind("<Shift-Return>", self._on_shift_return)
        self.input_text.bind("<Control-Return>", self._on_input_return)

        # 工具按钮
        btn_frame = ctk.CTkFrame(input_container, fg_color="transparent")
        btn_frame.pack(side="right", padx=6, pady=2)

        # 发送按钮 - 圆形蓝色
        self.send_btn = ctk.CTkButton(btn_frame, text="↑", width=32, height=32,
                                       fg_color=COLORS["primary"], text_color="white",
                                       hover_color=COLORS["primary_light"], corner_radius=16,
                                       font=("Segoe UI Symbol", 18, "bold"), command=self._send_message)
        self.send_btn.pack(side="left", padx=4)

        # 上传按钮 - 灰色圆形
        upload_btn = ctk.CTkButton(btn_frame, text="+", width=32, height=32,
                                    fg_color=COLORS["bg_white"], text_color=COLORS["text_muted"],
                                    hover_color=COLORS["border"], corner_radius=16,
                                    border_width=1, border_color=COLORS["border"],
                                    font=("Segoe UI Symbol", 18, "bold"),
                                    command=self._upload_file)
        upload_btn.pack(side="left", padx=2)

        # 底部提示
        hint_frame = ctk.CTkFrame(footer, fg_color="transparent")
        hint_frame.pack(fill="x", padx=28, pady=(0, 6))

        self.hint_label = ctk.CTkLabel(hint_frame, text="Enter 发送 · Shift+Enter 换行",
                                        text_color=COLORS["text_disabled"],
                                        font=ui_config.font.STATUS)
        self.hint_label.pack(side="left")

        self.device_hint_label = ctk.CTkLabel(hint_frame, text="未连接设备",
                                               text_color=COLORS["text_disabled"],
                                               font=ui_config.font.STATUS)
        self.device_hint_label.pack(side="right")

    def _bind_mouse_wheel(self):
        """绑定鼠标滚轮事件到聊天区域"""
        def _on_mouse_wheel(event):
            """处理鼠标滚轮事件"""
            # 获取滚动方向
            if event.delta > 0:
                # 向上滚动
                self.messages_scroll._parent_canvas.yview_scroll(-3, "units")
            else:
                # 向下滚动
                self.messages_scroll._parent_canvas.yview_scroll(3, "units")
            return "break"

        def _on_mouse_wheel_linux(event):
            """处理 Linux 鼠标滚轮"""
            if event.num == 4:
                self.messages_scroll._parent_canvas.yview_scroll(-3, "units")
            elif event.num == 5:
                self.messages_scroll._parent_canvas.yview_scroll(3, "units")
            return "break"

        # Windows/macOS
        self.messages_scroll.bind("<MouseWheel>", _on_mouse_wheel)
        self.messages_scroll._parent_canvas.bind("<MouseWheel>", _on_mouse_wheel)

        # Linux
        self.messages_scroll.bind("<Button-4>", _on_mouse_wheel_linux)
        self.messages_scroll.bind("<Button-5>", _on_mouse_wheel_linux)
        self.messages_scroll._parent_canvas.bind("<Button-4>", _on_mouse_wheel_linux)
        self.messages_scroll._parent_canvas.bind("<Button-5>", _on_mouse_wheel_linux)

    def _scroll_to_bottom(self):
        """滚动到底部"""
        self.messages_scroll.update_idletasks()
        self.messages_scroll._parent_canvas.yview_moveto(1.0)

    def _add_welcome_message(self):
        """添加欢迎消息"""
        self._add_message("assistant", "你好！我是智能Agent助手，可以帮助你控制手机、执行自动化任务。\n\n正在检测已连接的设备...")

    def _get_bubble_wraplength(self):
        """根据当前窗口宽度计算气泡文字换行宽度"""
        return ui_config.get_bubble_wraplength(self.winfo_width())

    def _add_message(self, role, content):
        """添加消息 - 使用pack布局"""
        self.empty_label.pack_forget()

        container = self.messages_scroll

        msg_row = ctk.CTkFrame(container, fg_color="transparent")
        msg_row.pack(fill="x", pady=12, padx=8)

        is_user = role == "user"

        if is_user:
            # 用户消息 - 右对齐
            # 先pack头像，再pack气泡
            avatar = ctk.CTkFrame(msg_row, width=32, height=32, corner_radius=16,
                                   fg_color=COLORS["success"])
            avatar.pack(side="right", padx=(8, 0))
            avatar.pack_propagate(False)
            ctk.CTkLabel(avatar, text="👤", font=("Segoe UI Emoji", 16), text_color="white").place(relx=0.5, rely=0.5, anchor="center")
            
            bubble = ctk.CTkFrame(msg_row, fg_color=COLORS["chat_user"], corner_radius=12)
            bubble.pack(side="right", fill="x")
            
            text_label = ctk.CTkLabel(bubble, text=content, font=ui_config.font.MESSAGE,
                                      text_color=COLORS["text_primary"], justify="left",
                                      wraplength=500, padx=15, pady=10)
            text_label.pack(fill="x")
            
            time_label = ctk.CTkLabel(msg_row, text=datetime.now().strftime("%H:%M"), text_color=COLORS["text_muted"],
                                      font=ui_config.font.TIMESTAMP)
            time_label.pack(side="right", padx=(0, 8), pady=(4, 0))
        else:
            # AI消息 - 左对齐
            avatar = ctk.CTkFrame(msg_row, width=32, height=32, corner_radius=16,
                                   fg_color=COLORS["primary"])
            avatar.pack(side="left", padx=(0, 8))
            avatar.pack_propagate(False)
            ctk.CTkLabel(avatar, text="🤖", font=("Segoe UI Emoji", 16), text_color="white").place(relx=0.5, rely=0.5, anchor="center")
            
            bubble = ctk.CTkFrame(msg_row, fg_color=COLORS["bg_gray"], corner_radius=12,
                                   border_width=1, border_color=COLORS["border"])
            bubble.pack(side="left", fill="x")
            
            text_label = ctk.CTkLabel(bubble, text=content, font=ui_config.font.MESSAGE,
                                      text_color=COLORS["text_primary"], justify="left",
                                      wraplength=500, padx=15, pady=10)
            text_label.pack(fill="x")
            
            time_label = ctk.CTkLabel(msg_row, text=datetime.now().strftime("%H:%M"), text_color=COLORS["text_muted"],
                                      font=ui_config.font.TIMESTAMP)
            time_label.pack(side="left", padx=(8, 0), pady=(4, 0))

        self.messages.append({"role": role, "content": content})
        self._scroll_to_bottom()

    def _clear_messages(self):
        """清除所有消息"""
        container = self.messages_scroll._scrollable_frame if hasattr(self.messages_scroll, '_scrollable_frame') else self.messages_scroll
        for widget in container.winfo_children():
            widget.destroy()
        self.messages = []
        self.empty_label.pack(relx=0.5, rely=0.5, anchor="center")

    def _on_input_return(self, event):
        """回车发送"""
        self._send_message()
        return "break"

    def _on_shift_return(self, event):
        """Shift+Enter 换行"""
        self.input_text.insert("insert", "\n")
        return "break"

    def _send_message(self):
        """发送消息"""
        content = self.input_text.get("0.0", "end").strip()
        if not content:
            return

        if self.is_loading:
            return

        self._add_message("user", content)
        self.input_text.delete("0.0", "end")

        self.is_loading = True
        self._show_loading()

        threading.Thread(target=self._process_message, args=(content, self.selected_device_sn), daemon=True).start()

    def _show_loading(self):
        """显示加载状态"""
        container = self.messages_scroll
        
        self.loading_frame = ctk.CTkFrame(container, fg_color="transparent")
        self.loading_frame.pack(fill="x", pady=14, padx=8)
        
        avatar = ctk.CTkFrame(self.loading_frame, width=32, height=32, corner_radius=16,
                               fg_color=COLORS["primary"])
        avatar.pack(side="left", padx=(0, 8))
        avatar.pack_propagate(False)
        ctk.CTkLabel(avatar, text="🤖", font=("Segoe UI Emoji", 16), text_color="white").place(relx=0.5, rely=0.5, anchor="center")
        
        bubble = ctk.CTkFrame(self.loading_frame, fg_color=COLORS["bg_gray"], corner_radius=12,
                               border_width=1, border_color=COLORS["border"])
        bubble.pack(side="left")
        
        ctk.CTkLabel(bubble, text="思考中...", text_color=COLORS["text_muted"],
                     font=ui_config.font.MESSAGE, padx=15, pady=10).pack()

        self._scroll_to_bottom()

    def _hide_loading(self):
        """隐藏加载状态"""
        if hasattr(self, 'loading_frame'):
            self.loading_frame.destroy()

    def _process_message(self, content, device_sn=""):
        """处理消息（后台线程）"""
        try:
            if self.agent is None:
                response = "❌ Agent 初始化失败，请检查 API Key 是否已配置（环境变量 DOUBAO_API_KEY）"
            else:
                # 在消息中附加设备信息
                full_input = content
                if device_sn:
                    full_input = f"【当前设备SN: {device_sn}】\n{content}"
                response = self.agent.run(full_input)
        except Exception as e:
            response = f"❌ 处理失败：{str(e)}"

        # 回到主线程更新 UI
        self.after(0, self._on_response_ready, response)

    def _on_response_ready(self, response):
        """响应就绪"""
        self._hide_loading()
        self.is_loading = False
        self._add_message("assistant", response)
        self.chat_history[self.current_chat] = self.messages.copy()

    def _upload_file(self):
        """上传文件"""
        from tkinter import filedialog
        file_path = filedialog.askopenfilename(
            title="选择文件",
            filetypes=[
                ("图片文件", "*.png *.jpg *.jpeg"),
                ("文本文件", "*.txt *.md"),
                ("PDF文件", "*.pdf"),
                ("Word文档", "*.docx"),
                ("所有文件", "*.*")
            ]
        )
        if file_path:
            self._add_message("assistant", f"📎 已选择文件: {os.path.basename(file_path)}")

    def _on_device_select(self, choice):
        """设备选择变更"""
        for d in self.device_list:
            if d['sn'] == choice:
                self.selected_device_sn = d["sn"]
                self._update_device_info(d)
                self._add_message("assistant",
                    f"✅ 已选择设备\n"
                    f"- 型号：{d['model']}\n"
                    f"- SN：{d['sn']}\n"
                    f"- Android：{d['android_version']}\n"
                    f"- 状态：已连接\n\n"
                    f"现在你可以输入指令来控制这部手机了！")
                break

    def refresh_devices(self):
        """刷新设备列表"""
        devices = get_adb_devices()
        self.device_list = devices

        if not devices:
            self.device_menu.configure(values=["未检测到设备"])
            self.device_var.set("未检测到设备")
            self._update_device_info_visibility()
            self._add_message("assistant",
                "⚠️ 未检测到已连接的设备。\n\n请确认：\n"
                "1. 手机已通过 USB 连接电脑\n"
                "2. 手机已开启「开发者选项」→「USB 调试」\n"
                "3. 已授权电脑的 USB 调试权限\n"
                "4. 已安装 ADB 并配置环境变量")
        else:
            connected = [d for d in devices if d["status"] == "connected"]
            names = ", ".join([d["model"] for d in connected])
            self.device_menu.configure(values=[d['sn'] for d in devices])
            self._add_message("assistant",
                f"📡 检测到 {len(connected)} 台设备：{names}\n\n"
                f"请在左侧下拉框中选择要控制的设备。")

    def _update_device_info(self, device):
        """更新设备信息"""
        self._update_device_info_visibility()
        self.device_info_labels["型号"].configure(text=device["model"])
        self.device_info_labels["SN"].configure(text=device["sn"])
        self.device_info_labels["Android"].configure(text=device["android_version"])
        battery_icon = "🟢" if device["battery"] > 60 else "🟡" if device["battery"] > 20 else "🔴"
        self.device_info_labels["电池"].configure(text=f"{battery_icon} {device['battery']}%")

        # 更新 header 徽章
        self.header_badge.configure(text=f"📱 {device['model']} ({device['sn']})",
                                     fg_color=COLORS["primary"])

        # 更新底部提示
        self.device_hint_label.configure(text=f"当前设备: {device['sn']}",
                                          text_color=COLORS["primary"])

    def _update_device_info_visibility(self):
        """更新设备信息可见性"""
        if self.selected_device_sn:
            # 显示设备信息卡片，在分隔线之前
            self.device_info_frame.pack(fill="x", pady=(0, 8), before=self.device_separator)
        else:
            # 隐藏设备信息卡片
            self.device_info_frame.pack_forget()

    def _show_device_screen(self):
        """显示设备屏幕镜像"""
        if not self.selected_device_sn:
            self._show_info_dialog("提示", "请先选择一个设备")
            return

        nav_bar_height = 60
        display_w = ui_config.size.SCREEN_MIRROR_MAX_WIDTH
        display_h = ui_config.size.SCREEN_MIRROR_MAX_HEIGHT
        window_w = display_w
        window_h = display_h + nav_bar_height

        if self.screen_mirror_window and self.screen_mirror_window.winfo_exists():
            self.screen_mirror_window.destroy()

        self.screen_mirror_window = ctk.CTkToplevel(self)
        self.screen_mirror_window.title(f"设备屏幕 - {self.selected_device_sn}")
        self.screen_mirror_window.geometry(f"{window_w}x{window_h}")
        self.screen_mirror_window.minsize(200, 200)
        self.screen_mirror_window.resizable(True, True)

        self._swipe_data = {"start_x": 0, "start_y": 0}
        self._last_screen_size = (0, 0)

        self.screen_frame = ctk.CTkFrame(self.screen_mirror_window, fg_color="black")
        self.screen_frame.pack(fill="both", expand=True)

        self.screen_canvas = tk.Canvas(self.screen_frame, width=display_w, height=display_h,
                                        bg="black", highlightthickness=0)
        self.screen_canvas.pack(padx=0, pady=0)
        
        self._canvas_img_id = None

        self.screen_canvas.bind("<ButtonPress-1>", self._on_swipe_start)
        self.screen_canvas.bind("<ButtonRelease-1>", self._on_swipe_end)

        nav_frame = ctk.CTkFrame(self.screen_mirror_window, fg_color="#1a1a1a", corner_radius=0)
        nav_frame.pack(fill="x", pady=0)

        self.nav_inner = ctk.CTkFrame(nav_frame, fg_color="transparent")
        self.nav_inner.pack(fill="x", padx=20, pady=8)

        back_icon = self._create_back_icon()
        home_icon = self._create_home_icon()
        recent_icon = self._create_recent_icon()

        btn_style = {
            "width": 50,
            "height": 50,
            "fg_color": "transparent",
            "hover_color": "#333333",
            "border_width": 0,
            "corner_radius": 0,
        }

        self.back_btn = ctk.CTkButton(self.nav_inner, image=back_icon, text="", **btn_style,
                                      command=self._on_back_press)
        self.back_btn.pack(side="left")

        self.home_btn = ctk.CTkButton(self.nav_inner, image=home_icon, text="", **btn_style,
                                      command=self._on_home_press)
        self.home_btn.pack(side="left", padx=(display_w // 2 - 75, display_w // 2 - 75))

        self.recent_btn = ctk.CTkButton(self.nav_inner, image=recent_icon, text="", **btn_style,
                                        command=self._on_recent_press)
        self.recent_btn.pack(side="right")

        self._display_scale = 1.0
        self._display_size = (display_w, display_h)

        self.screen_mirror_tool.start_mirror(self.selected_device_sn, self._on_screen_frame)

        self.screen_mirror_window.protocol("WM_DELETE_WINDOW", self._close_screen_mirror)

    def _create_back_icon(self):
        """创建返回键图标 - 左箭头"""
        img = Image.new("RGBA", (40, 40), color=(0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.polygon([(22, 8), (8, 20), (22, 32)], fill="white")
        return ctk.CTkImage(light_image=img, dark_image=img, size=(32, 32))

    def _create_home_icon(self):
        """创建Home键图标 - 圆角矩形"""
        img = Image.new("RGBA", (40, 40), color=(0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle([(8, 8), (32, 32)], radius=4, fill="white")
        return ctk.CTkImage(light_image=img, dark_image=img, size=(32, 32))

    def _create_recent_icon(self):
        """创建最近任务键图标 - 两个矩形"""
        img = Image.new("RGBA", (40, 40), color=(0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle([(6, 10), (34, 17)], radius=2, fill="white")
        draw.rounded_rectangle([(6, 23), (34, 30)], radius=2, fill="white")
        return ctk.CTkImage(light_image=img, dark_image=img, size=(32, 32))

    def _on_back_press(self):
        """处理返回键点击"""
        self.screen_mirror_tool.press_back()

    def _on_home_press(self):
        """处理Home键点击"""
        self.screen_mirror_tool.press_home()

    def _on_recent_press(self):
        """处理最近任务键点击"""
        self.screen_mirror_tool.press_recent()

    def _on_swipe_start(self, event):
        """滑动开始"""
        self._swipe_data["start_x"] = event.x
        self._swipe_data["start_y"] = event.y

    def _on_swipe_end(self, event):
        """滑动结束 - 判断是点击还是滑动"""
        delta_x = event.x - self._swipe_data["start_x"]
        delta_y = event.y - self._swipe_data["start_y"]

        if abs(delta_x) > 15 or abs(delta_y) > 15:
            self._swipe_on_phone(self._swipe_data["start_x"], self._swipe_data["start_y"], event.x, event.y)
        else:
            self._on_screen_click(event)

    def _swipe_on_phone(self, start_x, start_y, end_x, end_y):
        """在手机上执行滑动"""
        if not self.screen_mirror_tool.is_running:
            return

        # 使用实际的屏幕尺寸和缩放比例
        if not hasattr(self, '_actual_screen_size'):
            return
        
        actual_w, actual_h = self._actual_screen_size
        if actual_w == 0 or actual_h == 0:
            return

        scale = min(ui_config.size.SCREEN_MIRROR_MAX_WIDTH / actual_w, ui_config.size.SCREEN_MIRROR_MAX_HEIGHT / actual_h, 1.0)
        phone_start_x = int(start_x / scale)
        phone_start_y = int(start_y / scale)
        phone_end_x = int(end_x / scale)
        phone_end_y = int(end_y / scale)

        phone_start_x = max(0, min(phone_start_x, actual_w - 1))
        phone_start_y = max(0, min(phone_start_y, actual_h - 1))
        phone_end_x = max(0, min(phone_end_x, actual_w - 1))
        phone_end_y = max(0, min(phone_end_y, actual_h - 1))

        self.screen_mirror_tool.swipe(phone_start_x, phone_start_y, phone_end_x, phone_end_y)

    def _on_screen_click(self, event):
        """处理弹窗中的鼠标点击事件"""
        if not self.screen_mirror_tool.is_running:
            return

        # 使用实际的屏幕尺寸和缩放比例
        if not hasattr(self, '_actual_screen_size'):
            return
        
        actual_w, actual_h = self._actual_screen_size
        if actual_w == 0 or actual_h == 0:
            return

        display_w, display_h = self._display_size

        scale = min(ui_config.size.SCREEN_MIRROR_MAX_WIDTH / actual_w, ui_config.size.SCREEN_MIRROR_MAX_HEIGHT / actual_h, 1.0)
        phone_x = int(event.x / scale)
        phone_y = int(event.y / scale)

        phone_x = max(0, min(phone_x, actual_w - 1))
        phone_y = max(0, min(phone_y, actual_h - 1))

        self.screen_mirror_tool.click(phone_x, phone_y)

    def _on_screen_frame(self, img):
        """屏幕帧回调"""
        if not self.screen_mirror_window or not self.screen_mirror_window.winfo_exists():
            return

        self.screen_mirror_window.after(0, self._update_screen_frame, img)

    def _update_screen_frame(self, img):
        """在主线程中更新屏幕帧"""
        if not self.screen_mirror_window or not self.screen_mirror_window.winfo_exists():
            return

        try:
            actual_w, actual_h = img.size
            
            max_width = ui_config.size.SCREEN_MIRROR_MAX_WIDTH
            max_height = ui_config.size.SCREEN_MIRROR_MAX_HEIGHT
            scale = min(max_width / actual_w, max_height / actual_h, 1.0)
            display_w = int(actual_w * scale)
            display_h = int(actual_h * scale)

            if (display_w, display_h) != self._last_screen_size:
                self._last_screen_size = (display_w, display_h)
                
                nav_bar_height = 60
                new_window_w = display_w
                new_window_h = display_h + nav_bar_height
                
                self.screen_mirror_window.geometry(f"{new_window_w}x{new_window_h}")
                self.screen_mirror_window.minsize(new_window_w, new_window_h)
                self.screen_mirror_window.resizable(False, False)
                
                self.screen_canvas.config(width=display_w, height=display_h)
                self.screen_canvas.pack(padx=0, pady=0)
                
                self._update_nav_buttons_layout(display_w)
            
            img_resized = img.resize((display_w, display_h))
            tk_img = ImageTk.PhotoImage(img_resized)

            if self._canvas_img_id:
                self.screen_canvas.itemconfig(self._canvas_img_id, image=tk_img)
            else:
                self._canvas_img_id = self.screen_canvas.create_image(0, 0, image=tk_img, anchor="nw")
            
            self.screen_canvas.image = tk_img
            
            self._display_size = (display_w, display_h)
            self._actual_screen_size = (actual_w, actual_h)
        except Exception as e:
            logger.error(f"屏幕帧处理失败: {e}")

    def _update_nav_buttons_layout(self, display_w):
        """更新导航按钮布局"""
        self.back_btn.pack_forget()
        self.home_btn.pack_forget()
        self.recent_btn.pack_forget()
        
        self.back_btn.pack(side="left")
        self.home_btn.pack(side="left", padx=(display_w // 2 - 75, display_w // 2 - 75))
        self.recent_btn.pack(side="right")

    def _close_screen_mirror(self):
        """关闭屏幕镜像"""
        self.screen_mirror_tool.stop_mirror()
        if self.screen_mirror_window and self.screen_mirror_window.winfo_exists():
            self.screen_mirror_window.destroy()
            self.screen_mirror_window = None
        
        for attr in ['_frame_initialized', '_canvas_img_id', '_actual_screen_size', '_last_screen_size']:
            if hasattr(self, attr):
                delattr(self, attr)

    def _new_chat(self):
        """新建对话"""
        cid = str(uuid.uuid4())
        self.chat_history[self.current_chat] = self.messages.copy()
        self.current_chat = cid
        self._clear_messages()
        self._add_welcome_message()


# ================== 主程序入口 ==================

if __name__ == "__main__":
    app = AgentGUI()
    app.mainloop()
