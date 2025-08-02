# main.py ─ SamVaad Partner API  ✅ 2025-07-26

import os
import shutil
import logging
from datetime import datetime
from typing import Optional, List

# FastAPI imports
from fastapi import (
    FastAPI,
    HTTPException,
    Depends,
    UploadFile,
    File,
    status
)
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Updated imports for segregated architecture
from meeting_rag import MeetingRAG
from llm_controller import LLMController
from conversation_manager import ConversationManager

# Single consolidated import from user_auth (NO DUPLICATES)
from user_auth import (
    create_user_auth_instance,
    verify_token,
    get_partner_name,
    UserCreate,
    UserLogin,
    add_memory,
    get_user_memories,
    delete_memory,
    delete_memory_by_id,
    load_users_db,
    save_users_db
)

# --------------------------------------------------------------------------
# FastAPI App + CORS
# --------------------------------------------------------------------------
app = FastAPI(title="SamVaad Partner API", version="3.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for development
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --------------------------------------------------------------------------
# Core singletons - Initialize components once
# --------------------------------------------------------------------------
user_auth = create_user_auth_instance()
meeting_rag = MeetingRAG()
llm_controller = LLMController()
conversation_manager = ConversationManager(meeting_rag, llm_controller)

# --------------------------------------------------------------------------
# Pydantic models
# --------------------------------------------------------------------------
class QueryRequest(BaseModel):
    query: str
    history: Optional[List[dict]] = []

class PartnerNameUpdate(BaseModel):
    partner_name: str

class ChatRequest(BaseModel):
    message: str
    partner_name: str = "Assistant"

# --------------------------------------------------------------------------
# Auth Endpoints
# --------------------------------------------------------------------------
@app.post("/auth/register")
async def register(user: UserCreate):
    return user_auth.register_user(user.username, user.password)

@app.post("/auth/login")
async def login(user: UserLogin):
    return user_auth.login_user(user.username, user.password)

@app.put("/user/partner-name")
async def update_partner_name(
    payload: PartnerNameUpdate,
    current_user: str = Depends(verify_token)
):
    return user_auth.set_partner_name(current_user, payload.partner_name)

# --------------------------------------------------------------------------
# List Uploaded Files
# --------------------------------------------------------------------------
@app.get("/meetings/list")
async def list_meeting_files(
    current_user: str = Depends(verify_token)
):
    root = f"users/{current_user}/meetings"
    if not os.path.isdir(root):
        return {"meetings": []}

    files = []
    for fname in os.listdir(root):
        path = os.path.join(root, fname)
        if os.path.isfile(path):
            files.append({
                "filename": fname,
                "size": os.path.getsize(path),
                "created": datetime.fromtimestamp(
                    os.path.getctime(path)
                ).isoformat(),
            })

    files.sort(key=lambda x: x["created"], reverse=True)
    return {"meetings": files}

# --------------------------------------------------------------------------
# Upload (max 25 MB)
# --------------------------------------------------------------------------
MAX_UPLOAD = 25 * 1024 * 1024  # 25 MB

@app.post("/meetings/upload")
async def upload_meeting_file(
    file: UploadFile = File(...),
    current_user: str = Depends(verify_token)
):
    if file.size and file.size > MAX_UPLOAD:
        raise HTTPException(
            status_code=413,
            detail="File exceeds 25 MB limit"
        )

    user_dir = f"users/{current_user}/meetings"
    os.makedirs(user_dir, exist_ok=True)
    dst = os.path.join(user_dir, file.filename)

    if os.path.exists(dst):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"'{file.filename}' already exists – delete first or rename."
        )

    with open(dst, "wb") as buf:
        buf.write(await file.read())

    result = meeting_rag.ingest_document(dst, current_user)
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("message"))

    return {
        "success": True,
        "filename": file.filename,
        "detail": "File processed."
    }

# --------------------------------------------------------------------------
# Query Documents (Legacy endpoint - keeping for compatibility)
# --------------------------------------------------------------------------
@app.post("/meetings/query")
async def query_meetings(
    payload: QueryRequest,
    current_user: str = Depends(verify_token)
):
    partner = get_partner_name(current_user)
    try:
        return conversation_manager.route_query(
            query=payload.query,
            user_id=current_user,
            user_name=current_user,
            partner_name=partner
        )
    except Exception as exc:
        logging.exception("RAG failure")
        raise HTTPException(status_code=500, detail=str(exc))

# --------------------------------------------------------------------------
# Delete a File
# --------------------------------------------------------------------------
@app.delete("/meetings/delete/{filename:path}")
async def delete_meeting_file(
    filename: str,
    current_user: str = Depends(verify_token)
):
    meetings_dir = f"users/{current_user}/meetings"
    file_path = os.path.join(meetings_dir, filename)

    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="File not found")

    try:
        # 1. Remove from ChromaDB FIRST
        db_dir = f"users/{current_user}/vectorstore"
        if os.path.exists(db_dir):
            import chromadb
            client = chromadb.PersistentClient(path=db_dir)
            collection_name = f"user_{current_user}_meetings"
            
            try:
                collection = client.get_collection(name=collection_name)
                
                # Find and delete all embeddings for this file
                # The IDs follow pattern: {user_id}_{filename}_{chunk_index}
                results = collection.get()
                ids_to_delete = [
                    doc_id for doc_id in results['ids'] 
                    if filename in doc_id
                ]
                
                if ids_to_delete:
                    collection.delete(ids=ids_to_delete)
                    print(f"🗑️ Removed {len(ids_to_delete)} embeddings for {filename}")
                else:
                    print(f"⚠️ No embeddings found for {filename}")
                    
            except Exception as chroma_error:
                print(f"ChromaDB cleanup error: {chroma_error}")
                # Continue with file deletion even if ChromaDB cleanup fails

        # 2. Remove physical file
        os.remove(file_path)
        print(f"🗑️ Deleted physical file: {filename}")

        return {
            "success": True,
            "message": f"File '{filename}' and all associated embeddings deleted successfully."
        }
        
    except Exception as e:
        logging.error(f"File deletion error: {str(e)}")
        raise HTTPException(
            status_code=500, 
            detail=f"Failed to delete file: {str(e)}"
        )

# --------------------------------------------------------------------------
# Chat Endpoint - Clean segregated version
# --------------------------------------------------------------------------
@app.post("/chat")
async def chat_endpoint(
    request: ChatRequest, 
    current_user: str = Depends(verify_token)
):
    try:
        partner = get_partner_name(current_user) or request.partner_name
        
        # Use the conversation manager for all query routing
        result = conversation_manager.route_query(
            query=request.message,
            user_id=current_user,
            user_name=current_user,
            partner_name=partner
        )
        
        return {
            "response": result["response"],
            "message": result["response"],
            "status": "success"
        }
        
    except Exception as e:
        logging.exception("Chat endpoint error")
        raise HTTPException(
            status_code=500, 
            detail=f"Chat error: {str(e)}"
        )

# --------------------------------------------------------------------------
# Memory Endpoints
# --------------------------------------------------------------------------
@app.post("/user/memory/add")
async def add_user_memory(
    memory_data: dict,
    current_user: str = Depends(verify_token)
):
    try:
        memory_content = memory_data.get('content', '').strip()
        
        if not memory_content:
            raise HTTPException(status_code=400, detail="Memory content cannot be empty")
        
        memory_entry = add_memory(current_user, memory_content)
        
        if memory_entry:
            return {
                "success": True, 
                "message": "Memory added successfully",
                "memory": memory_entry
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to add memory")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error adding memory: {str(e)}")

@app.get("/user/memory")
async def get_memories(current_user: str = Depends(verify_token)):
    try:
        memories = get_user_memories(current_user)
        return {
            "success": True,
            "memories": memories,
            "count": len(memories)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving memories: {str(e)}")
    
@app.delete("/user/memory/delete")
async def delete_user_memory(
    memory_data: dict,
    current_user: str = Depends(verify_token)
):
    try:
        memory_content = memory_data.get('content', '').strip()
        memory_id = memory_data.get('id', '').strip()
        
        if memory_id:
            success = delete_memory_by_id(current_user, memory_id)
            if success:
                return {"success": True, "message": "Memory deleted successfully"}
        elif memory_content:
            deleted_count = delete_memory(current_user, memory_content)
            if deleted_count > 0:
                return {"success": True, "message": f"Deleted {deleted_count} memory(ies)"}
        
        return {"success": False, "message": "Memory not found"}
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error deleting memory: {str(e)}")
    
@app.delete("/user/memory/clear-all")
async def clear_all_memories(current_user: str = Depends(verify_token)):
    try:
        users_db = load_users_db()
        if current_user in users_db:
            users_db[current_user]['memories'] = []
            save_users_db(users_db)
            return {"success": True, "message": "All memories cleared successfully"}
        return {"success": False, "message": "User not found"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error clearing memories: {str(e)}")
