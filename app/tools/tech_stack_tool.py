"""工具门面模块：把服务层能力封装成智能体可调用的简单接口。"""

from pathlib import Path

from app.services.tech_detect_service import TechDetectService


class TechStackTool:
    """TechStackTool 类：封装与其名称对应的业务数据、状态或行为。"""
    def __init__(self) -> None:
        """初始化对象依赖和运行时状态。"""
        self.tech_service = TechDetectService()

    def detect_tech_stack(self, repo_path: Path) -> dict:
        """检测函数：根据文件名、依赖、源码和配置线索推断目标信息。"""
        return self.tech_service.detect(repo_path)
