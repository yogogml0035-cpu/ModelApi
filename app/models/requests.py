"""
请求数据模型
"""
from typing import Optional
from pydantic import BaseModel, Field
from app.models.enums import ModelProvider


class ChatRequest(BaseModel):
    """聊天完成请求模型"""
    model: ModelProvider = Field(..., description="模型提供商")
    prompt: str = Field(..., min_length=1, description="用户提示词")
    temperature: Optional[float] = Field(0.1, ge=0.0, le=2.0, description="温度参数")
    max_tokens: Optional[int] = Field(8192, gt=0, description="最大token数")
    timeout: Optional[int] = Field(30, gt=0, description="超时时间（秒）")

    class Config:
        """Pydantic配置"""
        use_enum_values = True
        json_encoders = {
            ModelProvider: lambda v: v.value
        }


class HealthCheckRequest(BaseModel):
    """健康检查请求模型"""
    check_models: bool = Field(True, description="是否检查模型可用性")
    check_redis: bool = Field(True, description="是否检查Redis连接")


class ModelListRequest(BaseModel):
    """模型列表请求模型"""
    include_health: bool = Field(False, description="是否包含健康状态信息")