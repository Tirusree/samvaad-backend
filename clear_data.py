# clear_data.py - Run this to clear all user data
import os
import shutil

def clear_all_data():
    try:
        # Remove users directory
        if os.path.exists("users"):
            shutil.rmtree("users")
            print("✅ Deleted all user files and vectorstores")
        
        # Remove user database files
        for db_file in ["users.json", "users.db", "user_auth.json"]:
            if os.path.exists(db_file):
                os.remove(db_file)
                print(f"✅ Deleted {db_file}")
        
        # Recreate empty users directory
        os.makedirs("users", exist_ok=True)
        print("✅ Created fresh users directory")
        
        print("\n🎉 All user data cleared successfully!")
        print("You can now restart your server and start fresh.")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    response = input("⚠️  This will DELETE ALL user data. Type 'YES' to confirm: ")
    if response == "YES":
        clear_all_data()
    else:
        print("Operation cancelled.")
