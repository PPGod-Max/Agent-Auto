from .base_tool import BaseTool
from datetime import datetime

class TimeTool(BaseTool):
    name = "current_time"
    description = "获取当前时间，无参数"

    def run(self):
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")