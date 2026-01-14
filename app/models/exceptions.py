"""
自定义异常类
定义系统中使用的各种异常类型
"""
from typing import Optional, Dict, Any


class ModelApiException(Exception):
    """ModelApi基础异常类"""
    
    def __init__(
        self,
        message: str,
        error_code: str,
        status_code: int = 500,
        details: Optional[Dict[str, Any]] = None
    ):
        """
        初始化异常
        
        Args:
            message: 错误消息
            error_code: 错误代码
            status_code: HTTP状态码
            details: 额外的错误详情
        """
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.status_code = status_code
        self.details = details or {}


class ValidationException(ModelApiException):
    """请求验证异常"""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code="VALIDATION_ERROR",
            status_code=422,
            details=details
        )


class RateLimitException(ModelApiException):
    """限流异常"""
    
    def __init__(self, message: str = "请求过于频繁，请稍后再试", retry_after: int = 60):
        super().__init__(
            message=message,
            error_code="RATE_LIMIT_EXCEEDED",
            status_code=429,
            details={"retry_after": retry_after}
        )
        self.retry_after = retry_after


class AuthenticationException(ModelApiException):
    """认证异常"""
    
    def __init__(self, message: str = "认证失败"):
        super().__init__(
            message=message,
            error_code="AUTHENTICATION_ERROR",
            status_code=401
        )


class ModelProviderException(ModelApiException):
    """模型提供商异常"""
    
    def __init__(self, message: str, provider: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code="MODEL_PROVIDER_ERROR",
            status_code=502,
            details={**(details or {}), "provider": provider}
        )
        self.provider = provider


class CircuitBreakerException(ModelApiException):
    """熔断器异常"""
    
    def __init__(self, message: str = "服务暂时不可用", provider: str = ""):
        super().__init__(
            message=message,
            error_code="SERVICE_UNAVAILABLE",
            status_code=503,
            details={"provider": provider} if provider else {}
        )


class TimeoutException(ModelApiException):
    """超时异常"""
    
    def __init__(self, message: str = "请求超时"):
        super().__init__(
            message=message,
            error_code="TIMEOUT_ERROR",
            status_code=504
        )


class CacheException(ModelApiException):
    """缓存异常"""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code="CACHE_ERROR",
            status_code=500,
            details=details
        )


class ConfigurationException(ModelApiException):
    """配置异常"""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            error_code="CONFIGURATION_ERROR",
            status_code=500,
            details=details
        )
