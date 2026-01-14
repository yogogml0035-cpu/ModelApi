"""
熔断器组件
实现熔断状态管理和自动恢复机制
"""
import asyncio
import time
from typing import Callable, Any, Optional, Dict
from app.models.enums import CircuitState
import logging

logger = logging.getLogger("modelapi")


class CircuitBreakerError(Exception):
    """熔断器开启时抛出的异常"""
    pass


class CircuitBreaker:
    """
    熔断器组件
    
    实现三种状态：
    - CLOSED: 正常工作，允许请求通过
    - OPEN: 熔断开启，拒绝所有请求
    - HALF_OPEN: 半开状态，允许少量请求测试服务是否恢复
    """
    
    def __init__(
        self,
        name: str = "default",
        failure_threshold: int = 5,
        recovery_timeout: int = 60,
        success_threshold: int = 2
    ):
        """
        初始化熔断器
        
        Args:
            name: 熔断器名称（用于日志）
            failure_threshold: 失败阈值，连续失败次数达到此值时触发熔断
            recovery_timeout: 恢复超时时间（秒），熔断后等待此时间进入半开状态
            success_threshold: 成功阈值，半开状态下连续成功次数达到此值时关闭熔断
        """
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.success_threshold = success_threshold
        
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time: Optional[float] = None
        self.open_time: Optional[float] = None
        
    async def call(self, func: Callable, *args, **kwargs) -> Any:
        """
        通过熔断器调用函数
        
        Args:
            func: 要调用的函数（可以是同步或异步函数）
            *args: 位置参数
            **kwargs: 关键字参数
            
        Returns:
            函数执行结果
            
        Raises:
            CircuitBreakerError: 当熔断器处于开启状态时
            Exception: 函数执行过程中的其他异常
        """
        # 检查是否需要从开启状态转换到半开状态
        if self.state == CircuitState.OPEN:
            if self._should_attempt_reset():
                self._transition_to_half_open()
            else:
                raise CircuitBreakerError(
                    f"熔断器 {self.name} 处于开启状态，拒绝请求"
                )
        
        try:
            # 执行函数调用
            if asyncio.iscoroutinefunction(func):
                result = await func(*args, **kwargs)
            else:
                result = func(*args, **kwargs)
            
            # 记录成功
            self.record_success()
            return result
            
        except Exception as e:
            # 记录失败
            self.record_failure()
            raise e
    
    def record_success(self):
        """记录成功调用"""
        if self.state == CircuitState.HALF_OPEN:
            self.success_count += 1
            logger.info(
                f"熔断器半开状态成功调用",
                extra={
                    "circuit_breaker": self.name,
                    "success_count": self.success_count,
                    "success_threshold": self.success_threshold
                }
            )
            
            # 半开状态下连续成功达到阈值，关闭熔断器
            if self.success_count >= self.success_threshold:
                self._transition_to_closed()
        
        elif self.state == CircuitState.CLOSED:
            # 关闭状态下的成功调用，重置失败计数
            self.failure_count = 0
    
    def record_failure(self):
        """记录失败调用"""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        logger.warning(
            f"熔断器记录失败",
            extra={
                "circuit_breaker": self.name,
                "state": self.state.value,
                "failure_count": self.failure_count,
                "failure_threshold": self.failure_threshold
            }
        )
        
        if self.state == CircuitState.HALF_OPEN:
            # 半开状态下失败，立即重新开启熔断
            self._transition_to_open()
        
        elif self.state == CircuitState.CLOSED:
            # 关闭状态下失败次数达到阈值，开启熔断
            if self.failure_count >= self.failure_threshold:
                self._transition_to_open()
    
    def _should_attempt_reset(self) -> bool:
        """检查是否应该尝试重置（从开启状态转换到半开状态）"""
        if self.open_time is None:
            return False
        
        elapsed = time.time() - self.open_time
        return elapsed >= self.recovery_timeout
    
    def _transition_to_open(self):
        """转换到开启状态"""
        self.state = CircuitState.OPEN
        self.open_time = time.time()
        self.success_count = 0
        
        logger.error(
            f"熔断器开启",
            extra={
                "circuit_breaker": self.name,
                "failure_count": self.failure_count,
                "failure_threshold": self.failure_threshold
            }
        )
    
    def _transition_to_half_open(self):
        """转换到半开状态"""
        self.state = CircuitState.HALF_OPEN
        self.success_count = 0
        self.failure_count = 0
        
        logger.info(
            f"熔断器进入半开状态",
            extra={
                "circuit_breaker": self.name,
                "recovery_timeout": self.recovery_timeout
            }
        )
    
    def _transition_to_closed(self):
        """转换到关闭状态"""
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.open_time = None
        
        logger.info(
            f"熔断器关闭（恢复正常）",
            extra={
                "circuit_breaker": self.name
            }
        )
    
    def get_state(self) -> CircuitState:
        """获取当前状态"""
        return self.state
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            "name": self.name,
            "state": self.state.value,
            "failure_count": self.failure_count,
            "success_count": self.success_count,
            "failure_threshold": self.failure_threshold,
            "success_threshold": self.success_threshold,
            "recovery_timeout": self.recovery_timeout,
            "open_time": self.open_time,
            "last_failure_time": self.last_failure_time
        }
    
    def reset(self):
        """手动重置熔断器到关闭状态"""
        self._transition_to_closed()
        logger.info(
            f"熔断器手动重置",
            extra={"circuit_breaker": self.name}
        )


class CircuitBreakerManager:
    """熔断器管理器 - 管理多个熔断器实例"""
    
    def __init__(self):
        self.breakers: Dict[str, CircuitBreaker] = {}
    
    def get_breaker(
        self,
        name: str,
        failure_threshold: int = 5,
        recovery_timeout: int = 60,
        success_threshold: int = 2
    ) -> CircuitBreaker:
        """
        获取或创建熔断器
        
        Args:
            name: 熔断器名称
            failure_threshold: 失败阈值
            recovery_timeout: 恢复超时时间
            success_threshold: 成功阈值
            
        Returns:
            CircuitBreaker: 熔断器实例
        """
        if name not in self.breakers:
            self.breakers[name] = CircuitBreaker(
                name=name,
                failure_threshold=failure_threshold,
                recovery_timeout=recovery_timeout,
                success_threshold=success_threshold
            )
        
        return self.breakers[name]
    
    def get_all_stats(self) -> Dict[str, Dict[str, Any]]:
        """获取所有熔断器的统计信息"""
        return {
            name: breaker.get_stats()
            for name, breaker in self.breakers.items()
        }
    
    def reset_all(self):
        """重置所有熔断器"""
        for breaker in self.breakers.values():
            breaker.reset()


# 全局熔断器管理器实例
_circuit_breaker_manager: Optional[CircuitBreakerManager] = None


def get_circuit_breaker_manager() -> CircuitBreakerManager:
    """获取全局熔断器管理器实例"""
    global _circuit_breaker_manager
    if _circuit_breaker_manager is None:
        _circuit_breaker_manager = CircuitBreakerManager()
    return _circuit_breaker_manager
