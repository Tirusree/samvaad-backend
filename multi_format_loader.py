import os
from typing import List, Dict, Optional
from langchain.schema import Document
from langchain_community.document_loaders import TextLoader
from pathlib import Path

# Import the new libraries we just installed
import PyPDF2
import docx
import pandas as pd

class MultiFormatLoader:
    """
    Enhanced document loader that handles multiple file formats
    for meeting transcripts and documents
    """
    
    SUPPORTED_FORMATS = {
        '.txt': 'text',
        '.pdf': 'pdf', 
        '.docx': 'word',
        '.csv': 'csv',
        '.xlsx': 'excel'
    }
    
    def __init__(self):
        self.loaders = {
            'text': self._load_text,
            'pdf': self._load_pdf,
            'word': self._load_word,
            'csv': self._load_csv,
            'excel': self._load_excel
        }
    
    def load_document(self, file_path: str) -> List[Document]:
        """
        Load document from any supported format
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")
        
        # Get file extension
        file_ext = Path(file_path).suffix.lower()
        
        if file_ext not in self.SUPPORTED_FORMATS:
            raise ValueError(f"Unsupported file format: {file_ext}")
        
        format_type = self.SUPPORTED_FORMATS[file_ext]
        loader_func = self.loaders[format_type]
        
        try:
            print(f"📄 Loading {format_type.upper()} file: {os.path.basename(file_path)}")
            documents = loader_func(file_path)
            print(f"✅ Successfully loaded {len(documents)} document(s)")
            return documents
        except Exception as e:
            print(f"❌ Error loading {file_path}: {e}")
            return [Document(
                page_content=f"Error loading file: {str(e)}",
                metadata={
                    'source': file_path,
                    'error': str(e),
                    'format': format_type
                }
            )]
    
    def _load_text(self, file_path: str) -> List[Document]:
        """Load plain text files"""
        loader = TextLoader(file_path, encoding='utf-8')
        documents = loader.load()
        
        # Add format metadata
        for doc in documents:
            doc.metadata.update({
                'format': 'text',
                'file_name': os.path.basename(file_path)
            })
        
        return documents
    
    def _load_pdf(self, file_path: str) -> List[Document]:
        """Load PDF files"""
        try:
            text_content = ""
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                
                for page_num, page in enumerate(pdf_reader.pages):
                    try:
                        page_text = page.extract_text()
                        if page_text.strip():
                            text_content += f"\n--- Page {page_num + 1} ---\n{page_text}\n"
                    except Exception as e:
                        print(f"⚠️ Error reading page {page_num + 1}: {e}")
            
            if text_content.strip():
                return [Document(
                    page_content=text_content,
                    metadata={
                        'source': file_path,
                        'format': 'pdf',
                        'file_name': os.path.basename(file_path),
                        'total_pages': len(pdf_reader.pages)
                    }
                )]
            else:
                raise ValueError("No readable text found in PDF")
                
        except Exception as e:
            raise ValueError(f"Could not read PDF file: {e}")
    
    def _load_word(self, file_path: str) -> List[Document]:
        """Load Word documents (.docx)"""
        try:
            doc = docx.Document(file_path)
            text_content = ""
            
            # Extract paragraphs
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    text_content += paragraph.text + "\n"
            
            # Extract tables if any
            for table in doc.tables:
                for row in table.rows:
                    row_text = " | ".join(cell.text.strip() for cell in row.cells)
                    if row_text.strip():
                        text_content += f"TABLE: {row_text}\n"
            
            if text_content.strip():
                return [Document(
                    page_content=text_content,
                    metadata={
                        'source': file_path,
                        'format': 'word',
                        'file_name': os.path.basename(file_path)
                    }
                )]
            else:
                raise ValueError("No text content found in Word document")
                
        except Exception as e:
            raise ValueError(f"Could not read Word document: {e}")
    
    def _load_csv(self, file_path: str) -> List[Document]:
        """Load CSV files"""
        try:
            df = pd.read_csv(file_path, encoding='utf-8')
            
            # Convert to readable format
            text_content = f"CSV Data from {os.path.basename(file_path)}:\n\n"
            text_content += f"Columns: {', '.join(df.columns.tolist())}\n"
            text_content += f"Total Rows: {len(df)}\n\n"
            
            # Add data in a meeting-friendly format
            for idx, row in df.iterrows():
                text_content += f"\nEntry {idx + 1}:\n"
                for col in df.columns:
                    text_content += f"{col}: {row[col]}\n"
            
            return [Document(
                page_content=text_content,
                metadata={
                    'source': file_path,
                    'format': 'csv',
                    'file_name': os.path.basename(file_path),
                    'rows': len(df),
                    'columns': df.columns.tolist()
                }
            )]
            
        except Exception as e:
            raise ValueError(f"Could not read CSV file: {e}")
    
    def _load_excel(self, file_path: str) -> List[Document]:
        """Load Excel files"""
        try:
            # Read all sheets
            excel_file = pd.ExcelFile(file_path)
            text_content = f"Excel Data from {os.path.basename(file_path)}:\n\n"
            
            for sheet_name in excel_file.sheet_names:
                df = pd.read_excel(file_path, sheet_name=sheet_name)
                
                text_content += f"Sheet: {sheet_name}\n"
                text_content += f"Columns: {', '.join(df.columns.tolist())}\n"
                text_content += f"Rows: {len(df)}\n\n"
                
                # Add sample data
                if len(df) > 0:
                    for idx, row in df.iterrows():
                        text_content += f"\n{sheet_name} - Entry {idx + 1}:\n"
                        for col in df.columns:
                            text_content += f"{col}: {row[col]}\n"
                    text_content += "\n"
            
            return [Document(
                page_content=text_content,
                metadata={
                    'source': file_path,
                    'format': 'excel',
                    'file_name': os.path.basename(file_path),
                    'sheets': excel_file.sheet_names,
                    'total_sheets': len(excel_file.sheet_names)
                }
            )]
            
        except Exception as e:
            raise ValueError(f"Could not read Excel file: {e}")
    
    def get_supported_formats(self) -> List[str]:
        """Get list of supported file formats"""
        return list(self.SUPPORTED_FORMATS.keys())
    
    def scan_directory_for_documents(self, directory: str) -> Dict[str, List[str]]:
        """
        Scan directory for all supported document types
        """
        if not os.path.exists(directory):
            return {}
        
        found_files = {format_type: [] for format_type in set(self.SUPPORTED_FORMATS.values())}
        found_files['unsupported'] = []
        
        for file_name in os.listdir(directory):
            file_path = os.path.join(directory, file_name)
            if os.path.isfile(file_path):
                file_ext = Path(file_path).suffix.lower()
                
                if file_ext in self.SUPPORTED_FORMATS:
                    format_type = self.SUPPORTED_FORMATS[file_ext]
                    found_files[format_type].append(file_path)
                else:
                    found_files['unsupported'].append(file_path)
        
        return found_files

# Test the multi-format loader
if __name__ == "__main__":
    loader = MultiFormatLoader()
    
    print("🔍 Supported formats:")
    for fmt in loader.get_supported_formats():
        print(f"   {fmt}")
    
    print(f"\n📁 Scanning Data directory...")
    found_files = loader.scan_directory_for_documents("Data")
    
    for format_type, files in found_files.items():
        if files:
            print(f"   {format_type.upper()}: {len(files)} files")
            for file_path in files:
                print(f"      - {os.path.basename(file_path)}")