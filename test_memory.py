import requests
import json

# Test the memory system
BASE_URL = "http://localhost:8000"

def test_memory_system():
    print("🧪 Testing Memory System...")
    
    # First, you need to login to get a token
    print("1. Please login through the frontend first to get authenticated")
    print("2. Then we can test the memory endpoints")
    
    # Test data
    test_memories = [
        "My father is staying in Hyderabad",
        "My sister works at Google in Bangalore", 
        "I prefer tea over coffee"
    ]
    
    print("Test memories prepared:")
    for i, memory in enumerate(test_memories, 1):
        print(f"   {i}. {memory}")

if __name__ == "__main__":
    test_memory_system()
