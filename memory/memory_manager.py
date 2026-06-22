from typing import List, Dict, Optional


class Memory:
    """对话记忆管理器"""
    
    def __init__(self, max_length: int = 10):
        self.max_length = max_length
        self.history: List[Dict] = []

    def add(self, role: str, content: str) -> None:
        """添加对话记忆"""
        self.history.append({"role": role, "content": content})
        # 超过最大长度则截断
        if len(self.history) > self.max_length:
            self.history = self.history[-self.max_length:]

    def get_history(self) -> List[Dict]:
        """获取对话记忆"""
        return self.history
    
    def get_last_n(self, n: int) -> List[Dict]:
        """获取最后N条对话记忆"""
        if n <= 0:
            return []
        return self.history[-n:]
    
    def clear(self) -> None:
        """清除所有对话记忆"""
        self.history = []
    
    def get_last_user_message(self) -> Optional[str]:
        """获取最后一条用户消息"""
        for msg in reversed(self.history):
            if msg["role"] == "user":
                return msg["content"]
        return None
    
    def get_last_assistant_message(self) -> Optional[str]:
        """获取最后一条助手消息"""
        for msg in reversed(self.history):
            if msg["role"] == "assistant":
                return msg["content"]
        return None
    
    def __len__(self) -> int:
        """返回记忆长度"""
        return len(self.history)
    
    def is_empty(self) -> bool:
        """检查记忆是否为空"""
        return len(self.history) == 0