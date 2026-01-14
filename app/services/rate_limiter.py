"""
限流服务
实现基于Redis的令牌桶算法限流
支持全局、模型级和用户级限流
"""
import time
from typing import Optional
from datetime import datetime, timedelta
import redis.asyncio as aioredis
from app.models.responses import RateLimitResult


class RateLimiter:
    """
    限流服务类
    使用令牌桶算法实现限流功能
    """
    
    def __init__(self, redis_client: aioredis.Redis):
        """
        初始化限流服务
        
        Args:
            redis_client: Redis异步客户端
        """
        self.redis = redis_client
        
    async def check_rate_limit(
        self, 
        key: str, 
        limit: int, 
        window: int = 60
    ) -> RateLimitResult:
        """
        检查限流状态
        
        Args:
            key: 限流键（如：global、model:doubao、user:user123）
            limit: 限流阈值（窗口期内允许的最大请求数）
            window: 时间窗口（秒），默认60秒
            
        Returns:
            RateLimitResult: 限流检查结果
        """
        current_time = int(time.time())
        window_start = current_time - window
        
        # 构造Redis键
        redis_key = f"rate_limit:{key}"
        
        # 使用Redis事务确保原子性
        pipe = self.redis.pipeline()
        
        # 1. 移除窗口外的旧记录
        pipe.zremrangebyscore(redis_key, 0, window_start)
        
        # 2. 统计当前窗口内的请求数
        pipe.zcard(redis_key)
        
        # 3. 添加当前请求时间戳
        # 使用时间戳+随机数确保唯一性，避免同一秒内的请求被覆盖
        import uuid
        unique_member = f"{current_time}:{uuid.uuid4().hex[:8]}"
        pipe.zadd(redis_key, {unique_member: current_time})
        
        # 4. 设置键的过期时间
        pipe.expire(redis_key, window + 10)
        
        # 执行事务
        results = await pipe.execute()
        
        # 获取当前窗口内的请求数（在添加新请求之前）
        current_count = results[1]
        
        # 判断是否超过限流
        allowed = current_count < limit
        remaining = max(0, limit - current_count - 1) if allowed else 0
        
        # 计算重置时间
        reset_time = datetime.fromtimestamp(current_time + window)
        
        # 如果超过限流，计算重试等待时间
        retry_after = None
        if not allowed:
            # 获取最早的请求时间戳
            oldest_requests = await self.redis.zrange(redis_key, 0, 0, withscores=True)
            if oldest_requests:
                oldest_timestamp = int(oldest_requests[0][1])
                retry_after = max(1, oldest_timestamp + window - current_time)
        
        return RateLimitResult(
            allowed=allowed,
            remaining=remaining,
            reset_time=reset_time,
            retry_after=retry_after
        )
    
    async def increment_usage(self, key: str, window: int = 60):
        """
        增加使用计数（用于已通过限流检查的请求）
        
        Args:
            key: 限流键
            window: 时间窗口（秒）
        """
        current_time = int(time.time())
        redis_key = f"rate_limit:{key}"
        
        # 添加当前时间戳
        await self.redis.zadd(redis_key, {str(current_time): current_time})
        
        # 设置过期时间
        await self.redis.expire(redis_key, window + 10)
    
    async def check_global_limit(self, limit: int) -> RateLimitResult:
        """
        检查全局限流
        
        Args:
            limit: 全局限流阈值（每分钟）
            
        Returns:
            RateLimitResult: 限流检查结果
        """
        return await self.check_rate_limit("global", limit, window=60)
    
    async def check_model_limit(self, model: str, limit: int) -> RateLimitResult:
        """
        检查模型级限流
        
        Args:
            model: 模型名称
            limit: 模型限流阈值（每分钟）
            
        Returns:
            RateLimitResult: 限流检查结果
        """
        return await self.check_rate_limit(f"model:{model}", limit, window=60)
    
    async def check_user_limit(self, user_id: str, limit: int) -> RateLimitResult:
        """
        检查用户级限流
        
        Args:
            user_id: 用户ID（IP地址或API Key）
            limit: 用户限流阈值（每分钟）
            
        Returns:
            RateLimitResult: 限流检查结果
        """
        return await self.check_rate_limit(f"user:{user_id}", limit, window=60)
    
    async def check_all_limits(
        self,
        model: str,
        user_id: str,
        global_limit: int,
        model_limit: int,
        user_limit: int
    ) -> RateLimitResult:
        """
        检查所有级别的限流（全局、模型、用户）
        
        Args:
            model: 模型名称
            user_id: 用户ID
            global_limit: 全局限流阈值
            model_limit: 模型限流阈值
            user_limit: 用户限流阈值
            
        Returns:
            RateLimitResult: 限流检查结果（任一级别超限则返回不允许）
        """
        # 检查全局限流
        global_result = await self.check_global_limit(global_limit)
        if not global_result.allowed:
            return global_result
        
        # 检查模型级限流
        model_result = await self.check_model_limit(model, model_limit)
        if not model_result.allowed:
            return model_result
        
        # 检查用户级限流
        user_result = await self.check_user_limit(user_id, user_limit)
        if not user_result.allowed:
            return user_result
        
        # 所有检查都通过，返回最严格的剩余配额
        return RateLimitResult(
            allowed=True,
            remaining=min(
                global_result.remaining,
                model_result.remaining,
                user_result.remaining
            ),
            reset_time=max(
                global_result.reset_time,
                model_result.reset_time,
                user_result.reset_time
            ),
            retry_after=None
        )
    
    async def reset_limit(self, key: str):
        """
        重置限流计数器
        
        Args:
            key: 限流键
        """
        redis_key = f"rate_limit:{key}"
        await self.redis.delete(redis_key)
    
    async def get_current_usage(self, key: str, window: int = 60) -> int:
        """
        获取当前窗口内的使用量
        
        Args:
            key: 限流键
            window: 时间窗口（秒）
            
        Returns:
            int: 当前使用量
        """
        current_time = int(time.time())
        window_start = current_time - window
        redis_key = f"rate_limit:{key}"
        
        # 移除过期记录
        await self.redis.zremrangebyscore(redis_key, 0, window_start)
        
        # 获取当前计数
        count = await self.redis.zcard(redis_key)
        return count
