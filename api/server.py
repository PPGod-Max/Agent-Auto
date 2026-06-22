"""
Agent 后端 API 服务
提供设备管理、聊天对话等接口
"""
import subprocess
import asyncio
import logging
import sys

logger = logging.getLogger(__name__)

# 延迟导入 FastAPI，避免模块加载时失败
try:
    from fastapi import FastAPI
    from fastapi.middleware.cors import CORSMiddleware
    from pydantic import BaseModel
    _FASTAPI_AVAILABLE = True
except ImportError:
    logger.warning("fastapi/pydantic 未安装，正在尝试自动安装...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "fastapi", "uvicorn", "pydantic", "-q"])
        from fastapi import FastAPI
        from fastapi.middleware.cors import CORSMiddleware
        from pydantic import BaseModel
        _FASTAPI_AVAILABLE = True
    except Exception:
        _FASTAPI_AVAILABLE = False
        logger.error("fastapi/uvicorn/pydantic 安装失败，请手动安装: pip install fastapi uvicorn pydantic")

from typing import Optional

if _FASTAPI_AVAILABLE:
    app = FastAPI(title="Agent API", version="1.0.0")

    # 跨域配置
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ==================== 数据模型 ====================

    class ChatRequest(BaseModel):
        message: str
        device_sn: str = ""


    class DeviceInfo(BaseModel):
        sn: str
        status: str  # "connected" | "offline"
        model: str = ""
        android_version: str = ""
        battery: int = 0

else:
    app = None


# ==================== ADB 工具 ====================

def run_adb_command(cmd: str, timeout: int = 10) -> str:
    """执行 ADB 命令并返回输出"""
    try:
        result = subprocess.run(
            f"adb {cmd}",
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
        )
        return result.stdout.strip()
    except subprocess.TimeoutExpired:
        return ""
    except Exception as e:
        logger.error(f"ADB 命令执行失败: {e}")
        return ""


def get_adb_devices() -> list:
    """通过 adb devices 获取设备列表"""
    output = run_adb_command("devices")
    devices = []

    for line in output.split("\n")[1:]:  # 跳过 "List of devices attached"
        line = line.strip()
        if not line:
            continue

        parts = line.split("\t")
        if len(parts) != 2:
            continue

        sn, status = parts
        if status == "device":
            # 获取设备详细信息
            model = run_adb_command(f"-s {sn} shell getprop ro.product.model")
            android_version = run_adb_command(f"-s {sn} shell getprop ro.build.version.release")
            battery_str = run_adb_command(
                f"-s {sn} shell dumpsys battery",
                timeout=5
            )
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


# ==================== API 路由 ====================

if _FASTAPI_AVAILABLE:
    @app.get("/api/devices")
    async def list_devices():
        """获取已连接的设备列表（通过 adb devices）"""
        # 在线程池中运行 ADB 命令（避免阻塞事件循环）
        loop = asyncio.get_event_loop()
        devices = await loop.run_in_executor(None, get_adb_devices)
        return {"devices": devices}


    @app.post("/api/chat")
    async def chat(request: ChatRequest):
        """处理用户聊天消息"""
        from core.agent import BaseAgent

        if not request.device_sn:
            return {"response": "⚠️ 请先选择设备！"}

        try:
            agent = BaseAgent(name="猪包助手")
            response = agent.run(request.message)
            return {"response": response}
        except Exception as e:
            logger.error(f"聊天处理失败: {e}", exc_info=True)
            return {"response": f"处理失败：{str(e)}"}


    @app.get("/api/health")
    async def health_check():
        """健康检查"""
        return {"status": "ok"}
