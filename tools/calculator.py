import ast
import operator
from .base_tool import BaseTool


class CalculatorTool(BaseTool):
    name = "calculator"
    description = "数学计算器，参数：{'expression': '表达式'}"

    # 仅允许的安全运算符映射
    _SAFE_OPERATORS = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod,
        ast.Pow: operator.pow,
        ast.USub: operator.neg,
        ast.UAdd: operator.pos,
    }

    def run(self, expression: str = ""):
        if not expression:
            return "错误：缺少计算表达式"
        try:
            result = self._safe_eval(expression)
            return f"{expression} = {result}"
        except Exception as e:
            return f"计算失败：{str(e)}"

    def _safe_eval(self, expression: str):
        """安全计算表达式：仅允许数学运算，禁止函数调用和变量访问"""
        node = ast.parse(expression.strip(), mode="eval").body

        def _eval_node(node):
            if isinstance(node, ast.Constant):  # Python 3.8+
                return node.value
            elif isinstance(node, ast.Num):  # Python 3.7 兼容
                return node.n
            elif isinstance(node, ast.BinOp):
                left = _eval_node(node.left)
                right = _eval_node(node.right)
                op_type = type(node.op)
                if op_type not in self._SAFE_OPERATORS:
                    raise ValueError(f"不支持的运算符：{op_type.__name__}")
                return self._SAFE_OPERATORS[op_type](left, right)
            elif isinstance(node, ast.UnaryOp):
                operand = _eval_node(node.operand)
                op_type = type(node.op)
                if op_type not in self._SAFE_OPERATORS:
                    raise ValueError(f"不支持的一元运算符：{op_type.__name__}")
                return self._SAFE_OPERATORS[op_type](operand)
            else:
                raise ValueError("表达式包含不允许的操作")

        return _eval_node(node)
