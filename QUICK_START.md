# ModelApi 快速启动和测试指南

## 第一步：启动Redis

打开一个命令行窗口，运行：

```cmd
start_redis.bat
```

或者手动启动：
```cmd
cd C:\redis
redis-server.exe redis.windows.conf
```

## 第二步：启动ModelApi服务

打开另一个命令行窗口，运行：

```cmd
start_modelapi.bat
```

或者手动启动：
```cmd
python app/main.py
```

**预期输出**：
```
============================================================
ModelApi 大模型接口服务
============================================================
正在加载配置...
[OK] 配置验证通过

环境: development
调试模式: False
日志级别: INFO
已启用的提供商: doubao, qwen, deepseek
============================================================
INFO:     Started server process
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8000
```

## 第三步：运行简单测试

打开第三个命令行窗口，运行：

```cmd
python test_api_simple.py
```

## 测试说明

### 基础测试（不需要API密钥）

这些测试会自动运行：

1. **根路径测试** - 测试服务是否启动
2. **健康检查** - 测试系统健康状态
3. **模型列表** - 测试获取支持的模型列表
4. **系统状态** - 测试获取系统运行状态

### LLM功能测试（需要API密钥）

如果您已经配置了API密钥（在.env文件中），可以选择运行：

5. **聊天完成** - 测试非流式对话
6. **流式聊天** - 测试流式对话

## 手动测试API

### 使用浏览器

直接访问：
- http://localhost:8000/ - 查看服务信息
- http://localhost:8000/health - 查看健康状态
- http://localhost:8000/api/v1/models - 查看模型列表
- http://localhost:8000/api/v1/status - 查看系统状态

### 使用curl

```cmd
# 测试根路径
curl http://localhost:8000/

# 测试健康检查
curl http://localhost:8000/health

# 测试模型列表
curl http://localhost:8000/api/v1/models

# 测试聊天完成（需要API密钥）
curl -X POST http://localhost:8000/api/v1/llm/chat ^
  -H "Content-Type: application/json" ^
  -d "{\"model\":\"doubao\",\"prompt\":\"你好\",\"temperature\":0.7,\"max_tokens\":100}"
```

### 使用Python requests

```python
import requests
import json

# 测试根路径
response = requests.get("http://localhost:8000/")
print(json.dumps(response.json(), indent=2, ensure_ascii=False))

# 测试聊天完成
data = {
    "model": "doubao",
    "prompt": "你好，请介绍一下你自己",
    "temperature": 0.7,
    "max_tokens": 100
}
response = requests.post("http://localhost:8000/api/v1/llm/chat", json=data)
print(json.dumps(response.json(), indent=2, ensure_ascii=False))
```

## 常见问题

### 1. 服务启动失败

**错误**: `配置验证失败`

**解决**: 检查.env文件是否存在，并确保至少配置了一个模型提供商的API密钥

```env
# 至少需要配置一个
ARK_API_KEY=your_doubao_api_key
DASHSCOPE_API_KEY=your_qwen_api_key
DEEPSEEK_API_KEY=your_deepseek_api_key
```

### 2. Redis连接失败

**错误**: `Redis连接失败`

**解决**: 
1. 确保Redis已启动
2. 检查Redis端口是否为6379
3. 检查.env中的REDIS_URL配置

### 3. 测试脚本连接失败

**错误**: `请求失败: Connection refused`

**解决**: 
1. 确保ModelApi服务已启动
2. 检查服务是否运行在8000端口
3. 检查防火墙设置

### 4. LLM测试失败

**错误**: `模型调用失败`

**解决**: 
1. 检查API密钥是否正确
2. 检查网络连接
3. 检查API配额是否充足

## API端点说明

### 基础端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/` | GET | 服务根路径，返回基本信息 |
| `/health` | GET | 健康检查 |
| `/api/v1/models` | GET | 获取支持的模型列表 |
| `/api/v1/status` | GET | 获取系统状态 |

### LLM端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/v1/llm/chat` | POST | 非流式聊天完成 |
| `/api/v1/llm/stream` | POST | 流式聊天完成 |

### 请求格式

```json
{
  "model": "doubao",           // 必需: doubao, qwen, deepseek
  "prompt": "你好",            // 必需: 用户提示词
  "temperature": 0.7,          // 可选: 0.0-2.0，默认0.7
  "max_tokens": 100,           // 可选: 最大token数，默认8192
  "timeout": 30                // 可选: 超时时间（秒），默认30
}
```

### 响应格式

```json
{
  "success": true,
  "data": {
    "content": "生成的内容",
    "model": "doubao",
    "usage": {
      "prompt_tokens": 10,
      "completion_tokens": 20,
      "total_tokens": 30
    },
    "response_time": 1.23,
    "from_cache": false
  },
  "message": "请求成功",
  "request_id": "uuid",
  "timestamp": "2026-01-14T14:52:00Z"
}
```

## 下一步

1. 查看完整的API文档：http://localhost:8000/docs
2. 查看配置指南：CONFIG_GUIDE.md
3. 查看测试报告：test_md/task11_completion_summary.md
4. 运行完整测试：python test_py/run_final_checkpoint.py

## 停止服务

1. 在运行ModelApi的窗口按 `Ctrl+C`
2. 在运行Redis的窗口按 `Ctrl+C`

或者直接关闭命令行窗口。
