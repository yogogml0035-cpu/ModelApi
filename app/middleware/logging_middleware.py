"""
日志中间件
提供请求ID追踪和性能日志记录
"""
import time
import uuid
from typing import Callable
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from app.utils.logger import get_logger, log_request_start, log_request_end


class LoggingMiddleware(BaseHTTPMiddleware):
    """日志记录中间件"""
    
    def __init__(self, app: ASGIApp):
        """
        初始化日志中间件
        
        Args:
            app: ASGI应用
        """
        super().__init__(app)
        self.logger = get_logger("modelapi")
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        处理请求并记录日志
        
        Args:
            request: 请求对象
            call_next: 下一个处理器
            
        Returns:
            响应对象
        """
        # 生成请求ID
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        
        # 获取客户端IP
        client_ip = request.client.host if request.client else "unknown"
        
        # 记录请求开始
        start_time = time.time()
        
        log_request_start(
            self.logger,
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            ip_address=client_ip,
            user_agent=request.headers.get("user-agent", "unknown")
        )
        
        # 处理请求
        try:
            response = await call_next(request)
            
            # 计算响应时间
            response_time = time.time() - start_time
            
            # 记录请求结束
            log_request_end(
                self.logger,
                request_id=request_id,
                status_code=response.status_code,
                response_time=response_time,
                path=request.url.path,
                method=request.method
            )
            
            # 添加请求ID到响应头
            response.headers["X-Request-ID"] = request_id
            
            return response
            
        except Exception as e:
            # 计算响应时间
            response_time = time.time() - start_time
            
            # 记录错误
            self.logger.error(
                "请求处理失败",
                extra={
                    "request_id": request_id,
                    "error_type": type(e).__name__,
                    "error": str(e),
                    "path": request.url.path,
                    "method": request.method,
                    "response_time": response_time
                }
            )
            
            # 重新抛出异常，让全局异常处理器处理
            raise
