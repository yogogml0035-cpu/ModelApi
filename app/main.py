"""
ModelApi 主应用入口
基于 FastAPI 的大模型接口服务中转站
"""
import logging
import sys
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
import redis.asyncio as aioredis

from app.config import get_settings, load_config_with_validation
from app.models.enums import ModelProvider
from app.services.connection_pool import ConnectionPoolManager
from app.services.circuit_breaker import CircuitBreaker
from app.services.cache_service import CacheService
from app.services.rate_limiter import RateLimiter
from app.services.llm_service import LLMService
from app.api import llm_routes, system_routes
from app.utils.logger import setup_logger, parse_size_string

# 在应用启动前验证配置
print("=" * 60)
print("ModelApi 大模型接口服务")
print("=" * 60)

if not load_config_with_validation():
    print("\n应用启动失败，请检查配置后重试")
    sys.exit(1)

print("=" * 60)

# 初始化日志系统
settings = get_settings()
logger = setup_logger(
    name="modelapi",
    log_level=settings.log_level.value,
    log_file=settings.log_file_path,
    max_bytes=parse_size_string(settings.log_max_size),
    backup_count=settings.log_backup_count,
    console_output=True,
    json_format=True
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用生命周期管理
    
    启动时初始化所有服务组件
    关闭时清理资源
    """
    settings = get_settings()
    
    logger.info("开始初始化服务组件...")
    
    # 初始化Redis客户端
    redis_client = aioredis.from_url(
        settings.redis_url,
        encoding="utf-8",
        decode_responses=True
    )
    
    try:
        await redis_client.ping()
        logger.info("Redis连接成功")
    except Exception as e:
        logger.error(f"Redis连接失败: {e}")
        raise
    
    # 初始化连接池管理器
    connection_pool = ConnectionPoolManager()
    logger.info("连接池管理器初始化完成")
    
    # 初始化熔断器（每个提供商一个）
    circuit_breakers = {
        ModelProvider.DOUBAO.value: CircuitBreaker(
            failure_threshold=settings.circuit_failure_threshold,
            recovery_timeout=settings.circuit_recovery_timeout
        ),
        ModelProvider.QWEN.value: CircuitBreaker(
            failure_threshold=settings.circuit_failure_threshold,
            recovery_timeout=settings.circuit_recovery_timeout
        ),
        ModelProvider.DEEPSEEK.value: CircuitBreaker(
            failure_threshold=settings.circuit_failure_threshold,
            recovery_timeout=settings.circuit_recovery_timeout
        )
    }
    logger.info("熔断器初始化完成")
    
    # 初始化缓存服务
    cache_service = CacheService(redis_client) if settings.cache_enabled else None
    if cache_service:
        logger.info("缓存服务初始化完成")
    
    # 初始化限流服务
    rate_limiter = RateLimiter(redis_client)
    logger.info("限流服务初始化完成")
    
    # 初始化LLM服务
    llm_service = LLMService(
        connection_pool=connection_pool,
        circuit_breakers=circuit_breakers,
        cache_service=cache_service
    )
    logger.info("LLM服务初始化完成")
    
    # 将服务实例存储到应用状态
    app.state.redis_client = redis_client
    app.state.connection_pool = connection_pool
    app.state.circuit_breakers = circuit_breakers
    app.state.cache_service = cache_service
    app.state.rate_limiter = rate_limiter
    app.state.llm_service = llm_service
    
    logger.info("ModelApi服务启动完成")
    
    yield
    
    # 清理资源
    logger.info("开始清理资源...")
    
    await connection_pool.close_all()
    logger.info("连接池已关闭")
    
    await redis_client.close()
    logger.info("Redis连接已关闭")
    
    logger.info("ModelApi服务已停止")


def create_app() -> FastAPI:
    """创建 FastAPI 应用实例"""
    settings = get_settings()
    
    app = FastAPI(
        title="ModelApi 大模型接口服务",
        description="统一的大模型API接口服务中转站",
        version="1.0.0",
        debug=settings.debug,
        lifespan=lifespan
    )
    
    # 配置CORS
    from app.middleware import configure_cors
    configure_cors(app)
    
    # 添加中间件（按照执行顺序添加）
    from app.middleware import (
        SecurityHeadersMiddleware,
        RequestIDMiddleware,
        # RateLimitMiddleware,  # 暂时禁用，与新版Starlette有兼容性问题
        LoggingMiddleware
    )
    
    # 安全头中间件（最外层）
    app.add_middleware(SecurityHeadersMiddleware)
    
    # 请求ID中间件
    app.add_middleware(RequestIDMiddleware)
    
    # 限流中间件 - 暂时禁用
    # app.add_middleware(RateLimitMiddleware)
    
    # 日志中间件（最内层，最后执行）
    app.add_middleware(LoggingMiddleware)
    
    # 注册路由
    app.include_router(llm_routes.router)
    app.include_router(system_routes.router)
    
    # 注册异常处理器
    from app.middleware.exception_handlers import register_exception_handlers
    register_exception_handlers(app)
    
    return app


# 创建应用实例
app = create_app()


@app.get("/")
async def root():
    """根路径"""
    from app.config import get_config_summary
    config_summary = get_config_summary()
    
    return {
        "message": "ModelApi 大模型接口服务正在运行",
        "version": "1.0.0",
        "status": "healthy",
        "environment": config_summary.get("environment", "unknown"),
        "providers": list(config_summary.get("providers", {}).keys())
    }


@app.get("/api/v1/status")
async def get_status(request: Request):
    """
    获取系统状态信息
    包括配置摘要、运行时信息等
    """
    from app.config import get_config_summary
    import psutil
    import platform
    
    config_summary = get_config_summary()
    
    # 获取系统信息
    try:
        cpu_percent = psutil.cpu_percent(interval=0.1)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        
        system_info = {
            "platform": platform.system(),
            "python_version": platform.python_version(),
            "cpu_percent": cpu_percent,
            "memory_percent": memory.percent,
            "disk_percent": disk.percent
        }
    except Exception:
        system_info = {
            "platform": platform.system(),
            "python_version": platform.python_version()
        }
    
    # 获取熔断器状态
    circuit_breakers = request.app.state.circuit_breakers
    circuit_status = {}
    for provider, cb in circuit_breakers.items():
        circuit_status[provider] = {
            "state": cb.state.value,
            "failure_count": cb.failure_count,
            "last_failure_time": cb.last_failure_time.isoformat() if cb.last_failure_time else None
        }
    
    return {
        "success": True,
        "data": {
            "version": "1.0.0",
            "config": config_summary,
            "system": system_info,
            "circuit_breakers": circuit_status,
            "cache_enabled": request.app.state.cache_service is not None
        },
        "message": "系统状态获取成功"
    }


if __name__ == "__main__":
    import uvicorn
    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug
    )