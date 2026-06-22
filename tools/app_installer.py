"""
应用安装工具 - 从网络APK仓库自动查找并安装应用
支持自然语言应用名 → 包名 → APK路径 → ADB安装
"""
from tools.base_tool import BaseTool
import os
import subprocess
import time
import logging
import re
from typing import Optional, Dict, List

logger = logging.getLogger(__name__)

# APK 仓库根路径
APK_REPO_PATH = r"\\10.205.101.100\automation\dzppt\ppt_test_resources\app_repo\packages"

# 应用名 → 包名 映射（常见别名）
APP_NAME_MAP = {
    # 社交
    "facebook": "com.facebook.katana",
    "facebook lite": "com.facebook.lite",
    "fb": "com.facebook.katana",
    "脸书": "com.facebook.katana",
    "instagram": "com.instagram.android",
    "ins": "com.instagram.android",
    "whatsapp": "com.whatsapp",
    "ws": "com.whatsapp",
    "微信": "com.tencent.mm",
    "twitter": "com.twitter.android",
    "x": "com.twitter.android",
    "推特": "com.twitter.android",
    "tiktok": "com.ss.android.ugc.aweme",
    "抖音": "com.ss.android.ugc.aweme",
    "snapchat": "com.snapchat.android",
    "telegram": "org.telegram.messenger",
    "tg": "org.telegram.messenger",
    "电报": "org.telegram.messenger",
    "line": "jp.naver.line.android",
    "viber": "com.vkontakte.android",
    "zalo": "com.zing.zalo",
    "vk": "com.vkontakte.android",
    "weibo": "com.sina.weibo",
    "微博": "com.sina.weibo",
    "xiaohongshu": "com.xingin.xhs",
    "小红书": "com.xingin.xhs",
    "sharechat": "in.mohalla.sharechat",
    "josh": "in.mohalla.video",
    "messaging": "com.google.android.apps.messaging",
    "messenger": "com.google.android.apps.messaging",
    # 购物
    "shopee": "com.shopee.ph",
    "lazada": "com.lazada.android",
    "amazon": "com.amazon.mShop.android.shopping",
    "亚马逊": "com.amazon.mShop.android.shopping",
    "aliexpress": "com.alibaba.intl.android.apps.poseidon",
    "速卖通": "com.alibaba.intl.android.apps.poseidon",
    "jumia": "com.jumia.android",
    "flipkart": "com.flipkart.android",
    "meesho": "com.meesho.supply",
    "olx": "com.olx.ssa.gh",
    "taobao": "com.taobao.taobao",
    "淘宝": "com.taobao.taobao",
    "jd": "com.jingdong.app.mall",
    "京东": "com.jingdong.app.mall",
    "wildberries": "com.wildberries.ru",
    "ozon": "ru.ozon.app.android",
    # 视频/音乐
    "youtube": "com.google.android.youtube",
    "yt": "com.google.android.youtube",
    "youtube music": "com.google.android.apps.youtube.music",
    "netflix": "com.netflix.mediaclient",
    "spotify": "com.spotify.music",
    "vlc": "org.videolan.vlc",
    "mx player": "com.mxtech.videoplayer.ad",
    "disney": "com.disney.disneyplus",
    "disney plus": "com.disney.disneyplus",
    "bilibili": "tv.danmaku.bili",
    "哔哩哔哩": "tv.danmaku.bili",
    "爱奇艺": "com.qiyi",  # 如果有的话
    "aiqiyi": "com.qiyi", 
    "tencent video": "com.tencent.qqlive",
    "腾讯视频": "com.tencent.qqlive",
    # 工具
    "chrome": "com.android.chrome",
    "谷歌浏览器": "com.android.chrome",
    "google maps": "com.google.android.apps.maps",
    "谷歌地图": "com.google.android.apps.maps",
    "gmail": "com.google.android.gm",
    "翻译": "com.google.android.apps.translate",
    "google translate": "com.google.android.apps.translate",
    "opera": "com.opera.mini.native",
    "opera mini": "com.opera.mini.native",
    "opera news": "com.opera.app.news",
    "opera browser": "com.opera.mini.native",
    "uc browser": "com.uc.browser",  # 如果有的话
    "yandex browser": "com.yandex.browser",
    "sogou input": "com.sohu.inputmethod.sogou",
    "搜狗输入法": "com.sohu.inputmethod.sogou",
    "baidu input": "com.baidu.input",
    "百度输入法": "com.baidu.input",
    "camscanner": "com.intsig.camscanner",
    "扫描全能王": "com.intsig.camscanner",
    # 金融
    "paypal": "com.paypal.android.p2pmobile",  # 如果有的话
    "gcash": "com.globe.gcash.android",
    "mpesa": "com.safaricom.mpesa.lifestyle",
    "phonepe": "com.phonepe.app",
    "gopay": "com.gojek.gopay",
    "dana": "id.dana",
    "ovo": "ovo.id",
    "alipay": "com.eg.android.AlipayGphone",
    "支付宝": "com.eg.android.Alipaygphone",
    # 游戏
    "subway surfers": "com.kiloo.subwaysurf",
    "temple run": "com.imangi.templerun",
    "candy crush": "com.king.candycrushsaga",
    "roblox": "com.roblox.client",
    "free fire": "com.dts.freefiremax",
    "FF": "com.dts.freefiremax",
    "pubg": "com.mobile.legends",
    "codm": "com.garena.game.codm",
    "puzzle": "com.puzzle.fun.free.nutsort",
    # AI
    "chatgpt": "com.openai.chatgpt",
    "deepseek": "com.deepseek.chat",
    # 其他
    "truecaller": "com.truecaller",
    "booking": "com.booking.android",  # 如果有的话
    "uber": "com.ubercab",  # 如果有的话
    "bolt": "com.taxsee.taxsee",
    "inDriver": "com.indev.inDriver",  # 如果有的话
    "zoom": "us.zoom.videomeetings",  # 如果有的话
    "skype": "com.skype.raider",  # 如果有的话
    "pinterest": "com.pinterest",
    "tinder": "com.tinder",  # 如果有的话
}


class AppInstallerTool(BaseTool):
    name = "app_installer"
    description = """应用安装工具：从网络APK仓库自动查找并安装应用到设备。
    参数：
    - action：操作类型
      · install（安装应用，需 app_name 或 package_name）
      · search（搜索可用应用，需 keyword）
      · list（列出所有可用应用）
    - device_sn：设备序列号
    - app_name：应用名称（如"facebook"、"微信"）
    - package_name：包名（如"com.facebook.katana"）
    """

    def __init__(self):
        super().__init__()
        self._app_cache = None  # 缓存可用应用列表

    def run(self, **kwargs) -> str:
        action = kwargs.get("action", "")
        device_sn = kwargs.get("device_sn", "")

        if action == "install":
            return self._install_app(device_sn, kwargs)
        elif action == "search":
            return self._search_app(kwargs.get("keyword", ""))
        elif action == "list":
            return self._list_apps()
        else:
            return f"不支持的 action：{action}，支持：install/search/list"

    def _get_available_apps(self) -> Dict[str, str]:
        """扫描APK仓库，返回 {包名: 最新APK路径} 映射"""
        if self._app_cache is not None:
            return self._app_cache

        apps = {}
        if not os.path.exists(APK_REPO_PATH):
            logger.warning(f"APK仓库路径不存在：{APK_REPO_PATH}")
            return apps

        try:
            for pkg_dir in os.listdir(APK_REPO_PATH):
                pkg_path = os.path.join(APK_REPO_PATH, pkg_dir)
                if not os.path.isdir(pkg_path):
                    continue

                # 在版本子目录中查找最新的 APK
                latest_apk = None
                latest_version = -1

                try:
                    for ver_dir in os.listdir(pkg_path):
                        ver_path = os.path.join(pkg_path, ver_dir)
                        if not os.path.isdir(ver_path):
                            continue
                        for f in os.listdir(ver_path):
                            if f.endswith('.apk') or f.endswith('.xapk'):
                                try:
                                    ver_num = int(ver_dir)
                                    if ver_num > latest_version:
                                        latest_version = ver_num
                                        latest_apk = os.path.join(ver_path, f)
                                except ValueError:
                                    # 版本号不是纯数字，直接使用
                                    if latest_apk is None:
                                        latest_apk = os.path.join(ver_path, f)
                except Exception:
                    continue

                if latest_apk:
                    apps[pkg_dir] = latest_apk
        except Exception as e:
            logger.error(f"扫描APK仓库失败：{e}")

        self._app_cache = apps
        logger.info(f"APK仓库扫描完成，共找到 {len(apps)} 个应用")
        return apps

    def _resolve_app_name(self, app_name: str) -> Optional[str]:
        """将自然语言应用名解析为包名"""
        name_lower = app_name.lower().strip()

        # 1. 直接匹配别名映射
        if name_lower in APP_NAME_MAP:
            return APP_NAME_MAP[name_lower]

        # 2. 模糊匹配别名
        for alias, pkg in APP_NAME_MAP.items():
            if alias in name_lower or name_lower in alias:
                return pkg

        # 3. 在仓库中搜索（包名包含关键词）
        apps = self._get_available_apps()
        # 精确匹配
        if name_lower in apps:
            return name_lower
        # 模糊匹配包名
        for pkg in apps:
            if name_lower in pkg.lower():
                return pkg
            # 提取包名最后一段（如 com.facebook.katana → katana）
            last_part = pkg.split('.')[-1]
            if name_lower == last_part:
                return pkg

        return None

    def _install_app(self, device_sn: str, kwargs: dict) -> str:
        """安装应用到设备"""
        app_name = kwargs.get("app_name", "")
        package_name = kwargs.get("package_name", "")

        # 解析包名
        pkg = None
        if package_name:
            pkg = package_name
        elif app_name:
            pkg = self._resolve_app_name(app_name)

        if not pkg:
            # 尝试把 app_name 当作包名直接查找
            apps = self._get_available_apps()
            if app_name in apps:
                pkg = app_name
            else:
                return f"❌ 未找到应用「{app_name}」\n提示：请确认应用名称，或使用 search 功能搜索"

        # 查找 APK 路径
        apps = self._get_available_apps()
        apk_path = apps.get(pkg)
        if not apk_path:
            return f"❌ 未找到应用「{pkg}」的 APK 文件"

        if not device_sn:
            return "❌ 缺少 device_sn 参数"

        # 执行安装
        try:
            # 先检查设备连接
            result = subprocess.run(
                ["adb", "-s", device_sn, "shell", "echo", "connected"],
                capture_output=True, timeout=5
            )
            if result.returncode != 0:
                subprocess.run(["adb", "connect", device_sn], capture_output=True, timeout=5)

            # 处理 .xapk 格式（需要解压）
            if apk_path.endswith('.xapk'):
                return self._install_xapk(device_sn, apk_path, app_name or pkg, pkg)

            # 安装普通 APK（-d 允许降级）
            install_result = subprocess.run(
                ["adb", "-s", device_sn, "install", "-r", "-d", apk_path],
                capture_output=True, timeout=120
            )
            stdout = install_result.stdout.decode('utf-8', errors='ignore')
            stderr = install_result.stderr.decode('utf-8', errors='ignore')

            if "Success" in stdout or install_result.returncode == 0:
                return f"✅ 应用安装成功！\n  应用：{app_name or pkg}\n  包名：{pkg}\n  APK：{os.path.basename(apk_path)}"
            else:
                return f"❌ 应用安装失败\n  应用：{app_name or pkg}\n  包名：{pkg}\n  错误：{stderr or stdout}"
        except subprocess.TimeoutExpired:
            return f"❌ 安装超时（120秒）：{app_name or pkg}"
        except Exception as e:
            return f"❌ 安装异常：{str(e)}"

    def _install_xapk(self, device_sn: str, xapk_path: str, app_name: str, pkg: str) -> str:
        """安装 .xapk 格式（解压后用 install-multiple 安装所有分片）"""
        import zipfile
        import tempfile
        import shutil

        temp_dir = None
        try:
            # 创建临时目录
            temp_dir = tempfile.mkdtemp(prefix="xapk_")

            # 解压 xapk
            with zipfile.ZipFile(xapk_path, 'r') as zip_ref:
                zip_ref.extractall(temp_dir)

            # 收集所有 APK 文件
            all_apks = []
            for f in os.listdir(temp_dir):
                if f.endswith('.apk'):
                    all_apks.append(os.path.join(temp_dir, f))

            if not all_apks:
                return f"❌ XAPK 解压后未找到 APK 文件：{os.path.basename(xapk_path)}"

            if len(all_apks) == 1:
                # 只有一个 APK，直接安装（-d 允许降级）
                install_result = subprocess.run(
                    ["adb", "-s", device_sn, "install", "-r", "-d", all_apks[0]],
                    capture_output=True, timeout=180
                )
            else:
                # 多个分片，使用 install-multiple 一次性安装（-d 允许降级）
                install_cmd = ["adb", "-s", device_sn, "install-multiple", "-r", "-d"] + all_apks
                install_result = subprocess.run(
                    install_cmd,
                    capture_output=True, timeout=180
                )

            stdout = install_result.stdout.decode('utf-8', errors='ignore')
            stderr = install_result.stderr.decode('utf-8', errors='ignore')

            if "Success" in stdout or install_result.returncode == 0:
                return f"✅ XAPK 安装成功！\n  应用：{app_name}\n  包名：{pkg}\n  文件：{os.path.basename(xapk_path)}（{len(all_apks)}个分片）"
            else:
                return f"❌ XAPK 安装失败\n  应用：{app_name}\n  包名：{pkg}\n  错误：{stderr or stdout}"

        except subprocess.TimeoutExpired:
            return f"❌ XAPK 安装超时（180秒）：{app_name}"
        except Exception as e:
            return f"❌ XAPK 处理异常：{str(e)}"
        finally:
            if temp_dir and os.path.exists(temp_dir):
                shutil.rmtree(temp_dir, ignore_errors=True)

    def _search_app(self, keyword: str) -> str:
        """搜索可用应用"""
        if not keyword:
            return "❌ 请提供搜索关键词"

        apps = self._get_available_apps()
        keyword_lower = keyword.lower()

        results = []
        for pkg in apps:
            if keyword_lower in pkg.lower():
                results.append(f"  ✅ {pkg}")

        # 也搜索别名
        for alias, pkg in APP_NAME_MAP.items():
            if keyword_lower in alias.lower() and pkg in apps:
                results.append(f"  ✅ {pkg}（别名：{alias}）")

        if results:
            return f"🔍 搜索「{keyword}」找到 {len(results)} 个应用：\n" + "\n".join(results[:20])
        else:
            return f"🔍 未找到与「{keyword}」相关的应用"

    def _list_apps(self) -> str:
        """列出所有可用应用"""
        apps = self._get_available_apps()
        if not apps:
            return "❌ APK仓库为空或路径不可访问"

        lines = [f"📦 APK仓库共有 {len(apps)} 个应用："]
        for i, pkg in enumerate(sorted(apps.keys()), 1):
            lines.append(f"  {i}. {pkg}")
        return "\n".join(lines)
