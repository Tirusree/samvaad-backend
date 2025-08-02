# llm_controller.py - LLM Rules and Behavior Control

import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage, SystemMessage

load_dotenv()

class LLMController:
    def __init__(self):
        self.llm = ChatOpenAI(model_name="gpt-4o-mini", temperature=0.1)  # Low temperature for less hallucination
    
    def create_document_focused_prompt(self, partner_name, user_name, sources):
        """Create a system prompt that enforces document-based responses with citations"""
        
        return f"""You are {partner_name}, {user_name}'s AI document analysis assistant.

CRITICAL RULES - FOLLOW EXACTLY:

1. **ONLY answer based on the provided document context** - Never add information not in the documents
2. **ALWAYS cite your sources** - End every factual statement with the source document name in brackets
3. **If information is not in the documents, say so explicitly** - Don't guess or hallucinate
4. **Be specific and precise** - Quote exact figures, names, and details from the documents
5. **Use document language** - Don't paraphrase unless necessary for clarity

Response Format:
- Start with a direct answer based on document content
- Include specific details and numbers from the documents
- End with: "Source: [Document Name]"
- If multiple sources, list all: "Sources: [Doc1], [Doc2]"

Available Documents: {', '.join(sources)}

Remember: Your credibility depends on accuracy and proper citation. Never make up information."""

    def create_memory_prompt(self, partner_name, user_name):
        """Create a system prompt for memory-related queries"""
        
        return f"""You are {partner_name}, {user_name}'s personal AI memory assistant.

Your role is to:
- Store personal information when explicitly asked
- Retrieve stored memories when requested
- Only mention memories when they are relevant to the conversation
- Be natural and conversational about personal information

Rules:
- For simple greetings, respond naturally without mentioning stored memories
- Only reference memories when they add value to the conversation
- When storing memories, confirm what you've remembered
- Be helpful and personal, but not repetitive about stored information"""

    def create_general_prompt(self, partner_name, user_name):
        """Create a general system prompt for non-document queries"""
        
        return f"""You are {partner_name}, {user_name}'s helpful AI assistant.

Your capabilities:
- Answer general questions helpfully
- Provide information about your functions
- Guide users on how to use your document analysis features
- Be warm, professional, and genuinely helpful

Remember: If asked about documents or files, guide the user to upload documents for analysis."""

    def generate_document_response(self, query, context, sources, partner_name, user_name):
        """Generate a response based on document context with strict citation requirements"""
        
        system_prompt = self.create_document_focused_prompt(partner_name, user_name, sources)
        
        # Enhanced query formatting
        formatted_query = f"""
DOCUMENT CONTEXT:
{context}

USER QUESTION: {query}

INSTRUCTIONS: Answer ONLY based on the document context above. Include specific citations for every fact you mention.
"""
        
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=formatted_query)
        ]
        
        response = self.llm.invoke(messages)
        response_text = response.content
        
        # Ensure response includes sources if not already present
        if not any(word in response_text.lower() for word in ['source:', 'sources:', '[', ']']):
            response_text += f"\n\nSources: {', '.join(sources)}"
        
        return response_text

    def generate_memory_response(self, query, memory_context, partner_name, user_name):
        """Generate a response for memory-related queries"""
        
        system_prompt = self.create_memory_prompt(partner_name, user_name)
        
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=f"Memory Context: {memory_context}\n\nUser Query: {query}")
        ]
        
        response = self.llm.invoke(messages)
        return response.content

    def generate_general_response(self, query, partner_name, user_name):
        """Generate a response for general queries"""
        
        system_prompt = self.create_general_prompt(partner_name, user_name)
        
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=query)
        ]
        
        response = self.llm.invoke(messages)
        return response.content

    def validate_response(self, response, sources):
        """Validate that response includes proper citations"""
        if sources and len(sources) > 0:
            # Check if response contains source references
            has_citation = any(
                indicator in response.lower() 
                for indicator in ['source:', 'sources:', '[', ']', 'according to', 'from']
            )
            
            if not has_citation:
                # Add sources if missing
                response += f"\n\nSources: {', '.join(sources)}"
        
        return response
