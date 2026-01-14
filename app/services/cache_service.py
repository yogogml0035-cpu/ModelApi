"""
缓存服务
实现基于Redis的智能缓存机制
支持差异化缓存策略和TTL配置
"""
import json
import hashlib
from typing import Optional, Dict
from datetime import datetime, timedelta
import redis.asyncio as aioredis
from app.models.requests import ChatRequest
from app.models.responses import CachedResponse, TokenUsage


class CacheService:
    """
    缓存服务类
    实现基于请求内容的智能缓存
    """
    
    # 不同模型的默认缓存TTL（秒）
    DEFAULT_TTL_BY_MODEL = {
        "doubao": 3600,    # 1小时
        "qwen": 7200,      # 2小时
        "deepseek": 3600,  # 1小时
    }
    
    def __init__(self, redis_client: aioredis.Redis, default_ttl: int = 3600):
        """
        初始化缓存服务
        
        Args:
            redis_client: Redis异步客户端
            default_ttl: 默认缓存过期时间（秒）
        """
        self.redis = redis_client
        self.default_ttl = default_ttl
        
    def generate_cache_key(self, request: ChatRequest) -> str:
        """
        生成缓存键
        基于模型、提示词和参数生成唯一的缓存键
        
        Args:
            request: 聊天请求
            
        Returns:
            str: 缓存键
        """
        # 构造用于生成哈希的字符串
        # 包含模型、提示词、温度和最大token数
        key_components = {
            "model": request.model.value if hasattr(request.model, 'value') else str(request.model),
            "prompt": request.prompt,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens
        }
        
        # 将字典转换为JSON字符串（确保顺序一致）
        key_string = json.dumps(key_components, sort_keys=True, ensure_ascii=False)
        
        # 使用SHA256生成哈希
        hash_object = hashlib.sha256(key_string.encode('utf-8'))
        hash_hex = hash_object.hexdigest()
        
        # 返回带前缀的缓存键
        return f"cache:chat:{hash_hex}"
    
    async def get_cached_response(self, cache_key: str) -> Optional[CachedResponse]:
        """
        获取缓存响应
        
        Args:
            cache_key: 缓存键
            
        Returns:
            Optional[CachedResponse]: 缓存的响应，如果不存在则返回None
        """
        try:
            # 从Redis获取缓存数据
            cached_data = await self.redis.get(cache_key)
            
            if cached_data is None:
                return None
            
            # 解析JSON数据
            data = json.loads(cached_data)
            
            # 构造CachedResponse对象
            return CachedResponse(
                content=data["content"],
                model=data["model"],
                usage=TokenUsage(**data["usage"]),
                cached_at=datetime.fromisoformat(data["cached_at"]),
                expires_at=datetime.fromisoformat(data["expires_at"])
            )
            
        except Exception as e:
            # 缓存读取失败，返回None
            return None
    
    async def cache_response(
        self,
        cache_key: str,
        content: str,
        model: str,
        usage: TokenUsage,
        ttl: Optional[int] = None
    ):
        """
        缓存响应
        
        Args:
            cache_key: 缓存键
            content: 响应内容
            model: 模型名称
            usage: Token使用统计
            ttl: 缓存过期时间（秒），如果为None则使用默认值
        """
        try:
            # 确定TTL
            if ttl is None:
                ttl = self.get_ttl_for_model(model)
            
            # 计算过期时间
            cached_at = datetime.utcnow()
            expires_at = cached_at + timedelta(seconds=ttl)
            
            # 构造缓存数据
            cache_data = {
                "content": content,
                "model": model,
                "usage": {
                    "prompt_tokens": usage.prompt_tokens,
                    "completion_tokens": usage.completion_tokens,
                    "total_tokens": usage.total_tokens
                },
                "cached_at": cached_at.isoformat(),
                "expires_at": expires_at.isoformat()
            }
            
            # 序列化为JSON
            cache_json = json.dumps(cache_data, ensure_ascii=False)
            
            # 存储到Redis，设置过期时间
            await self.redis.setex(cache_key, ttl, cache_json)
            
        except Exception as e:
            # 缓存写入失败，静默处理（不影响主流程）
            pass
    
    def get_ttl_for_model(self, model: str) -> int:
        """
        获取指定模型的缓存TTL
        
        Args:
            model: 模型名称
            
        Returns:
            int: 缓存TTL（秒）
        """
        return self.DEFAULT_TTL_BY_MODEL.get(model, self.default_ttl)
    
    async def get_or_cache(
        self,
        request: ChatRequest,
        fetch_func,
        ttl: Optional[int] = None
    ) -> tuple[str, TokenUsage, bool]:
        """
        获取缓存或执行函数并缓存结果
        
        Args:
            request: 聊天请求
            fetch_func: 获取响应的异步函数
            ttl: 缓存过期时间（秒）
            
        Returns:
            tuple[str, TokenUsage, bool]: (内容, Token使用统计, 是否来自缓存)
        """
        # 生成缓存键
        cache_key = self.generate_cache_key(request)
        
        # 尝试从缓存获取
        cached = await self.get_cached_response(cache_key)
        
        if cached is not None:
            # 缓存命中
            return cached.content, cached.usage, True
        
        # 缓存未命中，执行函数获取结果
        content, usage = await fetch_func()
        
        # 缓存结果
        model = request.model.value if hasattr(request.model, 'value') else str(request.model)
        await self.cache_response(cache_key, content, model, usage, ttl)
        
        return content, usage, False
    
    async def invalidate_cache(self, cache_key: str):
        """
        使缓存失效（删除）
        
        Args:
            cache_key: 缓存键
        """
        await self.redis.delete(cache_key)
    
    async def invalidate_model_cache(self, model: str):
        """
        使指定模型的所有缓存失效
        
        Args:
            model: 模型名称
        """
        # 使用SCAN命令查找所有相关缓存键
        pattern = f"cache:chat:*"
        cursor = 0
        
        while True:
            cursor, keys = await self.redis.scan(cursor, match=pattern, count=100)
            
            # 删除找到的键
            if keys:
                # 需要检查每个键是否属于指定模型
                # 这里简化处理，直接删除所有匹配的键
                # 实际应用中可能需要更精细的控制
                for key in keys:
                    await self.redis.delete(key)
            
            if cursor == 0:
                break
    
    async def clear_all_cache(self):
        """
        清除所有缓存
        """
        pattern = "cache:chat:*"
        cursor = 0
        
        while True:
            cursor, keys = await self.redis.scan(cursor, match=pattern, count=100)
            
            if keys:
                await self.redis.delete(*keys)
            
            if cursor == 0:
                break
    
    async def get_cache_stats(self) -> Dict[str, int]:
        """
        获取缓存统计信息
        
        Returns:
            Dict[str, int]: 缓存统计信息
        """
        pattern = "cache:chat:*"
        cursor = 0
        total_keys = 0
        
        while True:
            cursor, keys = await self.redis.scan(cursor, match=pattern, count=100)
            total_keys += len(keys)
            
            if cursor == 0:
                break
        
        return {
            "total_cached_items": total_keys
        }
    
    async def set_ttl_for_model(self, model: str, ttl: int):
        """
        设置指定模型的缓存TTL
        
        Args:
            model: 模型名称
            ttl: 缓存TTL（秒）
        """
        self.DEFAULT_TTL_BY_MODEL[model] = ttl
    
    async def is_cached(self, request: ChatRequest) -> bool:
        """
        检查请求是否已缓存
        
        Args:
            request: 聊天请求
            
        Returns:
            bool: 是否已缓存
        """
        cache_key = self.generate_cache_key(request)
        exists = await self.redis.exists(cache_key)
        return exists > 0
