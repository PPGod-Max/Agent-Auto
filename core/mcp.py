from typing import List


class MCPManager:
    """多智能体协作管理器（MCP）"""

    def __init__(self):
        self.agents: List = []  # 管理的智能体列表

    def register_agent(self, agent) -> None:
        """注册智能体到MCP"""
        self.agents.append(agent)
        print(f"智能体[{agent.name}]已注册到MCP")

    def dispatch_task(self, task: str, agent_type: str = None) -> str:
        """向智能体分发任务"""
        if not self.agents:
            return "MCP中无可用智能体"

        # 延迟导入BaseAgent（打破循环依赖）
        from core.agent import BaseAgent
        # 筛选目标智能体
        target_agents = [a for a in self.agents if a.type == agent_type] if agent_type else self.agents
        if not target_agents:
            return f"MCP中无{agent_type}类型的智能体"

        # 执行任务
        result = target_agents[0].run(task)
        return f"MCP调度结果：{result}"

    def get_agent_status(self) -> str:
        """获取所有智能体状态"""
        if not self.agents:
            return "MCP中无智能体"
        status = "\n".join([f"智能体[{a.name}] - 状态：{a.status}" for a in self.agents])
        return f"MCP智能体状态：\n{status}"