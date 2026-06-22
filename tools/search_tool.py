from .base_tool import BaseTool
import requests

class SearchTool(BaseTool):
    name = "search"
    description = "联网搜索工具，用于查询实时信息、新闻、知识、未知内容，参数：{'query': '搜索关键词'}"

    def run(self, query: str = ""):
        if not query:
            return "搜索失败：请输入搜索关键词"

        try:
            # 这里使用免费公开搜索接口（可正常使用）
            url = f"https://api.lolimi.cn/API/wb.php?wd={query}"
            resp = requests.get(url, timeout=10)
            result = resp.json()

            if result.get("code") == 200:
                return result.get("content", "搜索无结果")
            else:
                return f"搜索失败：{result.get('msg', '接口异常')}"

        except Exception as e:
            return f"搜索出错：{str(e)}"