"""
LLM服务
实现大模型调用的核心逻辑
支持多模型提供商、连接池、熔断器和缓存集成
"""
import time
import uuid
import logging
from typing import Optional, Dict, Any, AsyncGenerator
import aiohttp
import redis.asyncio as aioredis

from app.models.enums import ModelProvider, ChunkType
from app.models.requests import ChatRequest
from app.models.responses import (
    ChatResponse, ChatData, TokenUsage, StreamChunk,
    ModelInfo, HealthStatus
)
from app.config import (
    get_settings, get_doubao_config, get_qwen_config, get_deepseek_config
)
from app.services.connection_pool import ConnectionPoolManager
from app.services.circuit_breaker import CircuitBreaker, CircuitBreakerError
from app.services.cache_service import CacheService
from app.utils.logger import get_logger, log_llm_call, log_error

logger = get_logger("modelapi")


class LLMService:
    """
    LLM服务类
    负责处理大模型调用的核心逻辑
    """
    
    def __init__(
        self,
        connection_pool: ConnectionPoolManager,
        circuit_breakers: Dict[str, CircuitBreaker],
        cache_service: Optional[CacheService] = None
    ):
        """
        初始化LLM服务
        
        Args:
            connection_pool: 连接池管理器
            circuit_breakers: 熔断器字典（每个提供商一个）
            cache_service: 缓存服务（可选）
        """
        self.connection_pool = connection_pool
        self.circuit_breakers = circuit_breakers
        self.cache_service = cache_service
        self.settings = get_settings()
        
        # 提供商配置映射
        self.provider_configs = {
            ModelProvider.DOUBAO: get_doubao_config(),
            ModelProvider.QWEN: get_qwen_config(),
            ModelProvider.DEEPSEEK: get_deepseek_config()
        }
    
    async def chat_completion(self, request: ChatRequest) -> ChatResponse:
        """
        非流式聊天完成
        
        Args:
            request: 聊天请求
            
        Returns:
            ChatResponse: 聊天响应
        """
        request_id = str(uuid.uuid4())
        start_time = time.time()
        
        try:
            # 获取提供商配置
            provider = request.model
            # 处理provider可能是字符串或枚举的情况
            if isinstance(provider, str):
                provider = ModelProvider(provider)
            
            provider_config = self.provider_configs.get(provider)
            
            if provider_config is None:
                return ChatResponse(
                    success=False,
                    message=f"不支持的模型提供商: {provider}",
                    error_code="INVALID_PROVIDER",
                    request_id=request_id
                )
            
            # 检查缓存
            if self.cache_service and self.settings.cache_enabled:
                cached = await self.cache_service.get_cached_response(
                    self.cache_service.generate_cache_key(request)
                )
                
                if cached:
                    response_time = time.time() - start_time
                    
                    # 记录缓存命中的LLM调用
                    log_llm_call(
                        logger,
                        request_id=request_id,
                        model=provider.value,
                        prompt_tokens=cached.usage.prompt_tokens,
                        completion_tokens=cached.usage.completion_tokens,
                        total_tokens=cached.usage.total_tokens,
                        response_time=response_time,
                        cache_hit=True
                    )
                    
                    return ChatResponse(
                        success=True,
                        data=ChatData(
                            content=cached.content,
                            model=provider_config.model,
                            usage=cached.usage,
                            response_time=response_time,
                            from_cache=True
                        ),
                        message="请求成功（来自缓存）",
                        request_id=request_id
                    )
            
            # 通过熔断器调用模型
            breaker = self.circuit_breakers.get(provider.value)
            if breaker is None:
                return ChatResponse(
                    success=False,
                    message=f"熔断器未初始化: {provider.value}",
                    error_code="BREAKER_NOT_FOUND",
                    request_id=request_id
                )
            
            try:
                # 调用模型API
                content, usage = await breaker.call(
                    self._call_model_api,
                    provider,
                    provider_config,
                    request
                )
                
                response_time = time.time() - start_time
                
                # 记录LLM调用
                log_llm_call(
                    logger,
                    request_id=request_id,
                    model=provider.value,
                    prompt_tokens=usage.prompt_tokens,
                    completion_tokens=usage.completion_tokens,
                    total_tokens=usage.total_tokens,
                    response_time=response_time,
                    cache_hit=False
                )
                
                # 缓存响应
                if self.cache_service and self.settings.cache_enabled:
                    await self.cache_service.cache_response(
                        self.cache_service.generate_cache_key(request),
                        content,
                        provider_config.model,
                        usage
                    )
                
                return ChatResponse(
                    success=True,
                    data=ChatData(
                        content=content,
                        model=provider_config.model,
                        usage=usage,
                        response_time=response_time,
                        from_cache=False
                    ),
                    message="请求成功",
                    request_id=request_id
                )
                
            except CircuitBreakerError as e:
                # 记录熔断器错误
                log_error(
                    logger,
                    request_id=request_id,
                    error_type="CircuitBreakerError",
                    error_message="服务暂时不可用，熔断器已开启",
                    error_code="SERVICE_UNAVAILABLE",
                    model=provider.value
                )
                
                return ChatResponse(
                    success=False,
                    message="服务暂时不可用，请稍后重试",
                    error_code="SERVICE_UNAVAILABLE",
                    request_id=request_id
                )
                
        except Exception as e:
            response_time = time.time() - start_time
            
            # 安全地获取模型值
            model_value = request.model if isinstance(request.model, str) else request.model.value
            
            # 记录错误
            log_error(
                logger,
                request_id=request_id,
                error_type=type(e).__name__,
                error_message=f"请求失败: {str(e)}",
                error_code="INTERNAL_ERROR",
                model=model_value,
                response_time=response_time
            )
            
            return ChatResponse(
                success=False,
                message=f"请求失败: {str(e)}",
                error_code="INTERNAL_ERROR",
                request_id=request_id
            )
    
    async def _call_model_api(
        self,
        provider: ModelProvider,
        provider_config,
        request: ChatRequest
    ) -> tuple[str, TokenUsage]:
        """
        调用模型API
        
        Args:
            provider: 模型提供商
            provider_config: 提供商配置
            request: 聊天请求
            
        Returns:
            tuple[str, TokenUsage]: (响应内容, Token使用统计)
        """
        # 获取会话
        session = await self.connection_pool.get_session(provider.value)
        
        # 构造请求体
        payload = {
            "model": provider_config.model,
            "messages": [
                {
                    "role": "user",
                    "content": request.prompt
                }
            ],
            "temperature": request.temperature,
            "max_tokens": request.max_tokens
        }
        
        # 构造完整URL
        url = f"{provider_config.base_url}/chat/completions"
        
        # 发送请求
        timeout = aiohttp.ClientTimeout(total=request.timeout)
        
        async with session.post(url, json=payload, timeout=timeout) as response:
            if response.status != 200:
                error_text = await response.text()
                raise Exception(
                    f"API调用失败: status={response.status}, error={error_text}"
                )
            
            data = await response.json()
            
            # 解析响应
            content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
            usage_data = data.get("usage", {})
            
            usage = TokenUsage(
                prompt_tokens=usage_data.get("prompt_tokens", 0),
                completion_tokens=usage_data.get("completion_tokens", 0),
                total_tokens=usage_data.get("total_tokens", 0)
            )
            
            return content, usage
    
    async def stream_completion(
        self,
        request: ChatRequest
    ) -> AsyncGenerator[StreamChunk, None]:
        """
        流式聊天完成
        
        Args:
            request: 聊天请求
            
        Yields:
            StreamChunk: 流式响应块
        """
        request_id = str(uuid.uuid4())
        start_time = time.time()
        
        try:
            # 获取提供商配置
            provider = request.model
            # 处理provider可能是字符串或枚举的情况
            if isinstance(provider, str):
                provider = ModelProvider(provider)
            
            provider_config = self.provider_configs.get(provider)
            
            if provider_config is None:
                yield StreamChunk(
                    type=ChunkType.ERROR,
                    content=f"不支持的模型提供商: {provider}",
                    request_id=request_id
                )
                return
            
            # 检查熔断器状态
            breaker = self.circuit_breakers.get(provider.value)
            if breaker is None:
                yield StreamChunk(
                    type=ChunkType.ERROR,
                    content=f"熔断器未初始化: {provider.value}",
                    request_id=request_id
                )
                return
            
            # 检查熔断器是否开启
            if breaker.get_state().value == "open":
                logger.error(
                    "流式请求熔断",
                    extra={
                        "request_id": request_id,
                        "model": provider.value
                    }
                )
                
                yield StreamChunk(
                    type=ChunkType.ERROR,
                    content="服务暂时不可用，请稍后重试",
                    request_id=request_id
                )
                return
            
            try:
                # 直接调用流式API（不通过熔断器，因为它不支持异步生成器）
                async for chunk in self._call_stream_api(
                    provider,
                    provider_config,
                    request,
                    request_id
                ):
                    yield chunk
                
                # 记录成功
                breaker.record_success()
                    
            except Exception as e:
                # 记录失败
                breaker.record_failure()
                
                # 安全地获取模型值
                model_value = request.model if isinstance(request.model, str) else request.model.value
                
                logger.error(
                    "流式请求失败",
                    extra={
                        "request_id": request_id,
                        "model": model_value,
                        "error": str(e)
                    }
                )
                
                yield StreamChunk(
                    type=ChunkType.ERROR,
                    content=f"请求失败: {str(e)}",
                    request_id=request_id
                )
                
        except Exception as e:
            # 安全地获取模型值
            model_value = request.model if isinstance(request.model, str) else request.model.value
            
            logger.error(
                "流式请求失败",
                extra={
                    "request_id": request_id,
                    "model": model_value,
                    "error": str(e)
                }
            )
            
            yield StreamChunk(
                type=ChunkType.ERROR,
                content=f"请求失败: {str(e)}",
                request_id=request_id
            )
    
    async def _call_stream_api(
        self,
        provider: ModelProvider,
        provider_config,
        request: ChatRequest,
        request_id: str
    ) -> AsyncGenerator[StreamChunk, None]:
        """
        调用流式API
        
        Args:
            provider: 模型提供商
            provider_config: 提供商配置
            request: 聊天请求
            request_id: 请求ID
            
        Yields:
            StreamChunk: 流式响应块
        """
        start_time = time.time()
        
        # 获取会话
        session = await self.connection_pool.get_session(provider.value)
        
        # 构造请求体
        payload = {
            "model": provider_config.model,
            "messages": [
                {
                    "role": "user",
                    "content": request.prompt
                }
            ],
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            "stream": True
        }
        
        # 构造完整URL
        url = f"{provider_config.base_url}/chat/completions"
        
        # 发送请求
        timeout = aiohttp.ClientTimeout(total=request.timeout)
        
        total_tokens = 0
        prompt_tokens = 0
        completion_tokens = 0
        
        try:
            async with session.post(url, json=payload, timeout=timeout) as response:
                if response.status != 200:
                    error_text = await response.text()
                    raise Exception(
                        f"API调用失败: status={response.status}, error={error_text}"
                    )
                
                # 读取流式响应
                async for line in response.content:
                    line = line.decode('utf-8').strip()
                    
                    if not line or line == "data: [DONE]":
                        continue
                    
                    if line.startswith("data: "):
                        line = line[6:]  # 移除 "data: " 前缀
                    
                    try:
                        import json
                        data = json.loads(line)
                        
                        # 提取内容
                        choices = data.get("choices", [])
                        if choices:
                            delta = choices[0].get("delta", {})
                            content = delta.get("content", "")
                            
                            if content:
                                yield StreamChunk(
                                    type=ChunkType.CHUNK,
                                    content=content,
                                    request_id=request_id
                                )
                        
                        # 提取usage信息（如果有）
                        usage_data = data.get("usage")
                        if usage_data:
                            prompt_tokens = usage_data.get("prompt_tokens", 0)
                            completion_tokens = usage_data.get("completion_tokens", 0)
                            total_tokens = usage_data.get("total_tokens", 0)
                            
                    except json.JSONDecodeError:
                        continue
                
                # 发送完成信号
                response_time = time.time() - start_time
                
                usage = TokenUsage(
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=total_tokens
                )
                
                yield StreamChunk(
                    type=ChunkType.DONE,
                    usage=usage,
                    response_time=response_time,
                    request_id=request_id
                )
                
                logger.info(
                    "流式请求完成",
                    extra={
                        "request_id": request_id,
                        "model": provider.value,
                        "response_time": response_time,
                        "total_tokens": total_tokens
                    }
                )
                
        except Exception as e:
            logger.error(
                "流式API调用失败",
                extra={
                    "request_id": request_id,
                    "model": provider.value,
                    "error": str(e)
                }
            )
            raise
    
    async def get_available_models(self) -> list[ModelInfo]:
        """
        获取可用模型列表
        
        Returns:
            list[ModelInfo]: 模型信息列表
        """
        models = []
        
        for provider, config in self.provider_configs.items():
            # 检查熔断器状态
            breaker = self.circuit_breakers.get(provider.value)
            is_available = breaker is None or breaker.get_state().value == "closed"
            
            models.append(ModelInfo(
                provider=provider.value,
                model_name=config.model,
                display_name=f"{provider.value.capitalize()} - {config.model}",
                description=f"{provider.value}提供的大模型服务",
                max_tokens=8192,  # 默认值，可以从配置中读取
                is_available=is_available
            ))
        
        return models
    
    async def health_check_model(self, model: str) -> HealthStatus:
        """
        检查特定模型健康状态
        
        Args:
            model: 模型名称（提供商）
            
        Returns:
            HealthStatus: 健康状态
        """
        try:
            # 检查提供商是否存在
            provider = ModelProvider(model)
            
            # 检查熔断器状态
            breaker = self.circuit_breakers.get(provider.value)
            if breaker is None:
                return HealthStatus(
                    service=f"model_{model}",
                    status="unhealthy",
                    details={"error": "熔断器未初始化"}
                )
            
            state = breaker.get_state()
            stats = breaker.get_stats()
            
            if state.value == "closed":
                status = "healthy"
            elif state.value == "half_open":
                status = "degraded"
            else:
                status = "unhealthy"
            
            return HealthStatus(
                service=f"model_{model}",
                status=status,
                details={
                    "circuit_state": state.value,
                    "failure_count": stats["failure_count"],
                    "success_count": stats["success_count"]
                }
            )
            
        except ValueError:
            return HealthStatus(
                service=f"model_{model}",
                status="unhealthy",
                details={"error": f"未知的模型: {model}"}
            )
