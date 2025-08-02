# conversation_manager.py - Memory and Query Routing

import os
import logging
import random
from typing import List, Dict, Any

class ConversationManager:
    def __init__(self, rag_engine, llm_controller):
        self.rag = rag_engine
        self.llm_controller = llm_controller
        
        # Define keywords for different query types
        self.memory_keywords = [
            'remember that', "don't forget", 'please remember', 'save this note', 
            'update your memory', 'store this', 'note that'
        ]
        
        self.memory_retrieval_keywords = [
            "what do you remember", "what's in your memory", "personal memories",
            "what have i told you", "whats in your memory", "what's in memory"
        ]
        
        self.capability_keywords = [
            "what can you do", "how do you work", "capabilities",
            "what all you can do", "your functions", "how can you help"
        ]
        
        self.files_keywords = [
            "what files", "which files", "list files", "uploaded files",
            "files you can access", "what are the files", "what documents",
            "documents uploaded", "what do you have", "how many files",
            "how many documents", "files you have", "documents you have",
            "total files", "count files", "number of files", "number of documents"
        ]
        
        self.out_of_scope_responses = [
            "I'm designed to answer from your uploaded files and saved memories. Try asking about those, or upload something I can read.",
            "I can help best with what I've been given—your documents and memories. Please ask about those or add a file for me to reference.",
            "This seems outside what I know. I only answer from your uploads and personal memory. Want to upload a file or re-ask based on those?",
            "For accuracy, I only respond using your files and memory. Please rephrase using those sources, or upload a document."
        ]
        
        self.general_knowledge_keywords = [
            "who is", "what is", "when did", "where is", "how to", "tell me about",
            "explain", "definition of", "history of", "latest news", "weather"
        ]

    def route_query(self, query: str, user_id: str, user_name: str, partner_name: str) -> Dict[str, Any]:
        """Main query routing function - decides how to handle each query"""
        
        query_lower = query.lower().strip()
        
        try:
            # 1. Handle explicit memory storage requests FIRST
            if any(keyword in query_lower for keyword in self.memory_keywords):
                return self.handle_memory_storage(query, user_id)
            
            # 2. Handle memory retrieval requests
            if any(keyword in query_lower for keyword in self.memory_retrieval_keywords):
                return self.handle_memory_retrieval(user_id, partner_name, user_name)
            
            # 3. Handle capability/help questions
            if any(keyword in query_lower for keyword in self.capability_keywords):
                return self.handle_capability_query(partner_name)
            
            # 4. Handle file listing requests
            if any(keyword in query_lower for keyword in self.files_keywords):
                return self.handle_file_listing(user_id)
            
            # 5. Everything else goes to document query
            return self.handle_document_query(query, user_id, user_name, partner_name)
            
        except Exception as e:
            logging.error(f"Conversation routing error: {str(e)}")
            return {
                "response": f"I encountered an error processing your request: {str(e)}",
                "sources": ["System Error"]
            }

    def handle_memory_storage(self, query: str, user_id: str) -> Dict[str, Any]:
        """Handle requests to store memories"""
        try:
            from user_auth import add_memory
            
            # Extract what to remember
            query_lower = query.lower()
            memory_content = ""
            
            for keyword in self.memory_keywords:
                if keyword in query_lower:
                    # Extract everything after the keyword
                    start_idx = query_lower.find(keyword) + len(keyword)
                    memory_content = query[start_idx:].strip()
                    break
            
            if memory_content:
                result = add_memory(user_id, memory_content)
                if result:
                    return {
                        "response": f"Got it! I've remembered: {memory_content}",
                        "sources": ["Memory Storage"]
                    }
                else:
                    return {
                        "response": "I had trouble storing that memory. Please try again.",
                        "sources": ["Memory Storage"]
                    }
            else:
                return {
                    "response": "I didn't understand what you want me to remember. Please use phrases like 'remember that...' or 'please remember...'",
                    "sources": ["Memory Storage"]
                }
                
        except Exception as e:
            logging.error(f"Memory storage error: {str(e)}")
            return {
                "response": f"Memory storage error: {str(e)}",
                "sources": ["Memory Storage"]
            }

    def handle_memory_retrieval(self, user_id: str, partner_name: str, user_name: str) -> Dict[str, Any]:
        """Handle requests to retrieve stored memories"""
        try:
            from user_auth import get_user_memories
            
            memories = get_user_memories(user_id)
            if memories and len(memories) > 0:
                memory_list = "\n".join(f"• {m['content']}" for m in memories)
                return {
                    "response": f"Here's what I remember about you:\n\n{memory_list}",
                    "sources": ["Personal Memory"]
                }
            else:
                return {
                    "response": "I don't have any personal memories stored yet. You can tell me things to remember by saying 'remember that...'",
                    "sources": ["Personal Memory"]
                }
                
        except Exception as e:
            logging.error(f"Memory retrieval error: {str(e)}")
            return {
                "response": f"Error accessing memories: {str(e)}",
                "sources": ["Personal Memory"]
            }

    def handle_capability_query(self, partner_name: str) -> Dict[str, Any]:
        """Handle questions about capabilities"""
        return {
            "response": (
                f"I'm {partner_name}, and I can:\n\n"
                "📄 **Document Analysis**: Upload PDFs, Excel, Word, or text files and I'll analyze them with precise citations\n"
                "🧠 **Memory Storage**: Tell me 'remember that...' and I'll store personal information\n"
                "💬 **Contextual Conversations**: I remember our past conversations and your preferences\n"
                "🔍 **Accurate Responses**: I only use information from your documents - no hallucinations\n"
                "📋 **File Management**: I can list and help you work with your uploaded documents\n\n"
                "I always cite my sources and only use information from your uploaded documents or stored memories."
            ),
            "sources": ["Self-Knowledge"]
        }

    def handle_file_listing(self, user_id: str) -> Dict[str, Any]:
        """Handle requests to list uploaded files"""
        try:
            return self.rag.list_uploaded_files(user_id)
        except Exception as e:
            logging.error(f"File listing error: {str(e)}")
            return {
                "response": f"Error listing files: {str(e)}",
                "sources": ["File System"]
            }

    def handle_document_query(self, query: str, user_id: str, user_name: str, partner_name: str) -> Dict[str, Any]:
        """Handle document-based queries with enhanced retrieval and citation"""
        try:
            # Check if this is a general knowledge question first
            if self.is_general_knowledge_query(query):
                return {
                    "response": random.choice(self.out_of_scope_responses),
                    "sources": ["Scope Guidance"]
                }
            
            # First, retrieve relevant documents
            context, sources = self.retrieve_documents(query, user_id)
            
            if not context:
                return {
                    "response": "I don't have any relevant documents to answer your question. Please upload some files first.",
                    "sources": []
                }
            
            # Generate response using LLM controller
            response_text = self.llm_controller.generate_document_response(
                query=query,
                context=context, 
                sources=sources,
                partner_name=partner_name,
                user_name=user_name
            )
            
            # Validate response has proper citations
            validated_response = self.llm_controller.validate_response(response_text, sources)
            
            return {
                "response": validated_response,
                "sources": sources
            }
            
        except Exception as e:
            logging.error(f"Document query error: {str(e)}")
            return {
                "response": f"I encountered an error while processing your document query: {str(e)}",
                "sources": ["System Error"]
            }

    def is_general_knowledge_query(self, query: str) -> bool:
        """Simple check to see if this looks like a general knowledge question"""
        query_lower = query.lower().strip()
        
        # Check for general knowledge patterns
        if any(keyword in query_lower for keyword in self.general_knowledge_keywords):
            return True
        
        # Check for common question starters
        if query_lower.startswith(("what is ", "who is ", "when was ", "where is ", "how to ")):
            return True
        
        return False

    def retrieve_documents(self, query: str, user_id: str) -> tuple:
        """Retrieve relevant documents from the RAG system"""
        try:
            import chromadb
            from langchain_chroma import Chroma
            
            context, sources = "", []
            db_dir = f"users/{user_id}/vectorstore"
            
            if os.path.exists(db_dir):
                client = chromadb.PersistentClient(path=db_dir)
                collection_name = f"user_{user_id}_meetings"
                
                db = Chroma(
                    client=client,
                    collection_name=collection_name,
                    embedding_function=self.rag.embeddings
                )
                
                # Retrieve more documents for better context
                retriever = db.as_retriever(search_kwargs={"k": 20})
                docs = retriever.invoke(query)

                if docs:
                    # Enhanced document prioritization
                    prioritized_docs = self.prioritize_documents(query, docs)
                    
                    # Take top 10 most relevant chunks
                    top_docs = prioritized_docs[:10]
                    
                    context = "\n\n---DOCUMENT SECTION---\n".join(
                        f"From {os.path.basename(d.metadata.get('source', 'Unknown'))}:\n{d.page_content}" 
                        for d in top_docs
                    )
                    
                    sources = list(set(os.path.basename(d.metadata.get('source', 'Unknown')) for d in top_docs))
            
            return context, sources
            
        except Exception as e:
            logging.error(f"Document retrieval error: {str(e)}")
            return "", []

    def prioritize_documents(self, query: str, docs) -> List:
        """Enhanced document prioritization with better relevance scoring"""
        query_lower = query.lower()
        query_words = set(query_lower.split())
        
        scored_docs = []
        for doc in docs:
            score = 0
            content_lower = doc.page_content.lower()
            source_name = os.path.basename(doc.metadata.get('source', '')).lower()
            
            # Exact phrase matching (highest priority)
            if query_lower in content_lower:
                score += 100
            
            # Word overlap scoring
            content_words = set(content_lower.split())
            word_overlap = len(query_words.intersection(content_words))
            score += word_overlap * 10
            
            # Filename relevance
            source_words = set(source_name.replace('.', ' ').replace('-', ' ').replace('_', ' ').split())
            filename_overlap = len(query_words.intersection(source_words))
            score += filename_overlap * 20
            
            # Document type bonus based on query content
            if any(keyword in query_lower for keyword in ['target', 'cost', 'ingredients']) and 'target' in source_name:
                score += 50
            if any(keyword in query_lower for keyword in ['safety', 'officer', 'responsibilities']) and ('safety' in source_name or 'jd' in source_name):
                score += 50
            if any(keyword in query_lower for keyword in ['mou', 'ghmc', 'address']) and 'mou' in source_name:
                score += 50
            
            scored_docs.append((doc, score))
        
        # Sort by score (highest first)
        sorted_docs = sorted(scored_docs, key=lambda x: x[1], reverse=True)
        return [doc for doc, score in sorted_docs]
