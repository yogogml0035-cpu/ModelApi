"""测试服务启动"""
import sys
import asyncio

async def test_startup():
    """测试服务组件初始化"""
    print("=" * 60)
    print("Testing ModelApi Startup")
    print("=" * 60)
    
    # 1. 测试配置加载
    print("\n[1/5] Testing configuration loading...")
    try:
        from app.config import load_config_with_validation, get_settings
        if load_config_with_validation():
            settings = get_settings()
            print(f"✓ Configuration loaded successfully")
            print(f"  - Environment: {settings.environment.value}")
            print(f"  - Redis URL: {settings.redis_url}")
        else:
            print("✗ Configuration validation failed")
            return False
    except Exception as e:
        print(f"✗ Configuration error: {e}")
        return False
    
    # 2. 测试Redis连接
    print("\n[2/5] Testing Redis connection...")
    try:
        import redis.asyncio as aioredis
        redis_client = aioredis.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True
        )
        await redis_client.ping()
        print("✓ Redis connection successful")
        await redis_client.close()
    except Exception as e:
        print(f"✗ Redis connection failed: {e}")
        print("  Note: Redis is required for the service to run")
        return False
    
    # 3. 测试服务组件初始化
    print("\n[3/5] Testing service components...")
    try:
        from app.services.connection_pool import ConnectionPoolManager
        from app.services.circuit_breaker import CircuitBreaker
        from app.services.cache_service import CacheService
        from app.services.rate_limiter import RateLimiter
        from app.services.llm_service import LLMService
        from app.models.enums import ModelProvider
        
        connection_pool = ConnectionPoolManager()
        print("✓ Connection pool initialized")
        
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
        print("✓ Circuit breakers initialized")
        
        redis_client = aioredis.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True
        )
        
        cache_service = CacheService(redis_client) if settings.cache_enabled else None
        print(f"✓ Cache service {'enabled' if cache_service else 'disabled'}")
        
        rate_limiter = RateLimiter(redis_client)
        print("✓ Rate limiter initialized")
        
        llm_service = LLMService(
            connection_pool=connection_pool,
            circuit_breakers=circuit_breakers,
            cache_service=cache_service
        )
        print("✓ LLM service initialized")
        
        await connection_pool.close_all()
        await redis_client.close()
        
    except Exception as e:
        print(f"✗ Service component initialization failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # 4. 测试FastAPI应用创建
    print("\n[4/5] Testing FastAPI application...")
    try:
        from app.main import create_app
        app = create_app()
        print("✓ FastAPI application created successfully")
    except Exception as e:
        print(f"✗ FastAPI application creation failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # 5. 总结
    print("\n[5/5] Summary")
    print("=" * 60)
    print("✓ All startup tests passed!")
    print("=" * 60)
    print("\nYou can now start the service with:")
    print("  python -m uvicorn app.main:app --host 0.0.0.0 --port 8000")
    print("\nOr use the startup script:")
    print("  .\\start_service_simple.bat")
    print("=" * 60)
    
    return True

if __name__ == "__main__":
    result = asyncio.run(test_startup())
    sys.exit(0 if result else 1)
