"""
应用配置管理
支持环境变量和默认值配置
"""
import os
import sys
from typing import Optional, Annotated, Dict, Any, List
from functools import lru_cache
from enum import Enum
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from app.models.enums import LogLevel


class Environment(str, Enum):
    """环境类型枚举"""
    DEVELOPMENT = "development"
    TESTING = "testing"
    STAGING = "staging"
    PRODUCTION = "production"


class AppConfig(BaseSettings):
    """应用配置类"""
    
    # 环境配置
    environment: Environment = Environment.DEVELOPMENT
    
    # 服务配置
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = False
    log_level: LogLevel = LogLevel.INFO
    
    # Redis 配置
    redis_url: str = "redis://localhost:6379"
    redis_db: int = 0
    redis_password: Optional[str] = None
    
    # 限流配置
    global_rate_limit: int = 1000
    model_rate_limit: int = 300
    user_rate_limit: int = 60
    
    # 连接池配置
    connection_pool_size: int = 10
    connection_timeout: int = 30
    
    # 缓存配置
    cache_ttl: int = 3600
    cache_enabled: bool = True
    
    # 熔断器配置
    circuit_failure_threshold: int = 5
    circuit_recovery_timeout: int = 60
    
    # 日志配置
    log_file_path: str = "logs/app.log"
    log_max_size: str = "10MB"
    log_backup_count: int = 5
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra='ignore',
        protected_namespaces=()  # 禁用保护的命名空间，允许model_开头的字段
    )
    
    @field_validator('environment', mode='before')
    @classmethod
    def validate_environment(cls, v):
        """验证环境类型"""
        if isinstance(v, str):
            try:
                return Environment(v.lower())
            except ValueError:
                raise ValueError(f'无效的环境类型: {v}，必须是 development, testing, staging 或 production')
        return v
    
    @field_validator('log_level', mode='before')
    @classmethod
    def validate_log_level(cls, v):
        """验证日志级别"""
        if isinstance(v, str):
            return LogLevel(v.upper())
        return v
    
    @field_validator('port')
    @classmethod
    def validate_port(cls, v):
        """验证端口号"""
        if not 1 <= v <= 65535:
            raise ValueError('端口号必须在1-65535之间')
        return v
    
    @field_validator('global_rate_limit', 'model_rate_limit', 'user_rate_limit')
    @classmethod
    def validate_rate_limits(cls, v):
        """验证限流配置"""
        if v <= 0:
            raise ValueError('限流值必须大于0')
        return v
    
    @model_validator(mode='after')
    def validate_environment_specific_settings(self):
        """根据环境验证特定配置"""
        # 生产环境必须关闭调试模式
        if self.environment == Environment.PRODUCTION and self.debug:
            raise ValueError('生产环境不能开启调试模式')
        
        # 生产环境日志级别不能是DEBUG
        if self.environment == Environment.PRODUCTION and self.log_level == LogLevel.DEBUG:
            raise ValueError('生产环境日志级别不能是DEBUG')
        
        return self
    
    def is_production(self) -> bool:
        """判断是否为生产环境"""
        return self.environment == Environment.PRODUCTION
    
    def is_development(self) -> bool:
        """判断是否为开发环境"""
        return self.environment == Environment.DEVELOPMENT
    
    def is_testing(self) -> bool:
        """判断是否为测试环境"""
        return self.environment == Environment.TESTING


class ProviderConfig(BaseSettings):
    """模型提供商配置基类"""
    api_key: str
    base_url: str
    model: str
    timeout: int = 30
    max_retries: int = 3
    enabled: bool = True  # 是否启用该提供商
    
    @field_validator('api_key')
    @classmethod
    def validate_api_key(cls, v):
        """验证API密钥"""
        if not v or len(v.strip()) == 0:
            raise ValueError('API密钥不能为空')
        return v.strip()
    
    @field_validator('timeout', 'max_retries')
    @classmethod
    def validate_positive_int(cls, v):
        """验证正整数"""
        if v <= 0:
            raise ValueError('值必须大于0')
        return v
    
    @field_validator('base_url')
    @classmethod
    def validate_base_url(cls, v):
        """验证基础URL"""
        if not v or not v.startswith(('http://', 'https://')):
            raise ValueError('base_url必须是有效的HTTP/HTTPS URL')
        return v.rstrip('/')


class DoubaoConfig(ProviderConfig):
    """豆包配置"""
    api_key: str = Field(alias='ARK_API_KEY')
    base_url: str = Field(default="https://ark.cn-beijing.volces.com/api/v3", alias='ARK_BASE_URL')
    model: str = Field(alias='DOUBAO_MODEL')
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra='ignore'  # 忽略额外的环境变量
    )


class QwenConfig(ProviderConfig):
    """千问配置"""
    api_key: str = Field(alias='DASHSCOPE_API_KEY')
    base_url: str = Field(default="https://dashscope.aliyuncs.com/compatible-mode/v1", alias='DASHSCOPE_BASE_URL')
    model: str = Field(default="qwen-plus", alias='QWEN_MODEL')
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra='ignore'  # 忽略额外的环境变量
    )


class DeepSeekConfig(ProviderConfig):
    """深度求索配置"""
    api_key: str = Field(alias='DEEPSEEK_API_KEY')
    base_url: str = Field(default="https://api.deepseek.com", alias='DEEPSEEK_BASE_URL')
    model: str = Field(default="deepseek-chat", alias='DEEPSEEK_MODEL')
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra='ignore'  # 忽略额外的环境变量
    )


@lru_cache()
def get_settings() -> AppConfig:
    """获取应用配置（带缓存）"""
    return AppConfig()


@lru_cache()
def get_doubao_config() -> DoubaoConfig:
    """获取豆包配置（带缓存）"""
    return DoubaoConfig()


@lru_cache()
def get_qwen_config() -> QwenConfig:
    """获取千问配置（带缓存）"""
    return QwenConfig()


@lru_cache()
def get_deepseek_config() -> DeepSeekConfig:
    """获取深度求索配置（带缓存）"""
    return DeepSeekConfig()


def validate_required_configs():
    """
    验证必需的配置项
    在应用启动时调用，确保所有必需的配置都已正确设置
    """
    errors = []
    warnings = []
    
    # 验证应用配置
    try:
        app_config = get_settings()
        
        # 检查Redis连接配置
        if not app_config.redis_url:
            errors.append("Redis URL未配置")
        
        # 生产环境额外检查
        if app_config.is_production():
            if app_config.debug:
                errors.append("生产环境不能开启调试模式")
            if app_config.log_level == LogLevel.DEBUG:
                errors.append("生产环境日志级别不能是DEBUG")
                
    except Exception as e:
        errors.append(f"应用配置错误: {e}")
    
    # 验证模型提供商配置
    providers = [
        ("豆包", get_doubao_config, "ARK_API_KEY"),
        ("千问", get_qwen_config, "DASHSCOPE_API_KEY"),
        ("深度求索", get_deepseek_config, "DEEPSEEK_API_KEY")
    ]
    
    enabled_providers = 0
    for provider_name, config_func, env_var in providers:
        try:
            config = config_func()
            if config.enabled:
                enabled_providers += 1
        except Exception as e:
            # 如果环境变量未设置，给出更明确的提示
            if env_var not in os.environ:
                warnings.append(f"{provider_name}配置未设置（环境变量 {env_var} 缺失），该提供商将不可用")
            else:
                errors.append(f"{provider_name}配置错误: {e}")
    
    # 至少需要一个提供商可用
    if enabled_providers == 0:
        errors.append("至少需要配置一个模型提供商")
    
    # 如果有错误，抛出异常
    if errors:
        error_msg = "配置验证失败:\n" + "\n".join(f"  [X] {error}" for error in errors)
        if warnings:
            error_msg += "\n\n警告:\n" + "\n".join(f"  [!] {warning}" for warning in warnings)
        raise ValueError(error_msg)
    
    # 如果只有警告，打印但不抛出异常
    if warnings:
        print("配置警告:")
        for warning in warnings:
            print(f"  [!] {warning}")
    
    return True


def get_config_summary() -> Dict[str, Any]:
    """
    获取配置摘要信息（用于调试和监控）
    不包含敏感信息如API密钥
    """
    try:
        app_config = get_settings()
        
        summary = {
            "environment": app_config.environment.value,
            "debug": app_config.debug,
            "log_level": app_config.log_level.value,
            "redis_configured": bool(app_config.redis_url),
            "cache_enabled": app_config.cache_enabled,
            "rate_limits": {
                "global": app_config.global_rate_limit,
                "model": app_config.model_rate_limit,
                "user": app_config.user_rate_limit
            },
            "providers": {}
        }
        
        # 检查各提供商配置状态
        providers = [
            ("doubao", get_doubao_config),
            ("qwen", get_qwen_config),
            ("deepseek", get_deepseek_config)
        ]
        
        for provider_name, config_func in providers:
            try:
                config = config_func()
                summary["providers"][provider_name] = {
                    "enabled": config.enabled,
                    "model": config.model,
                    "configured": True
                }
            except Exception:
                summary["providers"][provider_name] = {
                    "enabled": False,
                    "configured": False
                }
        
        return summary
        
    except Exception as e:
        return {"error": str(e)}


def check_environment_file() -> bool:
    """
    检查.env文件是否存在
    返回True如果存在，False如果不存在
    """
    env_file = ".env"
    if not os.path.exists(env_file):
        print(f"警告: {env_file} 文件不存在")
        print("请创建.env文件并配置必要的环境变量")
        print("可以参考.env.example文件")
        return False
    return True


def load_config_with_validation():
    """
    加载并验证所有配置
    这是应用启动时应该调用的主函数
    """
    print("正在加载配置...")
    
    # 检查环境文件
    check_environment_file()
    
    # 验证配置
    try:
        validate_required_configs()
        print("[OK] 配置验证通过")
        
        # 打印配置摘要
        summary = get_config_summary()
        print(f"\n环境: {summary.get('environment', 'unknown')}")
        print(f"调试模式: {summary.get('debug', False)}")
        print(f"日志级别: {summary.get('log_level', 'INFO')}")
        
        enabled_providers = [
            name for name, info in summary.get('providers', {}).items() 
            if info.get('enabled', False)
        ]
        print(f"已启用的提供商: {', '.join(enabled_providers) if enabled_providers else '无'}")
        
        return True
        
    except ValueError as e:
        print(f"\n[ERROR] 配置验证失败:")
        print(str(e))
        print("\n应用无法启动，请检查配置")
        return False