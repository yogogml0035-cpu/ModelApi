"""
全局异常处理器
提供标准化的错误响应格式和错误处理策略
"""
import uuid
from datetime import datetime
from typing import Union
from fastapi import Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.models.exceptions import (
    ModelApiException,
    ValidationException,
    RateLimitException,
    AuthenticationException,
    ModelProviderException,
    CircuitBreakerException,
    TimeoutException,
    CacheException,
    ConfigurationException
)
from app.utils.logger import get_logger


logger = get_logger("modelapi")


def create_error_response(
    request_id: str,
    message: str,
    error_code: str,
    status_code: int,
    details: dict = None
) -> dict:
    """
    创建标准化的错误响应
    
    Args:
        request_id: 请求ID
        message: 错误消息
        error_code: 错误代码
        status_code: HTTP状态码
        details: 额外的错误详情
        
    Returns:
        标准化的错误响应字典
    """
    return {
        "success": False,
        "message": message,
        "error_code": error_code,
        "details": details,
        "request_id": request_id,
        "timestamp": datetime.utcnow().isoformat()
    }


async def modelapi_exception_handler(request: Request, exc: ModelApiException) -> JSONResponse:
    """
    处理ModelApi自定义异常
    
    Args:
        request: 请求对象
        exc: ModelApi异常
        
    Returns:
        JSON响应
    """
    request_id = getattr(request.state, 'request_id', str(uuid.uuid4()))
    
    # 记录错误日志（不包含敏感信息）
    logger.error(
        f"ModelApi异常: {exc.error_code} - {exc.message}",
        extra={
            "request_id": request_id,
            "error_code": exc.error_code,
            "error_msg": exc.message,
            "status_code": exc.status_code,
            "path": request.url.path,
            "method": request.method
        }
    )
    
    # 创建响应
    response_content = create_error_response(
        request_id=request_id,
        message=exc.message,
        error_code=exc.error_code,
        status_code=exc.status_code,
        details=exc.details
    )
    
    # 特殊处理限流异常，添加Retry-After头
    headers = {}
    if isinstance(exc, RateLimitException):
        headers["Retry-After"] = str(exc.retry_after)
    
    return JSONResponse(
        status_code=exc.status_code,
        content=response_content,
        headers=headers
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """
    处理请求验证错误
    
    Args:
        request: 请求对象
        exc: 验证错误
        
    Returns:
        JSON响应
    """
    request_id = getattr(request.state, 'request_id', str(uuid.uuid4()))
    
    # 记录验证错误
    logger.warning(
        "请求验证失败",
        extra={
            "request_id": request_id,
            "errors": exc.errors(),
            "path": request.url.path,
            "method": request.method
        }
    )
    
    # 格式化验证错误
    formatted_errors = []
    for error in exc.errors():
        formatted_errors.append({
            "field": ".".join(str(loc) for loc in error["loc"]),
            "message": error["msg"],
            "type": error["type"]
        })
    
    response_content = create_error_response(
        request_id=request_id,
        message="请求参数验证失败",
        error_code="VALIDATION_ERROR",
        status_code=422,
        details={"errors": formatted_errors}
    )
    
    return JSONResponse(
        status_code=422,
        content=response_content
    )


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """
    处理HTTP异常
    
    Args:
        request: 请求对象
        exc: HTTP异常
        
    Returns:
        JSON响应
    """
    request_id = getattr(request.state, 'request_id', str(uuid.uuid4()))
    
    # 记录HTTP错误
    logger.warning(
        f"HTTP异常: {exc.status_code}",
        extra={
            "request_id": request_id,
            "status_code": exc.status_code,
            "detail": exc.detail,
            "path": request.url.path,
            "method": request.method
        }
    )
    
    # 根据状态码确定错误代码
    error_code_map = {
        400: "BAD_REQUEST",
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        405: "METHOD_NOT_ALLOWED",
        500: "INTERNAL_ERROR"
    }
    
    error_code = error_code_map.get(exc.status_code, "HTTP_ERROR")
    
    response_content = create_error_response(
        request_id=request_id,
        message=exc.detail,
        error_code=error_code,
        status_code=exc.status_code
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content=response_content
    )


async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    全局异常处理器 - 处理所有未捕获的异常
    
    Args:
        request: 请求对象
        exc: 异常
        
    Returns:
        JSON响应
    """
    request_id = getattr(request.state, 'request_id', str(uuid.uuid4()))
    
    # 记录未处理的异常（不包含敏感信息）
    logger.error(
        "未处理的异常",
        extra={
            "request_id": request_id,
            "error_type": type(exc).__name__,
            "error_message": str(exc),
            "path": request.url.path,
            "method": request.method
        },
        exc_info=True  # 包含堆栈跟踪
    )
    
    # 在生产环境中不暴露详细的错误信息
    from app.config import get_settings
    settings = get_settings()
    
    if settings.debug:
        # 开发环境：返回详细错误信息
        message = f"{type(exc).__name__}: {str(exc)}"
        details = {
            "error_type": type(exc).__name__,
            "error_message": str(exc)
        }
    else:
        # 生产环境：返回通用错误信息
        message = "服务器内部错误"
        details = None
    
    response_content = create_error_response(
        request_id=request_id,
        message=message,
        error_code="INTERNAL_ERROR",
        status_code=500,
        details=details
    )
    
    return JSONResponse(
        status_code=500,
        content=response_content
    )


def register_exception_handlers(app):
    """
    注册所有异常处理器
    
    Args:
        app: FastAPI应用实例
    """
    # 注册自定义异常处理器
    app.add_exception_handler(ModelApiException, modelapi_exception_handler)
    
    # 注册验证异常处理器
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    
    # 注册HTTP异常处理器
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    
    # 注册全局异常处理器
    app.add_exception_handler(Exception, global_exception_handler)
