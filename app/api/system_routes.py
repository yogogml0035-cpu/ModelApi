"""
系统API路由
处理健康检查、模型列表等系统级请求
"""
import uuid
import logging
from datetime import datetime
from fastapi import APIRouter, Request, Depends
import redis.asyncio as aioredis

from app.models.responses import (
    HealthResponse, HealthStatus, ModelsResponse, ModelInfo
)
from app.services.llm_service import LLMService

logger = logging.getLogger("modelapi")

router = APIRouter(tags=["System"])


def get_llm_service(request: Request) -> LLMService:
    """
    依赖注入：获取LLM服务实例
    
    Args:
        request: FastAPI请求对象
        
    Returns:
        LLMService: LLM服务实例
    """
    return request.app.state.llm_service


def get_redis_client(request: Request) -> aioredis.Redis:
    """
    依赖注入：获取Redis客户端
    
    Args:
        request: FastAPI请求对象
        
    Returns:
        aioredis.Redis: Redis客户端
    """
    return request.app.state.redis_client


@router.get("/health", response_model=HealthResponse)
async def health_check(
    request: Request,
    llm_service: LLMService = Depends(get_llm_service),
    redis_client: aioredis.Redis = Depends(get_redis_client)
) -> HealthResponse:
    """
    健康检查接口
    
    检查系统各组件的健康状态：
    - API服务本身
    - Redis连接
    - 各模型提供商状态
    
    Args:
        request: FastAPI请求对象
        llm_service: LLM服务实例
        redis_client: Redis客户端
        
    Returns:
        HealthResponse: 健康检查响应
    """
    request_id = str(uuid.uuid4())
    health_statuses = []
    overall_healthy = True
    
    # 检查API服务
    health_statuses.append(HealthStatus(
        service="api",
        status="healthy",
        details={"message": "API服务运行正常"}
    ))
    
    # 检查Redis连接
    try:
        await redis_client.ping()
        health_statuses.append(HealthStatus(
            service="redis",
            status="healthy",
            details={"message": "Redis连接正常"}
        ))
    except Exception as e:
        overall_healthy = False
        health_statuses.append(HealthStatus(
            service="redis",
            status="unhealthy",
            details={"error": str(e)}
        ))
        
        logger.error(
            "Redis健康检查失败",
            extra={
                "request_id": request_id,
                "error": str(e)
            }
        )
    
    # 检查各模型提供商
    models = ["doubao", "qwen", "deepseek"]
    for model in models:
        try:
            model_health = await llm_service.health_check_model(model)
            health_statuses.append(model_health)
            
            if model_health.status == "unhealthy":
                overall_healthy = False
                
        except Exception as e:
            overall_healthy = False
            health_statuses.append(HealthStatus(
                service=f"model_{model}",
                status="unhealthy",
                details={"error": str(e)}
            ))
            
            logger.error(
                "模型健康检查失败",
                extra={
                    "request_id": request_id,
                    "model": model,
                    "error": str(e)
                }
            )
    
    logger.info(
        "健康检查完成",
        extra={
            "request_id": request_id,
            "overall_healthy": overall_healthy,
            "checked_services": len(health_statuses)
        }
    )
    
    return HealthResponse(
        success=overall_healthy,
        data=health_statuses,
        message="健康检查完成" if overall_healthy else "部分服务不健康",
        request_id=request_id
    )


@router.get("/api/v1/models", response_model=ModelsResponse)
async def list_models(
    request: Request,
    llm_service: LLMService = Depends(get_llm_service)
) -> ModelsResponse:
    """
    获取支持的模型列表接口
    
    返回所有配置的模型提供商及其可用性状态
    
    Args:
        request: FastAPI请求对象
        llm_service: LLM服务实例
        
    Returns:
        ModelsResponse: 模型列表响应
    """
    request_id = str(uuid.uuid4())
    
    try:
        models = await llm_service.get_available_models()
        
        logger.info(
            "获取模型列表",
            extra={
                "request_id": request_id,
                "model_count": len(models)
            }
        )
        
        return ModelsResponse(
            success=True,
            data=models,
            message=f"成功获取{len(models)}个模型",
            request_id=request_id
        )
        
    except Exception as e:
        logger.error(
            "获取模型列表失败",
            extra={
                "request_id": request_id,
                "error": str(e)
            }
        )
        
        return ModelsResponse(
            success=False,
            data=[],
            message=f"获取模型列表失败: {str(e)}",
            request_id=request_id
        )
