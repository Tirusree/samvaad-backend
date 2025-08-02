# meeting_rag.py – Simplified Core RAG Operations Only

import os
import pandas as pd
from dotenv import load_dotenv

from langchain_community.document_loaders import (
    PyPDFLoader, TextLoader, Docx2txtLoader, PDFPlumberLoader
)
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
import chromadb
from langchain.schema import Document

load_dotenv()

class MeetingRAG:
    def __init__(self):
        self.embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
        self.text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)

    def _load_excel_advanced(self, file_path):
        """Load Excel, handling multi-row headers, merged cells, and extracting tables."""
        import openpyxl
        all_docs = []
        try:
            wb = openpyxl.load_workbook(file_path, data_only=True, read_only=True)
            for sheet in wb.worksheets:
                if sheet.sheet_state != 'visible':
                    continue

                data = sheet.values
                rows = list(data)
                if not rows or len(rows) < 2:
                    continue

                # Auto-detect header logic
                header_rows = []
                for i, row in enumerate(rows[:5]):
                    non_empty_count = sum(1 for cell in row if cell is not None and str(cell).strip())
                    if non_empty_count > len(row) * 0.3:
                        header_rows.append((i, row))
                
                if not header_rows:
                    continue

                header_idx, header_content = header_rows[-1]
                headers = [str(h).strip() for h in header_content]
                
                df = pd.DataFrame(rows[header_idx + 1:], columns=headers)
                df = df.dropna(how='all').fillna('')
                
                sheet_content = f"Sheet: {sheet.title}\n"
                sheet_content += df.to_string(index=False)
                
                doc = Document(
                    page_content=sheet_content,
                    metadata={"source": file_path, "sheet": sheet.title, "type": "excel"}
                )
                all_docs.append(doc)
                
        except Exception as e:
            print(f"Excel loading error: {e}")
            
        return all_docs if all_docs else None

    def get_loader_and_documents(self, file_path):
        """Load documents based on file extension"""
        _, ext = os.path.splitext(file_path.lower())
        try:
            if ext in ('.txt', '.md', '.py', '.r', '.js', '.html', '.css'):
                return TextLoader(file_path, encoding='utf-8').load()
            if ext == '.pdf':
                return PDFPlumberLoader(file_path).load()
            if ext == '.docx':
                return Docx2txtLoader(file_path).load()
            if ext in ('.xls', '.xlsx'):
                return self._load_excel_advanced(file_path)
        except Exception as e:
            print(f"Failed to load document {file_path}: {e}")
        return None

    def ingest_document(self, file_path, user_id):
        """Ingest a document into the user's vectorstore"""
        print(f"🔄 Ingesting '{os.path.basename(file_path)}' for user '{user_id}'...")
        docs = self.get_loader_and_documents(file_path)
        if not docs:
            return {"success": False, "message": "Unsupported file type or read error."}
        
        print(f"⤵️  Sample embedded text:\n", docs[0].page_content[:400].replace("\n", " ").strip(), "\n")
        
        chunks = self.text_splitter.split_documents(docs)
        if not chunks:
            return {"success": True, "message": "File contained no extractable text."}
        
        db_dir = f"users/{user_id}/vectorstore"
        os.makedirs(db_dir, exist_ok=True)

        client = chromadb.PersistentClient(path=db_dir)
        collection_name = f"user_{user_id}_meetings"
        coll = client.get_or_create_collection(name=collection_name)
        
        ids = [f"{user_id}_{os.path.basename(file_path)}_{i}" for i, _ in enumerate(chunks)]
        
        coll.add(
            documents=[c.page_content for c in chunks],
            metadatas=[c.metadata for c in chunks],
            ids=ids
        )
        
        print(f"✅ Document '{os.path.basename(file_path)}' ingested successfully for user '{user_id}'.")
        return {"success": True, "message": f"Document ingested with {len(chunks)} chunks."}

    def list_uploaded_files(self, user_id):
        """List all uploaded files for a user"""
        mdir = f"users/{user_id}/meetings"
        if not os.path.exists(mdir):
            return {"response": "You haven't uploaded any files yet.", "sources": []}
        
        files = sorted(f for f in os.listdir(mdir) if os.path.isfile(os.path.join(mdir, f)))
        if not files:
            return {"response": "You haven't uploaded any files yet.", "sources": []}
        
        file_list = "\n".join(f"• {file}" for file in files)
        return {
            "response": f"I have access to {len(files)} document(s) that you've uploaded:\n\n{file_list}\n\nYou can ask me questions about any of these documents and I'll help you analyze their content!",
            "sources": files
        }

    def route_query(self, query, history, user_id, user_name, partner_name):
        """Legacy method for backward compatibility - routes to conversation manager"""
        # This method is kept for compatibility with existing /meetings/query endpoint
        # In the new architecture, conversation_manager handles routing
        
        # For now, return a basic response directing to use the chat endpoint
        return {
            "response": "Please use the main chat interface for document queries. This endpoint is deprecated.",
            "sources": ["System"]
        }
