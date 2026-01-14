"""
结构化日志系统
提供JSON格式日志、请求ID追踪和敏感信息保护
"""
import logging
import json
import re
from datetime import datetime
from typing import Any, Dict, Optional
from logging.handlers import RotatingFileHandler
import os


class SensitiveDataFilter:
    """敏感信息过滤器"""
    
    # 敏感字段模式
    SENSITIVE_PATTERNS = [
        r'^api[_-]?key$',
        r'^password$',
        r'^secret$',
        r'^token$',  # 只匹配"token"，不匹配"tokens"或"xxx_tokens"
        r'^authorization$',
        r'^auth$',
        r'^credential$',
        r'^private[_-]?key$',
    ]
    
    # 敏感值模式（如API密钥格式）
    SENSITIVE_VALUE_PATTERNS = [
        r'sk-[a-zA-Z0-9]{32,}',  # OpenAI风格密钥
        r'Bearer\s+[a-zA-Z0-9\-._~+/]+=*',  # Bearer token
        r'[a-zA-Z0-9]{32,}',  # 长字符串可能是密钥
    ]
    
    MASK_STRING = "***REDACTED***"
    
    @classmethod
    def mask_sensitive_data(cls, data: Any) -> Any:
        """
        递归地遮蔽敏感数据
        
        Args:
            data: 要处理的数据（可以是字典、列表、字符串等）
            
        Returns:
            处理后的数据
        """
        if isinstance(data, dict):
            return {
                key: cls.MASK_STRING if cls._is_sensitive_key(key) else cls.mask_sensitive_data(value)
                for key, value in data.items()
            }
        elif isinstance(data, list):
            return [cls.mask_sensitive_data(item) for item in data]
        elif isinstance(data, str):
            return cls._mask_sensitive_string(data)
        else:
            return data
    
    @classmethod
    def _is_sensitive_key(cls, key: str) -> bool:
        """检查键名是否为敏感字段"""
        key_lower = key.lower()
        # 使用精确匹配而不是包含匹配
        return any(re.match(pattern, key_lower, re.IGNORECASE) for pattern in cls.SENSITIVE_PATTERNS)
    
    @classmethod
    def _mask_sensitive_string(cls, value: str) -> str:
        """遮蔽字符串中的敏感值"""
        if not value or len(value) < 10:
            return value
        
        # 检查是否匹配敏感值模式
        for pattern in cls.SENSITIVE_VALUE_PATTERNS:
            if re.search(pattern, value):
                return cls.MASK_STRING
        
        return value


class JSONFormatter(logging.Formatter):
    """JSON格式日志格式化器"""
    
    def __init__(self, include_extra: bool = True):
        """
        初始化JSON格式化器
        
        Args:
            include_extra: 是否包含额外字段
        """
        super().__init__()
        self.include_extra = include_extra
    
    def format(self, record: logging.LogRecord) -> str:
        """
        格式化日志记录为JSON字符串
        
        Args:
            record: 日志记录对象
            
        Returns:
            JSON格式的日志字符串
        """
        # 基础日志信息
        log_entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }
        
        # 添加异常信息
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)
        
        # 添加额外字段
        if self.include_extra:
            # 请求相关信息
            if hasattr(record, 'request_id'):
                log_entry['request_id'] = record.request_id
            
            if hasattr(record, 'model'):
                log_entry['model'] = record.model
            
            if hasattr(record, 'response_time'):
                log_entry['response_time'] = record.response_time
            
            if hasattr(record, 'status_code'):
                log_entry['status_code'] = record.status_code
            
            if hasattr(record, 'path'):
                log_entry['path'] = record.path
            
            if hasattr(record, 'method'):
                log_entry['method'] = record.method
            
            if hasattr(record, 'user_id'):
                log_entry['user_id'] = record.user_id
            
            if hasattr(record, 'ip_address'):
                log_entry['ip_address'] = record.ip_address
            
            # Token使用统计
            if hasattr(record, 'prompt_tokens'):
                log_entry['prompt_tokens'] = record.prompt_tokens
            
            if hasattr(record, 'completion_tokens'):
                log_entry['completion_tokens'] = record.completion_tokens
            
            if hasattr(record, 'total_tokens'):
                log_entry['total_tokens'] = record.total_tokens
            
            # 缓存信息
            if hasattr(record, 'cache_hit'):
                log_entry['cache_hit'] = record.cache_hit
            
            # 错误信息
            if hasattr(record, 'error_type'):
                log_entry['error_type'] = record.error_type
            
            if hasattr(record, 'error_code'):
                log_entry['error_code'] = record.error_code
        
        # 过滤敏感信息
        log_entry = SensitiveDataFilter.mask_sensitive_data(log_entry)
        
        return json.dumps(log_entry, ensure_ascii=False)


def parse_size_string(size_str: str) -> int:
    """
    解析大小字符串（如 "10MB"）为字节数
    
    Args:
        size_str: 大小字符串
        
    Returns:
        字节数
    """
    size_str = size_str.upper().strip()
    
    units = {
        'B': 1,
        'KB': 1024,
        'MB': 1024 * 1024,
        'GB': 1024 * 1024 * 1024,
    }
    
    for unit, multiplier in units.items():
        if size_str.endswith(unit):
            try:
                number = float(size_str[:-len(unit)])
                return int(number * multiplier)
            except ValueError:
                pass
    
    # 如果没有单位，假设是字节
    try:
        return int(size_str)
    except ValueError:
        return 10 * 1024 * 1024  # 默认10MB


def setup_logger(
    name: str = "modelapi",
    log_level: str = "INFO",
    log_file: Optional[str] = None,
    max_bytes: int = 10 * 1024 * 1024,
    backup_count: int = 5,
    console_output: bool = True,
    json_format: bool = True
) -> logging.Logger:
    """
    设置并配置日志记录器
    
    Args:
        name: 日志记录器名称
        log_level: 日志级别
        log_file: 日志文件路径
        max_bytes: 单个日志文件最大字节数
        backup_count: 保留的备份文件数量
        console_output: 是否输出到控制台
        json_format: 是否使用JSON格式
        
    Returns:
        配置好的日志记录器
    """
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, log_level.upper()))
    
    # 清除现有处理器
    logger.handlers.clear()
    
    # 选择格式化器
    if json_format:
        formatter = JSONFormatter()
    else:
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
    
    # 控制台处理器
    if console_output:
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
    
    # 文件处理器
    if log_file:
        # 确保日志目录存在
        log_dir = os.path.dirname(log_file)
        if log_dir:
            os.makedirs(log_dir, exist_ok=True)
        
        file_handler = RotatingFileHandler(
            log_file,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding='utf-8'
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    
    return logger


def get_logger(name: str = "modelapi") -> logging.Logger:
    """
    获取日志记录器
    
    Args:
        name: 日志记录器名称
        
    Returns:
        日志记录器
    """
    return logging.getLogger(name)


# 日志辅助函数
def log_request_start(
    logger: logging.Logger,
    request_id: str,
    method: str,
    path: str,
    **kwargs
):
    """
    记录请求开始
    
    Args:
        logger: 日志记录器
        request_id: 请求ID
        method: HTTP方法
        path: 请求路径
        **kwargs: 其他额外信息
    """
    logger.info(
        "请求开始",
        extra={
            "request_id": request_id,
            "method": method,
            "path": path,
            **kwargs
        }
    )


def log_request_end(
    logger: logging.Logger,
    request_id: str,
    status_code: int,
    response_time: float,
    **kwargs
):
    """
    记录请求结束
    
    Args:
        logger: 日志记录器
        request_id: 请求ID
        status_code: HTTP状态码
        response_time: 响应时间（秒）
        **kwargs: 其他额外信息
    """
    logger.info(
        "请求完成",
        extra={
            "request_id": request_id,
            "status_code": status_code,
            "response_time": response_time,
            **kwargs
        }
    )


def log_llm_call(
    logger: logging.Logger,
    request_id: str,
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    total_tokens: int,
    response_time: float,
    cache_hit: bool = False,
    **kwargs
):
    """
    记录LLM调用
    
    Args:
        logger: 日志记录器
        request_id: 请求ID
        model: 模型名称
        prompt_tokens: 提示词token数
        completion_tokens: 完成token数
        total_tokens: 总token数
        response_time: 响应时间（秒）
        cache_hit: 是否命中缓存
        **kwargs: 其他额外信息
    """
    logger.info(
        "LLM调用完成",
        extra={
            "request_id": request_id,
            "model": model,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
            "response_time": response_time,
            "cache_hit": cache_hit,
            **kwargs
        }
    )


def log_error(
    logger: logging.Logger,
    request_id: str,
    error_type: str,
    error_message: str,
    error_code: Optional[str] = None,
    **kwargs
):
    """
    记录错误
    
    Args:
        logger: 日志记录器
        request_id: 请求ID
        error_type: 错误类型
        error_message: 错误消息
        error_code: 错误代码
        **kwargs: 其他额外信息
    """
    extra = {
        "request_id": request_id,
        "error_type": error_type,
        **kwargs
    }
    
    if error_code:
        extra["error_code"] = error_code
    
    logger.error(
        error_message,
        extra=extra
    )
