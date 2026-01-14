"""
连接池管理器
为每个大模型提供商维护独立的HTTP连接池
"""
import aiohttp
from typing import Dict, Optional
from app.models.enums import ModelProvider
from app.config import get_settings, get_doubao_config, get_qwen_config, get_deepseek_config
import logging

logger = logging.getLogger("modelapi")


class PoolConfig:
    """连接池配置"""
    def __init__(
        self,
        pool_size: int = 10,
        timeout: int = 30,
        keepalive_timeout: int = 30
    ):
        self.pool_size = pool_size
        self.timeout = timeout
        self.keepalive_timeout = keepalive_timeout


class ConnectionPoolManager:
    """连接池管理器 - 为每个提供商维护独立的连接池"""
    
    def __init__(self):
        self.pools: Dict[str, aiohttp.ClientSession] = {}
        self._initialized = False
        self._pool_configs: Dict[str, PoolConfig] = {}
        
    async def initialize(self):
        """初始化所有提供商的连接池"""
        if self._initialized:
            return
            
        settings = get_settings()
        
        # 为每个提供商创建独立的连接池
        providers = {
            ModelProvider.DOUBAO: get_doubao_config(),
            ModelProvider.QWEN: get_qwen_config(),
            ModelProvider.DEEPSEEK: get_deepseek_config()
        }
        
        for provider, config in providers.items():
            pool_config = self._pool_configs.get(
                provider.value,
                PoolConfig(
                    pool_size=settings.connection_pool_size,
                    timeout=settings.connection_timeout
                )
            )
            
            # 创建连接器配置
            connector = aiohttp.TCPConnector(
                limit=pool_config.pool_size,
                limit_per_host=pool_config.pool_size,
                keepalive_timeout=pool_config.keepalive_timeout,
                force_close=False
            )
            
            # 创建超时配置
            timeout = aiohttp.ClientTimeout(
                total=pool_config.timeout,
                connect=10,
                sock_read=pool_config.timeout
            )
            
            # 创建会话
            session = aiohttp.ClientSession(
                connector=connector,
                timeout=timeout,
                headers={
                    "Authorization": f"Bearer {config.api_key}",
                    "Content-Type": "application/json"
                }
            )
            
            self.pools[provider.value] = session
            
            logger.info(
                f"连接池已初始化",
                extra={
                    "provider": provider.value,
                    "pool_size": pool_config.pool_size,
                    "timeout": pool_config.timeout
                }
            )
        
        self._initialized = True
        
    async def get_session(self, provider: str) -> aiohttp.ClientSession:
        """
        获取指定提供商的会话
        
        Args:
            provider: 提供商名称
            
        Returns:
            aiohttp.ClientSession: 对应的会话对象
            
        Raises:
            ValueError: 如果提供商不存在
        """
        if not self._initialized:
            await self.initialize()
            
        if provider not in self.pools:
            raise ValueError(f"未知的提供商: {provider}")
            
        return self.pools[provider]
        
    def configure_pool(self, provider: str, config: PoolConfig):
        """
        配置连接池参数（必须在初始化之前调用）
        
        Args:
            provider: 提供商名称
            config: 连接池配置
        """
        if self._initialized:
            raise RuntimeError("连接池已初始化，无法修改配置")
            
        self._pool_configs[provider] = config
        
    async def close_all(self):
        """关闭所有连接池"""
        for provider, session in self.pools.items():
            await session.close()
            logger.info(f"连接池已关闭", extra={"provider": provider})
            
        self.pools.clear()
        self._initialized = False
        
    async def close_provider(self, provider: str):
        """
        关闭指定提供商的连接池
        
        Args:
            provider: 提供商名称
        """
        if provider in self.pools:
            await self.pools[provider].close()
            del self.pools[provider]
            logger.info(f"连接池已关闭", extra={"provider": provider})
            
    def is_initialized(self) -> bool:
        """检查是否已初始化"""
        return self._initialized
        
    def get_pool_info(self, provider: str) -> Optional[Dict]:
        """
        获取连接池信息
        
        Args:
            provider: 提供商名称
            
        Returns:
            连接池信息字典，如果提供商不存在则返回None
        """
        if provider not in self.pools:
            return None
            
        session = self.pools[provider]
        connector = session.connector
        
        return {
            "provider": provider,
            "initialized": True,
            "limit": connector.limit if connector else None,
            "limit_per_host": connector.limit_per_host if connector else None
        }


# 全局连接池管理器实例
_connection_pool_manager: Optional[ConnectionPoolManager] = None


def get_connection_pool_manager() -> ConnectionPoolManager:
    """获取全局连接池管理器实例"""
    global _connection_pool_manager
    if _connection_pool_manager is None:
        _connection_pool_manager = ConnectionPoolManager()
    return _connection_pool_manager
