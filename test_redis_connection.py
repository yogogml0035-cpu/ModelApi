"""
Redis 连接测试脚本
用于验证 Redis 是否正确安装并可以连接
"""
import redis
import sys

def test_redis_connection():
    """测试 Redis 连接"""
    print("=" * 50)
    print("Redis 连接测试")
    print("=" * 50)
    
    try:
        # 连接 Redis
        print("\n1. 尝试连接 Redis (localhost:6379)...")
        r = redis.Redis(
            host='localhost',
            port=6379,
            db=0,
            decode_responses=True,
            socket_connect_timeout=5
        )
        
        # 测试 PING
        print("2. 测试 PING 命令...")
        response = r.ping()
        if response:
            print("   ✓ PING 成功！Redis 服务正常运行")
        
        # 测试写入
        print("\n3. 测试写入数据...")
        r.set('test_key', 'Hello Redis!')
        print("   ✓ 写入成功！")
        
        # 测试读取
        print("\n4. 测试读取数据...")
        value = r.get('test_key')
        print(f"   ✓ 读取成功！值：{value}")
        
        # 测试删除
        print("\n5. 测试删除数据...")
        r.delete('test_key')
        print("   ✓ 删除成功！")
        
        # 获取 Redis 信息
        print("\n6. 获取 Redis 服务器信息...")
        info = r.info('server')
        print(f"   Redis 版本：{info.get('redis_version', 'Unknown')}")
        print(f"   运行模式：{info.get('redis_mode', 'Unknown')}")
        print(f"   操作系统：{info.get('os', 'Unknown')}")
        
        print("\n" + "=" * 50)
        print("✓ 所有测试通过！Redis 工作正常！")
        print("=" * 50)
        return True
        
    except redis.ConnectionError as e:
        print("\n" + "=" * 50)
        print("✗ 连接失败！")
        print("=" * 50)
        print(f"\n错误信息：{e}")
        print("\n可能的原因：")
        print("1. Redis 服务未启动")
        print("2. Redis 端口不是 6379")
        print("3. Redis 绑定地址不正确")
        print("4. 防火墙阻止连接")
        print("\n解决方法：")
        print("1. 运行 start_redis.bat 启动 Redis")
        print("2. 检查 Redis 配置文件")
        print("3. 确认 Redis 服务状态：Get-Service Redis")
        return False
        
    except redis.TimeoutError as e:
        print("\n" + "=" * 50)
        print("✗ 连接超时！")
        print("=" * 50)
        print(f"\n错误信息：{e}")
        print("\nRedis 服务可能响应缓慢或未正确配置")
        return False
        
    except Exception as e:
        print("\n" + "=" * 50)
        print("✗ 发生未知错误！")
        print("=" * 50)
        print(f"\n错误信息：{e}")
        print(f"错误类型：{type(e).__name__}")
        return False

if __name__ == "__main__":
    success = test_redis_connection()
    sys.exit(0 if success else 1)
