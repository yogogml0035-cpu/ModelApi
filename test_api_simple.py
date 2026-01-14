"""
最简单的API测试脚本
用于快速测试ModelApi服务是否正常运行
"""
import requests
import json

# 配置
BASE_URL = "http://localhost:8000"

def print_section(title):
    """打印分隔线"""
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)

def test_root():
    """测试根路径"""
    print_section("测试1: 根路径 /")
    
    try:
        response = requests.get(f"{BASE_URL}/")
        print(f"状态码: {response.status_code}")
        print(f"响应内容:")
        print(json.dumps(response.json(), indent=2, ensure_ascii=False))
        
        if response.status_code == 200:
            print("[PASS] 根路径测试通过")
            return True
        else:
            print("[FAIL] 根路径测试失败")
            return False
    except Exception as e:
        print(f"[FAIL] 请求失败: {e}")
        print("提示: 请确保服务已启动 (python app/main.py)")
        return False

def test_health():
    """测试健康检查"""
    print_section("测试2: 健康检查 /health")
    
    try:
        response = requests.get(f"{BASE_URL}/health")
        print(f"状态码: {response.status_code}")
        print(f"响应内容:")
        print(json.dumps(response.json(), indent=2, ensure_ascii=False))
        
        if response.status_code == 200:
            print("[PASS] 健康检查通过")
            return True
        else:
            print("[FAIL] 健康检查失败")
            return False
    except Exception as e:
        print(f"[FAIL] 请求失败: {e}")
        return False

def test_models():
    """测试模型列表"""
    print_section("测试3: 模型列表 /api/v1/models")
    
    try:
        response = requests.get(f"{BASE_URL}/api/v1/models")
        print(f"状态码: {response.status_code}")
        print(f"响应内容:")
        print(json.dumps(response.json(), indent=2, ensure_ascii=False))
        
        if response.status_code == 200:
            print("[PASS] 模型列表获取成功")
            return True
        else:
            print("[FAIL] 模型列表获取失败")
            return False
    except Exception as e:
        print(f"[FAIL] 请求失败: {e}")
        return False

def test_status():
    """测试系统状态"""
    print_section("测试4: 系统状态 /api/v1/status")
    
    try:
        response = requests.get(f"{BASE_URL}/api/v1/status")
        print(f"状态码: {response.status_code}")
        print(f"响应内容:")
        print(json.dumps(response.json(), indent=2, ensure_ascii=False))
        
        if response.status_code == 200:
            print("[PASS] 系统状态获取成功")
            return True
        else:
            print("[FAIL] 系统状态获取失败")
            return False
    except Exception as e:
        print(f"[FAIL] 请求失败: {e}")
        return False

def test_chat_completion():
    """测试聊天完成（非流式）"""
    print_section("测试5: 聊天完成 /api/v1/llm/chat")
    
    # 准备请求数据
    data = {
        "model": "doubao",  # 可以改为 qwen 或 deepseek
        "prompt": "你好，请介绍一下你自己",
        "temperature": 0.7,
        "max_tokens": 100
    }
    
    print(f"请求数据:")
    print(json.dumps(data, indent=2, ensure_ascii=False))
    
    try:
        response = requests.post(
            f"{BASE_URL}/api/v1/llm/chat",
            json=data,
            timeout=30
        )
        print(f"\n状态码: {response.status_code}")
        print(f"响应内容:")
        print(json.dumps(response.json(), indent=2, ensure_ascii=False))
        
        if response.status_code == 200:
            result = response.json()
            if result.get("success"):
                print("[PASS] 聊天完成测试通过")
                print(f"生成内容: {result['data']['content'][:100]}...")
                return True
            else:
                print(f"[FAIL] 请求失败: {result.get('message')}")
                return False
        else:
            print("[FAIL] 聊天完成测试失败")
            return False
    except Exception as e:
        print(f"[FAIL] 请求失败: {e}")
        return False

def test_chat_stream():
    """测试流式聊天"""
    print_section("测试6: 流式聊天 /api/v1/llm/stream")
    
    # 准备请求数据
    data = {
        "model": "doubao",  # 可以改为 qwen 或 deepseek
        "prompt": "请用一句话介绍Python",
        "temperature": 0.7,
        "max_tokens": 50
    }
    
    print(f"请求数据:")
    print(json.dumps(data, indent=2, ensure_ascii=False))
    
    try:
        response = requests.post(
            f"{BASE_URL}/api/v1/llm/stream",
            json=data,
            stream=True,
            timeout=30
        )
        
        print(f"\n状态码: {response.status_code}")
        
        if response.status_code == 200:
            print("接收流式响应:")
            print("-" * 60)
            
            chunk_count = 0
            for line in response.iter_lines():
                if line:
                    line_str = line.decode('utf-8')
                    if line_str.startswith('data: '):
                        data_str = line_str[6:]  # 去掉 'data: ' 前缀
                        if data_str.strip() and data_str != '[DONE]':
                            try:
                                chunk_data = json.loads(data_str)
                                if chunk_data.get('type') == 'chunk':
                                    print(chunk_data.get('content', ''), end='', flush=True)
                                    chunk_count += 1
                                elif chunk_data.get('type') == 'done':
                                    print(f"\n\n[完成] 共接收 {chunk_count} 个数据块")
                                    print(f"Token使用: {chunk_data.get('usage')}")
                            except json.JSONDecodeError:
                                pass
            
            print("-" * 60)
            print("[PASS] 流式聊天测试通过")
            return True
        else:
            print("[FAIL] 流式聊天测试失败")
            return False
    except Exception as e:
        print(f"[FAIL] 请求失败: {e}")
        return False

def main():
    """主函数"""
    print("\n" + "=" * 60)
    print("  ModelApi 服务简单测试")
    print("=" * 60)
    print(f"目标服务: {BASE_URL}")
    print("=" * 60)
    
    results = []
    
    # 运行测试
    results.append(("根路径", test_root()))
    results.append(("健康检查", test_health()))
    results.append(("模型列表", test_models()))
    results.append(("系统状态", test_status()))
    
    # 询问是否测试LLM功能（需要真实的API密钥）
    print("\n" + "=" * 60)
    print("注意: 以下测试需要真实的API密钥配置")
    print("如果您还没有配置API密钥，这些测试会失败")
    print("=" * 60)
    
    user_input = input("\n是否继续测试LLM功能? (y/n): ").strip().lower()
    
    if user_input == 'y':
        results.append(("聊天完成", test_chat_completion()))
        results.append(("流式聊天", test_chat_stream()))
    
    # 打印总结
    print("\n" + "=" * 60)
    print("  测试总结")
    print("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "[PASS]" if result else "[FAIL]"
        print(f"{status} {name}")
    
    print("-" * 60)
    print(f"总计: {passed}/{total} 通过")
    print("=" * 60)
    
    if passed == total:
        print("\n[SUCCESS] 所有测试通过！服务运行正常。")
    else:
        print(f"\n[WARNING] {total - passed} 个测试失败，请检查服务配置。")

if __name__ == "__main__":
    main()
