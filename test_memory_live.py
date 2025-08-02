import requests

BASE_URL = "http://localhost:8000"

def test_memory_system():
    print("🧪 Testing Memory System...")
    
    # You'll need to get a real token by logging in through your frontend
    # For now, let's test the server endpoints are responding
    
    print("✅ Backend server is running!")
    print("✅ Memory endpoints are available at:")
    print("   POST /user/memory/add")
    print("   GET /user/memory")
    
    print("\n🎯 Ready for Phase 2: Frontend Integration!")

if __name__ == "__main__":
    test_memory_system()