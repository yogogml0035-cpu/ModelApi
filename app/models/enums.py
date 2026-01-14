"""
核心枚举定义
"""
from enum import Enum


class ModelProvider(str, Enum):
    """模型提供商枚举"""
    DOUBAO = "doubao"
    QWEN = "qwen"
    DEEPSEEK = "deepseek"


class ChunkType(str, Enum):
    """流式响应块类型"""
    CHUNK = "chunk"
    DONE = "done"
    ERROR = "error"


class CircuitState(str, Enum):
    """熔断器状态"""
    CLOSED = "closed"      # 关闭状态，正常工作
    OPEN = "open"          # 开启状态，拒绝请求
    HALF_OPEN = "half_open"  # 半开状态，尝试恢复


class LogLevel(str, Enum):
    """日志级别"""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"