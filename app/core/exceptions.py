"""核心支撑模块：提供全局配置、日志和统一异常定义。"""

class AppError(Exception):
    """AppError 类：封装与其名称对应的业务数据、状态或行为。"""
    status_code = 400

    def __init__(self, message: str, status_code: int | None = None) -> None:
        """初始化对象依赖和运行时状态。"""
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code


class NotFoundError(AppError):
    """NotFoundError 类：封装与其名称对应的业务数据、状态或行为。"""
    status_code = 404


class ConfigurationError(AppError):
    """ConfigurationError 类：封装与其名称对应的业务数据、状态或行为。"""
    status_code = 503


class RepositoryError(AppError):
    """RepositoryError 类：封装与其名称对应的业务数据、状态或行为。"""
    status_code = 400


class FileAccessError(AppError):
    """FileAccessError 类：封装与其名称对应的业务数据、状态或行为。"""
    status_code = 400
