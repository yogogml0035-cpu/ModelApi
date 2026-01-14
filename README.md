# ModelApi 大模型接口服务

基于 FastAPI 的大模型接口服务中转站，统一封装多个大模型提供商（豆包、千问、深度求索）的调用能力。

## 功能特性

- 🚀 统一的 REST API 接口
- 🔄 支持流式和非流式响应
- 🛡️ 完善的限流和熔断机制
- 💾 智能缓存系统
- 📊 详细的监控和日志
- ⚡ 高性能异步架构
- 🔧 灵活的配置管理

## 快速开始

### 环境要求

- Python 3.11+
- Redis 服务器
- Windows 10/11

### 安装步骤

1. **克隆项目**
   ```cmd
   git clone <repository-url>
   cd modelapi
   ```

2. **配置环境变量**
   ```cmd
   copy .env.example .env
   # 编辑 .env 文件，填入实际的 API 密钥和配置
   ```

3. **一键启动**
   ```cmd
   # 启动所有服务（Redis + ModelApi）
   start_all.bat
   
   # 或者分别启动
   start_redis.bat      # 启动 Redis
   start_modelapi.bat   # 启动 ModelApi
   ```

### API 使用示例

#### 非流式聊天
```bash
curl -X POST "http://localhost:8000/api/v1/llm/chat" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "doubao",
    "prompt": "你好，请介绍一下自己",
    "temperature": 0.7,
    "max_tokens": 1000
  }'
```

#### 流式聊天
```bash
curl -X POST "http://localhost:8000/api/v1/llm/stream" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "qwen",
    "prompt": "写一首关于春天的诗",
    "temperature": 0.8
  }'
```

#### 健康检查
```bash
curl "http://localhost:8000/health"
```

#### 模型列表
```bash
curl "http://localhost:8000/api/v1/models"
```

## 配置说明

### 环境变量配置

| 变量名 | 描述 | 默认值 |
|--------|------|--------|
| `HOST` | 服务监听地址 | `0.0.0.0` |
| `PORT` | 服务监听端口 | `8000` |
| `DEBUG` | 调试模式 | `false` |
| `REDIS_URL` | Redis连接URL | `redis://localhost:6379` |
| `ARK_API_KEY` | 豆包API密钥 | 必填 |
| `DASHSCOPE_API_KEY` | 千问API密钥 | 必填 |
| `DEEPSEEK_API_KEY` | 深度求索API密钥 | 必填 |

### 支持的模型

| 提供商 | 模型标识 | 描述 |
|--------|----------|------|
| 豆包 | `doubao` | 字节跳动豆包大模型 |
| 千问 | `qwen` | 阿里云千问大模型 |
| 深度求索 | `deepseek` | 深度求索大模型 |

## 项目结构

```
modelapi/
├── app/                    # 应用主目录
│   ├── __init__.py
│   ├── main.py            # 应用入口
│   ├── config.py          # 配置管理
│   ├── api/               # API路由
│   ├── models/            # 数据模型
│   ├── services/          # 业务服务
│   ├── utils/             # 工具函数
│   └── middleware/        # 中间件
├── logs/                  # 日志目录
├── test_py/              # 测试脚本目录
├── test_md/              # 测试文档目录
├── requirements.txt       # Python依赖
├── .env.example          # 配置示例
├── start_redis.bat       # Redis启动脚本
├── start_modelapi.bat    # ModelApi启动脚本
└── start_all.bat         # 一键启动脚本
```

## 开发指南

### 本地开发

1. **创建虚拟环境**
   ```cmd
   python -m venv modelapi-env
   modelapi-env\Scripts\activate
   ```

2. **安装依赖**
   ```cmd
   pip install -r requirements.txt
   ```

3. **启动开发服务器**
   ```cmd
   python -m uvicorn app.main:app --reload
   ```

### 运行测试

```cmd
# 运行所有测试
pytest

# 运行特定测试
pytest test_py/

# 生成覆盖率报告
pytest --cov=app --cov-report=html
```

## 监控和日志

- **健康检查**: `GET /health`
- **监控指标**: `GET /metrics` (Prometheus格式)
- **日志文件**: `logs/app.log`
- **API文档**: `http://localhost:8000/docs`

## 故障排除

### 常见问题

1. **Redis连接失败**
   - 确保Redis服务已启动
   - 检查Redis连接配置

2. **API密钥错误**
   - 检查.env文件中的API密钥配置
   - 确保密钥有效且有足够权限

3. **端口占用**
   - 修改.env中的PORT配置
   - 或停止占用端口的其他服务

### 日志查看

```cmd
# 实时查看日志
type logs\app.log

# PowerShell查看最新日志
Get-Content logs\app.log -Tail 50 -Wait
```

## 许可证

MIT License

## 贡献指南

欢迎提交Issue和Pull Request来改进项目。