# ModelApi 配置指南

## 快速开始

### 1. 选择环境配置

根据你的使用场景选择合适的配置模板：

#### 开发环境
```cmd
copy .env.development .env
```

#### 生产环境
```cmd
copy .env.production .env
```

#### 自定义配置
```cmd
copy .env.example .env
```

### 2. 配置API密钥

编辑 `.env` 文件，填入你的API密钥：

```env
# 豆包配置
ARK_API_KEY=你的豆包API密钥
DOUBAO_MODEL=你的豆包模型ID

# 千问配置  
DASHSCOPE_API_KEY=你的千问API密钥

# 深度求索配置
DEEPSEEK_API_KEY=你的深度求索API密钥
```

**注意：** 至少需要配置一个模型提供商。

### 3. 启动服务

#### Windows
```cmd
start_all.bat
```

#### 手动启动
```cmd
# 1. 启动 Redis
start_redis.bat

# 2. 启动 ModelApi
start_modelapi.bat
```

## 环境类型说明

### Development（开发环境）
- 调试模式：开启
- 日志级别：DEBUG
- 限流：宽松（10倍于生产环境）
- 缓存：可选（建议关闭以便调试）
- 连接池：较小（5个连接）

**适用场景：** 本地开发、功能测试

### Testing（测试环境）
- 调试模式：可选
- 日志级别：INFO
- 限流：中等
- 缓存：开启
- 连接池：中等

**适用场景：** 自动化测试、集成测试

### Staging（预发布环境）
- 调试模式：关闭
- 日志级别：INFO
- 限流：接近生产环境
- 缓存：开启
- 连接池：接近生产环境

**适用场景：** 上线前验证、性能测试

### Production（生产环境）
- 调试模式：关闭（强制）
- 日志级别：INFO/WARNING（不能是DEBUG）
- 限流：严格
- 缓存：开启
- 连接池：较大（20个连接）

**适用场景：** 正式生产环境

## 配置项详解

### 必需配置

#### 环境配置
```env
ENVIRONMENT=development  # 环境类型
```

#### Redis配置
```env
REDIS_URL=redis://localhost:6379  # Redis连接地址
```

#### 至少一个模型提供商
```env
# 三选一或全部配置
ARK_API_KEY=...        # 豆包
DASHSCOPE_API_KEY=...  # 千问
DEEPSEEK_API_KEY=...   # 深度求索
```

### 可选配置

#### 服务配置
```env
HOST=0.0.0.0           # 监听地址
PORT=8000              # 监听端口
DEBUG=false            # 调试模式
LOG_LEVEL=INFO         # 日志级别
```

#### 限流配置
```env
GLOBAL_RATE_LIMIT=1000   # 全局QPS限制（每分钟）
MODEL_RATE_LIMIT=300     # 模型级QPS限制
USER_RATE_LIMIT=60       # 用户级QPS限制
```

#### 连接池配置
```env
CONNECTION_POOL_SIZE=10  # 连接池大小
CONNECTION_TIMEOUT=30    # 连接超时（秒）
```

#### 缓存配置
```env
CACHE_TTL=3600          # 缓存过期时间（秒）
CACHE_ENABLED=true      # 是否启用缓存
```

#### 熔断器配置
```env
CIRCUIT_FAILURE_THRESHOLD=5   # 失败阈值
CIRCUIT_RECOVERY_TIMEOUT=60   # 恢复超时（秒）
```

## 配置验证

应用启动时会自动验证配置：

### 验证规则

1. **端口号**：必须在 1-65535 之间
2. **限流值**：必须大于 0
3. **API密钥**：不能为空
4. **base_url**：必须是有效的 HTTP/HTTPS URL
5. **生产环境**：
   - 不能开启调试模式
   - 日志级别不能是 DEBUG
6. **提供商**：至少需要配置一个

### 验证失败

如果配置验证失败，应用会：
1. 打印详细的错误信息
2. 拒绝启动
3. 退出进程

示例错误信息：
```
✗ 配置验证失败:
  ✗ 端口号必须在1-65535之间
  ✗ 豆包配置错误: API密钥不能为空
  ✗ 至少需要配置一个模型提供商

应用无法启动，请检查配置
```

## 配置最佳实践

### 1. 不要提交 .env 文件到版本控制

`.env` 文件包含敏感信息，应该添加到 `.gitignore`：

```gitignore
.env
.env.local
```

### 2. 使用环境特定的配置文件

为不同环境维护独立的配置：
- `.env.development` - 开发环境
- `.env.testing` - 测试环境
- `.env.staging` - 预发布环境
- `.env.production` - 生产环境

### 3. 定期轮换API密钥

定期更新API密钥以提高安全性。

### 4. 监控配置变更

记录配置变更历史，便于问题排查。

### 5. 使用密钥管理服务

生产环境建议使用专业的密钥管理服务：
- AWS Secrets Manager
- Azure Key Vault
- HashiCorp Vault

## 故障排查

### 问题：应用启动失败

**检查清单：**
1. `.env` 文件是否存在？
2. API密钥是否正确填写？
3. Redis是否正在运行？
4. 端口是否被占用？
5. 环境配置是否符合规则？

### 问题：配置不生效

**解决方法：**
1. 重启应用（配置不支持热重载）
2. 检查环境变量是否正确设置
3. 查看启动日志中的配置摘要

### 问题：生产环境无法启动

**常见原因：**
1. 开启了调试模式（`DEBUG=true`）
2. 日志级别设置为 DEBUG
3. 缺少必需的API密钥

**解决方法：**
```env
ENVIRONMENT=production
DEBUG=false
LOG_LEVEL=INFO
```

## 配置示例

### 最小配置（仅豆包）

```env
ENVIRONMENT=development
REDIS_URL=redis://localhost:6379
ARK_API_KEY=your_api_key_here
DOUBAO_MODEL=your_model_id
```

### 完整配置（所有提供商）

```env
# 环境
ENVIRONMENT=production

# 服务
HOST=0.0.0.0
PORT=8000
DEBUG=false
LOG_LEVEL=INFO

# Redis
REDIS_URL=redis://localhost:6379

# 豆包
ARK_API_KEY=your_doubao_key
DOUBAO_MODEL=your_doubao_model

# 千问
DASHSCOPE_API_KEY=your_qwen_key
QWEN_MODEL=qwen-plus

# 深度求索
DEEPSEEK_API_KEY=your_deepseek_key
DEEPSEEK_MODEL=deepseek-chat

# 限流
GLOBAL_RATE_LIMIT=1000
MODEL_RATE_LIMIT=300
USER_RATE_LIMIT=60

# 连接池
CONNECTION_POOL_SIZE=20
CONNECTION_TIMEOUT=30

# 缓存
CACHE_TTL=3600
CACHE_ENABLED=true

# 熔断器
CIRCUIT_FAILURE_THRESHOLD=5
CIRCUIT_RECOVERY_TIMEOUT=60

# 日志
LOG_FILE_PATH=logs/app.log
LOG_MAX_SIZE=50MB
LOG_BACKUP_COUNT=10
```

## 获取帮助

如果遇到配置问题：
1. 查看启动日志中的错误信息
2. 参考 `.env.example` 中的配置说明
3. 查看 `test_md/task9_completion_report.md` 了解详细信息
