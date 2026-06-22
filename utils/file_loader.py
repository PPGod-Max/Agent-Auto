import os


class FileLoader:
    @staticmethod
    def load_all_files(folder: str) -> str:
        """加载指定文件夹下的所有文件内容（作为知识库）"""
        folder_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", folder)
        if not os.path.exists(folder_path):
            return "知识库为空（文件夹不存在）"

        content = []
        for filename in os.listdir(folder_path):
            file_path = os.path.join(folder_path, filename)
            if os.path.isfile(file_path):
                with open(file_path, "r", encoding="utf-8") as f:
                    content.append(f"=== {filename} ===\n{f.read()}")
        return "\n\n".join(content)