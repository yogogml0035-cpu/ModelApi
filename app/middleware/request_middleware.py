"""
请求处理中间件
提供请求ID生成、限流检查等功能
"""
import uuid
from typing import Callable
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp
from fastapi.responses import JSONResponse

from app.utils.logger import get_logger


class RequestIDMiddleware(BaseHTTPMiddleware):
    """请求ID生成中间件"""
    
    def __init__(self, app: ASGIApp):
        """
        初始化请求ID中间件
        
        Args:
            app: ASGI应用
        """
        super().__init__(app)
        self.logger = get_logger("modelapi")
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        为每个请求生成唯一ID
        
        Args:
            request: 请求对象
            call_next: 下一个处理器
            
        Returns:
            响应对象
        """
        # 从请求头获取或生成新的请求ID
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        
        # 存储到请求状态
        request.state.request_id = request_id
        
        # 处理请求
        response = await call_next(request)
        
        # 添加请求ID到响应头
        response.headers["X-Request-ID"] = request_id
        
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """限流检查中间件"""
    
    def __init__(self, app: ASGIApp):
        """
        初始化限流中间件
        
        Args:
            app: ASGI应用
        """
        super().__init__(app)
        self.logger = get_logger("modelapi")
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        检查请求是否超过限流阈值
        
        Args:
            request: 请求对象
            call_next: 下一个处理器
            
        Returns:
            响应对象
        """
        # 跳过健康检查和监控端点的限流
        if request.url.path in ["/health", "/metrics", "/"]:
            return await call_next(request)
        
        # 获取限流服务
        rate_limiter = getattr(request.app.state, 'rate_limiter', None)
        if not rate_limiter:
            # 如果限流服务不可用，直接放行
            return await call_next(request)
        
        # 获取客户端标识（IP地址或API Key）
        client_ip = request.client.host if request.client else "unknown"
        api_key = request.headers.get("X-API-Key", "")
        client_id = api_key if api_key else client_ip
        
        # 构建限流键
        global_key = "rate_limit:global"
        user_key = f"rate_limit:user:{client_id}"
        
        try:
            # 检查全局限流
            from app.config import get_settings
            settings = get_settings()
            
            global_result = await rate_limiter.check_rate_limit(
                key=global_key,
                limit=settings.global_rate_limit,
                window=60  # 1分钟窗口
            )
            
            if not global_result.allowed:
                request_id = getattr(request.state, 'request_id', str(uuid.uuid4()))
                self.logger.warning(
                    "全局限流触发",
                    extra={
                        "request_id": request_id,
                        "client_id": client_id,
                        "path": request.url.path
                    }
                )
                
                return JSONResponse(
                    status_code=429,
                    content={
                        "success": False,
                        "message": "请求过于频繁，请稍后再试",
                        "error_code": "RATE_LIMIT_EXCEEDED",
                        "retry_after": global_result.retry_after,
                        "request_id": request_id
                    },
                    headers={
                        "X-RateLimit-Limit": str(settings.global_rate_limit),
                        "X-RateLimit-Remaining": str(global_result.remaining),
                        "X-RateLimit-Reset": str(global_result.reset_at),
                        "Retry-After": str(global_result.retry_after)
                    }
                )
            
            # 检查用户级限流
            user_result = await rate_limiter.check_rate_limit(
                key=user_key,
                limit=settings.user_rate_limit,
                window=60  # 1分钟窗口
            )
            
            if not user_result.allowed:
                request_id = getattr(request.state, 'request_id', str(uuid.uuid4()))
                self.logger.warning(
                    "用户限流触发",
                    extra={
                        "request_id": request_id,
                        "client_id": client_id,
                        "path": request.url.path
                    }
                )
                
                return JSONResponse(
                    status_code=429,
                    content={
                        "success": False,
                        "message": "您的请求过于频繁，请稍后再试",
                        "error_code": "USER_RATE_LIMIT_EXCEEDED",
                        "retry_after": user_result.retry_after,
                        "request_id": request_id
                    },
                    headers={
                        "X-RateLimit-Limit": str(settings.user_rate_limit),
                        "X-RateLimit-Remaining": str(user_result.remaining),
                        "X-RateLimit-Reset": str(user_result.reset_at),
                        "Retry-After": str(user_result.retry_after)
                    }
                )
            
            # 增加使用计数
            await rate_limiter.increment_usage(global_key, 60)
            await rate_limiter.increment_usage(user_key, 60)
            
            # 处理请求
            response = await call_next(request)
            
            # 添加限流信息到响应头
            response.headers["X-RateLimit-Limit"] = str(settings.user_rate_limit)
            response.headers["X-RateLimit-Remaining"] = str(user_result.remaining - 1)
            response.headers["X-RateLimit-Reset"] = str(user_result.reset_at)
            
            return response
            
        except Exception as e:
            # 限流检查失败时记录错误并优雅降级（允许请求通过）
            request_id = getattr(request.state, 'request_id', str(uuid.uuid4()))
            self.logger.warning(
                "限流检查失败，允许请求通过",
                extra={
                    "error": str(e),
                    "error_type": type(e).__name__,
                    "client_id": client_id,
                    "path": request.url.path,
                    "request_id": request_id
                }
            )
            # 限流服务异常时，优雅降级：允许请求通过
            try:
                return await call_next(request)
            except Exception as inner_e:
                # 如果连 call_next 都失败了，返回错误响应
                self.logger.error(
                    "请求处理失败",
                    extra={
                        "error": str(inner_e),
                        "error_type": type(inner_e).__name__,
                        "request_id": request_id
                    }
                )
                return JSONResponse(
                    status_code=500,
                    content={
                        "success": False,
                        "message": "服务器内部错误",
                        "error_code": "INTERNAL_ERROR",
                        "request_id": request_id
                    }
                )
