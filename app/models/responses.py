"""
响应数据模型
"""
from typing import Optional, Dict, Any, List
from datetime import datetime
from pydantic import BaseModel, Field
from app.models.enums import ChunkType


class TokenUsage(BaseModel):
    """Token使用统计"""
    prompt_tokens: int = Field(..., description="提示词token数")
    completion_tokens: int = Field(..., description="完成token数")
    total_tokens: int = Field(..., description="总token数")


class ChatData(BaseModel):
    """聊天响应数据"""
    content: str = Field(..., description="生成的内容")
    model: str = Field(..., description="使用的模型")
    usage: TokenUsage = Field(..., description="Token使用统计")
    response_time: float = Field(..., description="响应时间（秒）")
    from_cache: bool = Field(False, description="是否来自缓存")


class ChatResponse(BaseModel):
    """聊天完成响应模型"""
    success: bool = Field(..., description="请求是否成功")
    data: Optional[ChatData] = Field(None, description="响应数据")
    message: str = Field(..., description="响应消息")
    error_code: Optional[str] = Field(None, description="错误代码")
    request_id: str = Field(..., description="请求ID")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="响应时间戳")


class StreamChunk(BaseModel):
    """流式响应块"""
    type: ChunkType = Field(..., description="块类型")
    content: Optional[str] = Field(None, description="内容片段")
    usage: Optional[TokenUsage] = Field(None, description="Token使用统计")
    response_time: Optional[float] = Field(None, description="响应时间")
    request_id: str = Field(..., description="请求ID")


class ModelInfo(BaseModel):
    """模型信息"""
    model_config = {"protected_namespaces": ()}  # 允许model_开头的字段
    
    provider: str = Field(..., description="提供商")
    model_name: str = Field(..., description="模型名称")
    display_name: str = Field(..., description="显示名称")
    description: Optional[str] = Field(None, description="模型描述")
    max_tokens: int = Field(..., description="最大token数")
    is_available: bool = Field(True, description="是否可用")


class ModelsResponse(BaseModel):
    """模型列表响应"""
    success: bool = Field(..., description="请求是否成功")
    data: List[ModelInfo] = Field(..., description="模型列表")
    message: str = Field(..., description="响应消息")
    request_id: str = Field(..., description="请求ID")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="响应时间戳")


class HealthStatus(BaseModel):
    """健康状态"""
    service: str = Field(..., description="服务名称")
    status: str = Field(..., description="状态：healthy/unhealthy/degraded")
    details: Optional[Dict[str, Any]] = Field(None, description="详细信息")
    last_check: datetime = Field(default_factory=datetime.utcnow, description="最后检查时间")


class HealthResponse(BaseModel):
    """健康检查响应"""
    success: bool = Field(..., description="整体健康状态")
    data: List[HealthStatus] = Field(..., description="各服务健康状态")
    message: str = Field(..., description="响应消息")
    request_id: str = Field(..., description="请求ID")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="响应时间戳")


class ErrorResponse(BaseModel):
    """错误响应模型"""
    success: bool = Field(False, description="请求是否成功")
    message: str = Field(..., description="错误消息")
    error_code: str = Field(..., description="错误代码")
    details: Optional[Dict[str, Any]] = Field(None, description="错误详情")
    request_id: str = Field(..., description="请求ID")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="错误时间戳")


class RateLimitResult(BaseModel):
    """限流检查结果"""
    allowed: bool = Field(..., description="是否允许请求")
    remaining: int = Field(..., description="剩余请求数")
    reset_time: datetime = Field(..., description="重置时间")
    retry_after: Optional[int] = Field(None, description="重试等待时间（秒）")


class CachedResponse(BaseModel):
    """缓存响应"""
    content: str = Field(..., description="缓存内容")
    model: str = Field(..., description="模型名称")
    usage: TokenUsage = Field(..., description="Token使用统计")
    cached_at: datetime = Field(..., description="缓存时间")
    expires_at: datetime = Field(..., description="过期时间")