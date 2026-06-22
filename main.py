#!/usr/bin/env python3
import sys
import os

# 绝对路径修复：强制把当前文件夹加入 Python 搜索路径
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

# 导入（现在一定能找到）
try:
    from core.agent import BaseAgent
except Exception as e:
    print(f"导入失败，错误信息：{e}")
    print(f"当前项目根目录：{BASE_DIR}")
    sys.exit(1)

# 定义ANSI颜色代码
class Colors:
    # 亮红色（用户输入）
    USER_RED = "\033[91m"
    # 亮绿色（AI回答）
    AGENT_GREEN = "\033[92m"
    # 重置颜色
    RESET = "\033[0m"

def main():
    print("=" * 50)
    print("🤖 企业级智能Agent已启动")
    print("输入 exit / quit 退出")
    print("=" * 50)

    agent = BaseAgent()

    while True:
        # 用户输入：亮红色
        user_input = input(f"\n{Colors.USER_RED}你：{Colors.RESET}")
        if user_input.lower() in ["exit", "quit", "q"]:
            print("👋 Agent已退出")
            break

        response = agent.run(user_input)
        # AI回答：亮绿色
        print(f"{Colors.AGENT_GREEN}🤖 Agent：{response}{Colors.RESET}")

if __name__ == "__main__":
    main()