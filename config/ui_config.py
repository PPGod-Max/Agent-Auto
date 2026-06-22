from dataclasses import dataclass
from typing import Dict, Tuple, Optional


@dataclass(frozen=True)
class FontConfig:
    FAMILY: str = "Microsoft YaHei UI"
    EMOJI_FAMILY: str = "Segoe UI Emoji"
    
    # 字体大小规范 (参考 Claude/ChatGPT)
    MESSAGE: Tuple[str, int] = (FAMILY, 14)      # 消息正文 14px
    TIMESTAMP: Tuple[str, int] = (FAMILY, 12)   # 时间戳 12px
    AVATAR: Tuple[str, int] = (EMOJI_FAMILY, 16)  # 头像表情 16px
    INPUT: Tuple[str, int] = (FAMILY, 14)      # 输入框 14px
    BUTTON: Tuple[str, int] = (FAMILY, 13)      # 按钮 13px
    HEADER: Tuple[str, int] = (FAMILY, 16)     # 标题 16px
    STATUS: Tuple[str, int] = (FAMILY, 12)      # 状态提示 12px
    
    # 侧边栏
    SIDEBAR_TITLE: Tuple[str, int] = (FAMILY, 13)  # 侧边栏标题 13px Bold
    SIDEBAR_ITEM: Tuple[str, int] = (FAMILY, 13)   # 侧边栏项目 13px
    
    # 对话框
    DIALOG_TITLE: Tuple[str, int] = (FAMILY, 15)
    DIALOG_LABEL: Tuple[str, int] = (FAMILY, 14)
    DIALOG_INPUT: Tuple[str, int] = (FAMILY, 14)
    DIALOG_BUTTON: Tuple[str, int] = (FAMILY, 14)


@dataclass(frozen=True)
class ColorConfig:
    # 主色调 - Ant Design
    PRIMARY: str = "#1677FF"
    PRIMARY_LIGHT: str = "#4096FF"
    PRIMARY_SOFT: str = "#69B1FF"
    PRIMARY_DARK: str = "#0958D9"
    SUCCESS: str = "#52C41A"
    WARNING: str = "#FAAD14"
    ERROR: str = "#FF4D4F"
    
    # 背景色
    BG_MAIN: str = "#FFFFFF"
    BG_WHITE: str = "#FFFFFF"
    BG_GRAY: str = "#F7F8FA"
    BG_INFO: str = "#F7F8FA"
    
    # 边框色
    BORDER: str = "#E5E6EB"
    BORDER_LIGHT: str = "#F0F0F0"
    
    # 文字色
    TEXT_PRIMARY: str = "#1d2129"
    TEXT_SECONDARY: str = "#4e5969"
    TEXT_MUTED: str = "#86909c"
    TEXT_DISABLED: str = "#c9cdd4"
    
    # 聊天气泡 (参考 Claude/ChatGPT 风格)
    USER_BUBBLE: str = "#95EC69"       # 用户气泡（微信绿）
    USER_TEXT: str = "#1d2129"
    ASSISTANT_BUBBLE: str = "#F7F8FA"  # AI气泡（浅灰）
    ASSISTANT_BORDER: str = "#E5E6EB"
    ASSISTANT_TEXT: str = "#1d2129"
    
    # 头像
    TIMESTAMP: str = "#86909c"
    AVATAR_USER: str = "#52C41A"
    AVATAR_ASSISTANT: str = "#1677FF"
    
    # 其他
    SHADOW_COLOR: str = "#0a1628"
    
    # 输入框
    INPUT_BORDER: str = "#E5E6EB"
    CHAT_BACKGROUND: str = "#FFFFFF"


@dataclass(frozen=True)
class SizeConfig:
    AVATAR_SIZE: int = 32              # 头像 32px（更紧凑）
    BUBBLE_PADDING_X: int = 14         # 气泡内边距
    BUBBLE_PADDING_Y: int = 10
    BUBBLE_CORNER_RADIUS: int = 12     # 气泡圆角 12px
    MESSAGE_GAP: int = 20              # 消息间距 20px
    AVATAR_GAP: int = 10               # 头像与气泡间距
    
    INPUT_HEIGHT: int = 40
    BUTTON_HEIGHT: int = 36
    HEADER_HEIGHT: int = 50
    
    MIN_WINDOW_WIDTH: int = 400
    MIN_WINDOW_HEIGHT: int = 600
    
    TEXT_WIDTH_COEFFICIENT: int = 7
    MAX_TEXT_WIDTH: int = 40           # 气泡最大字符宽度
    MIN_TEXT_WIDTH: int = 10
    
    # 气泡宽度限制
    MIN_BUBBLE_WIDTH: int = 180        # 最小 180px
    MAX_BUBBLE_WIDTH: int = 520        # 最大 520px
    
    # 屏幕镜像弹窗尺寸
    SCREEN_MIRROR_MAX_WIDTH: int = 400
    SCREEN_MIRROR_MAX_HEIGHT: int = 800
    
    # 侧边栏
    SIDEBAR_WIDTH: int = 260
    SIDEBAR_WIDTH_TABLET: int = 200


@dataclass(frozen=True)
class ResponsiveConfig:
    MOBILE_BREAKPOINT: int = 480
    TABLET_BREAKPOINT: int = 768
    
    MOBILE_BUBBLE_RATIO: float = 0.75
    TABLET_BUBBLE_RATIO: float = 0.65
    DESKTOP_BUBBLE_RATIO: float = 0.55
    
    MIN_BUBBLE_WIDTH: int = 180
    MAX_BUBBLE_WIDTH: int = 520
    
    # 响应式断点
    BREAKPOINT_MOBILE: int = 768
    BREAKPOINT_TABLET: int = 1024
    BREAKPOINT_DESKTOP: int = 1200
    BREAKPOINT_LARGE: int = 1440


class UIConfig:
    font: FontConfig = FontConfig()
    color: ColorConfig = ColorConfig()
    size: SizeConfig = SizeConfig()
    responsive: ResponsiveConfig = ResponsiveConfig()
    
    @classmethod
    def get_bubble_wraplength(cls, window_width: int) -> int:
        if window_width < cls.responsive.MOBILE_BREAKPOINT:
            bubble_width = int(window_width * cls.responsive.MOBILE_BUBBLE_RATIO)
        elif window_width < cls.responsive.TABLET_BREAKPOINT:
            bubble_width = int(window_width * cls.responsive.TABLET_BUBBLE_RATIO)
        else:
            bubble_width = int(window_width * cls.responsive.DESKTOP_BUBBLE_RATIO)
        return max(cls.responsive.MIN_BUBBLE_WIDTH, min(bubble_width, cls.responsive.MAX_BUBBLE_WIDTH))
    
    @classmethod
    def get_colors_dict(cls) -> Dict[str, str]:
        """获取颜色字典（兼容旧代码）"""
        return {
            "primary": cls.color.PRIMARY,
            "primary_light": cls.color.PRIMARY_LIGHT,
            "primary_soft": cls.color.PRIMARY_SOFT,
            "primary_dark": cls.color.PRIMARY_DARK,
            "success": cls.color.SUCCESS,
            "warning": cls.color.WARNING,
            "danger": cls.color.ERROR,
            "bg_main": cls.color.BG_MAIN,
            "bg_white": cls.color.BG_WHITE,
            "bg_gray": cls.color.BG_GRAY,
            "bg_info": cls.color.BG_INFO,
            "border": cls.color.BORDER,
            "border_light": cls.color.BORDER_LIGHT,
            "text_primary": cls.color.TEXT_PRIMARY,
            "text_secondary": cls.color.TEXT_SECONDARY,
            "text_muted": cls.color.TEXT_MUTED,
            "text_disabled": cls.color.TEXT_DISABLED,
            "chat_user": cls.color.USER_BUBBLE,
            "chat_user_light": "#A8F085",
            "shadow_color": cls.color.SHADOW_COLOR,
        }


ui_config = UIConfig()
