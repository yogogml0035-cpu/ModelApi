"""
最基础的API测试 - 只测试服务是否启动
"""
import requests

print("=" * 60)
print("测试ModelApi服务")
print("=" * 60)

try:
    # 测试根路径
    print("\n正在连接 http://localhost:8000/ ...")
    response = requests.get("http://localhost:8000/", timeout=5)
    
    if response.status_code == 200:
        data = response.json()
        print("\n[成功] 服务正在运行！")
        print(f"版本: {data.get('version')}")
        print(f"状态: {data.get('status')}")
        print(f"环境: {data.get('environment')}")
        print(f"可用提供商: {', '.join(data.get('providers', []))}")
        
        # 测试健康检查
        print("\n正在测试健康检查...")
        health_response = requests.get("http://localhost:8000/health", timeout=5)
        
        if health_response.status_code == 200:
            print("[成功] 健康检查通过")
        else:
            print(f"[警告] 健康检查返回状态码: {health_response.status_code}")
        
        print("\n" + "=" * 60)
        print("基础测试完成！服务运行正常。")
        print("=" * 60)
        print("\n下一步:")
        print("1. 运行完整测试: python test_api_simple.py")
        print("2. 查看API文档: http://localhost:8000/docs")
        print("3. 查看快速指南: QUICK_START.md")
        
    else:
        print(f"\n[失败] 服务返回错误状态码: {response.status_code}")
        
except requests.exceptions.ConnectionError:
    print("\n[失败] 无法连接到服务")
    print("\n请确保:")
    print("1. Redis已启动: start_redis.bat")
    print("2. ModelApi已启动: python app/main.py")
    print("3. 服务运行在 http://localhost:8000")
    
except requests.exceptions.Timeout:
    print("\n[失败] 连接超时")
    print("服务可能正在启动，请稍后再试")
    
except Exception as e:
    print(f"\n[失败] 发生错误: {e}")

print()
