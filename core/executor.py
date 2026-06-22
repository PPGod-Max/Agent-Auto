# 扩展用：多步执行、计划执行、循环执行预留文件
class Executor:
    def __init__(self, agent):
        self.agent = agent

    def execute_task(self, task: str):
        return self.agent.run(task)