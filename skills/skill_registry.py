"""技能注册中心：统一管理所有技能，关联工具注册中心"""

from tools.base_tool import ToolRegistry as ToolRegistryCore
from .skill_adapters import (
    CalculatorSkill,
    TimeSkill,
    SearchSkill,
    SystemInfoSkill,
    AdbSkill,
    UIAutomationSkill,
    StepSchedulerSkill
)


class SkillRegistry:
    def __init__(self):
        # 初始化工具注册中心（复用已有工具逻辑）
        self.tool_registry = ToolRegistryCore()
        self.skills = {}
        self._register_all_skills()  # 自动注册所有技能

    def _register_all_skills(self):
        """注册所有技能（与工具一一对应）"""
        skill_classes = [
            CalculatorSkill,
            TimeSkill,
            SearchSkill,
            SystemInfoSkill,
            AdbSkill,
            UIAutomationSkill,
            StepSchedulerSkill
        ]

        for cls in skill_classes:
            skill = cls(tool_registry=self.tool_registry)
            self.skills[skill.name] = skill
            print(f"已注册技能：{skill.name}")

    def call_skill(self, skill_name: str, params: dict) -> str:
        """调用指定技能"""
        if skill_name not in self.skills:
            return f"错误：未找到技能 -> {skill_name}"

        try:
            return self.skills[skill_name].run(**params)
        except Exception as e:
            return f"技能调用异常：{str(e)}"

    def get_skill_descriptions(self) -> str:
        """获取所有技能的自然语言描述（给大模型使用）"""
        desc_list = []
        for skill in self.skills.values():
            desc_list.append(f"- {skill.name}：{skill.description}")
        return "\n".join(desc_list)


# 测试示例
if __name__ == "__main__":
    # 初始化技能注册中心
    skill_registry = SkillRegistry()

    # 测试调用「系统信息查询」技能
    sys_info_result = skill_registry.call_skill("system_info", {})
    print("系统信息技能执行结果：")
    print(sys_info_result)

    # 测试调用「计算」技能
    calc_result = skill_registry.call_skill("calculator", {"expression": "100 + 200 * 3"})
    print("\n计算技能执行结果：")
    print(calc_result)