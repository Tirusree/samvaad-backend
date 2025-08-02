# user_auth.py - The Final, Complete, and Working Version
import os
import json
import uuid

from datetime import datetime
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel

def load_users_db():
    """Load users database from JSON file"""
    if not os.path.exists(USERS_DB_FILE):
        return {}
    try:
        with open(USERS_DB_FILE, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return {}

def save_users_db(db: dict):
    """Save users database to JSON file"""
    with open(USERS_DB_FILE, "w") as f:
        json.dump(db, f, indent=4)

# --- Configuration ---
SECRET_KEY = "a_very_secret_key_that_should_be_in_an_env_file"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 # 24 hours
USERS_DB_FILE = "users_db.json"

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")

# --- Pydantic Models ---
class UserCreate(BaseModel):
    username: str
    password: str

class UserLogin(BaseModel):
    username: str
    password: str

# --- User Authentication Class ---
class UserAuth:
    def __init__(self):
        self.users_db = self._load_users()

    def _load_users(self):
        if not os.path.exists(USERS_DB_FILE):
            return {}
        try:
            with open(USERS_DB_FILE, "r") as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            return {}

    def _save_users(self):
        with open(USERS_DB_FILE, "w") as f:
            json.dump(self.users_db, f, indent=4)

    def verify_password(self, plain_password, hashed_password):
        return pwd_context.verify(plain_password, hashed_password)

    def get_password_hash(self, password):
        return pwd_context.hash(password)

    def register_user(self, username, password):
        if username in self.users_db:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Username already exists")
        self.users_db[username] = {
            "hashed_password": self.get_password_hash(password),
            "partner_name": "Assistant", # Default name on registration
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        self._save_users()
        return {"success": True, "message": "User registered successfully"}

    def login_user(self, username, password):
        user = self.users_db.get(username)
        if not user or not self.verify_password(password, user["hashed_password"]):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect username or password")
        access_token = self.create_access_token(data={"sub": username})
        return {
            "success": True,
            "access_token": access_token,
            "token_type": "bearer",
            "username": username,
            "partner_name": user.get("partner_name", "Assistant"),
        }

    def create_access_token(self, data: dict):
        to_encode = data.copy()
        expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        to_encode.update({"exp": expire})
        return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

    # --- NEW FUNCTION TO SYNCHRONIZE THE NAME ---
    def set_partner_name(self, username: str, new_name: str):
        if username not in self.users_db:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        self.users_db[username]["partner_name"] = new_name
        self._save_users()
        return {"success": True, "message": f"Partner name updated to {new_name}"}

# --- Helper function to instantiate the class ---
def create_user_auth_instance():
    return UserAuth()

# --- Helper functions for use in main.py ---
def verify_token(token: str = Depends(oauth2_scheme)):
    credentials_exception = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Could not validate credentials")
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: Optional[str] = payload.get("sub")
        if username is None:
            raise credentials_exception
        return username
    except JWTError:
        raise credentials_exception

def get_partner_name(username: str):
    auth_instance = UserAuth()
    user_data = auth_instance.users_db.get(username)
    return user_data.get("partner_name", "Assistant") if user_data else "Assistant"
def add_memory(username: str, memory_content: str):
    """Add a new memory for the user"""
    users_db = load_users_db()
    
    if username not in users_db:
        return False
    
    # Initialize memories list if it doesn't exist
    if 'memories' not in users_db[username]:
        users_db[username]['memories'] = []
    
    # Create memory entry
    memory_entry = {
        "id": str(uuid.uuid4())[:8],  # Short unique ID
        "content": memory_content,
        "timestamp": datetime.now().isoformat(),
        "tags": extract_tags(memory_content)
    }
    
    users_db[username]['memories'].append(memory_entry)
    save_users_db(users_db)
    return memory_entry
def delete_memory(username: str, memory_content: str):
    """Delete a specific memory for the user based on content matching"""
    users_db = load_users_db()
    
    if username not in users_db or 'memories' not in users_db[username]:
        return False
    
    # Find and remove memories that match the content (partial matching)
    original_count = len(users_db[username]['memories'])
    users_db[username]['memories'] = [
        memory for memory in users_db[username]['memories']
        if not any(keyword in memory['content'].lower() for keyword in memory_content.lower().split())
    ]
    
    deleted_count = original_count - len(users_db[username]['memories'])
    
    if deleted_count > 0:
        save_users_db(users_db)
        return deleted_count
    
    return 0

def delete_memory_by_id(username: str, memory_id: str):
    """Delete a specific memory by ID"""
    users_db = load_users_db()
    
    if username not in users_db or 'memories' not in users_db[username]:
        return False
    
    original_memories = users_db[username]['memories']
    users_db[username]['memories'] = [
        memory for memory in original_memories if memory['id'] != memory_id
    ]
    
    if len(users_db[username]['memories']) < len(original_memories):
        save_users_db(users_db)
        return True
    
    return False

def get_user_memories(username: str):
    """Get all memories for the user"""
    users_db = load_users_db()
    
    if username not in users_db:
        return []
    
    return users_db[username].get('memories', [])

def extract_tags(content: str):
    """Simple tag extraction from memory content"""
    content_lower = content.lower()
    tags = []
    
    # Family-related keywords
    family_keywords = ['father', 'mother', 'sister', 'brother', 'family', 'dad', 'mom']
    if any(keyword in content_lower for keyword in family_keywords):
        tags.append('family')
    
    # Location-related keywords
    location_keywords = ['lives', 'staying', 'located', 'city', 'place']
    if any(keyword in content_lower for keyword in location_keywords):
        tags.append('location')
    
    # Preference-related keywords
    preference_keywords = ['prefer', 'like', 'love', 'favorite', 'enjoy']
    if any(keyword in content_lower for keyword in preference_keywords):
        tags.append('preferences')
    
    return tags