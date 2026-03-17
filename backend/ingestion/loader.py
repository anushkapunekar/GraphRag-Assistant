"""
Document loader for GraphRAG Assistant
Supports various document formats (PDF, TXT, DOCX, etc.)
"""
import os
import logging
from typing import List, Dict, Any, Optional
from pathlib import Path
import asyncio
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class Document:
    """Document data structure"""
    id: str
    title: str
    text: str
    file_path: str
    file_type: str
    metadata: Dict[str, Any]

class DocumentLoader:
    """Loads and processes documents from various formats"""
    
    def __init__(self, documents_dir: str):
        """
        Initialize document loader
        
        Args:
            documents_dir: Directory containing documents
        """
        self.documents_dir = Path(documents_dir)
        self.supported_extensions = {'.txt', '.pdf', '.docx', '.md'}
        
    async def load_documents(self, file_paths: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Load documents from specified files or all documents in directory
        
        Args:
            file_paths: Optional list of specific file paths to load
            
        Returns:
            List of document dictionaries
        """
        try:
            if file_paths:
                # Load specific files
                documents = []
                for file_path in file_paths:
                    doc = await self._load_single_file(Path(file_path))
                    if doc:
                        documents.append(doc)
            else:
                # Load all files in directory
                documents = await self._load_all_files()
            
            logger.info(f"Loaded {len(documents)} documents")
            return documents
            
        except Exception as e:
            logger.error(f"Failed to load documents: {str(e)}")
            raise
    
    async def _load_all_files(self) -> List[Dict[str, Any]]:
        """Load all supported documents from the directory"""
        documents = []
        
        if not self.documents_dir.exists():
            logger.warning(f"Documents directory does not exist: {self.documents_dir}")
            return documents
        
        # Find all supported files
        for file_path in self.documents_dir.rglob('*'):
            if file_path.is_file() and file_path.suffix.lower() in self.supported_extensions:
                try:
                    doc = await self._load_single_file(file_path)
                    if doc:
                        documents.append(doc)
                except Exception as e:
                    logger.error(f"Failed to load file {file_path}: {str(e)}")
                    continue
        
        return documents
    
    async def _load_single_file(self, file_path: Path) -> Optional[Dict[str, Any]]:
        """
        Load a single document file
        
        Args:
            file_path: Path to the document file
            
        Returns:
            Document dictionary or None if loading fails
        """
        try:
            if not file_path.exists():
                logger.error(f"File not found: {file_path}")
                return None
            
            # Generate document ID
            doc_id = str(file_path.relative_to(self.documents_dir)).replace('/', '_').replace('\\', '_')
            
            # Extract text based on file type
            text = await self._extract_text(file_path)
            
            if not text.strip():
                logger.warning(f"No text extracted from file: {file_path}")
                return None
            
            # Create document dictionary
            document = {
                "id": doc_id,
                "title": file_path.stem,
                "text": text,
                "file_path": str(file_path),
                "file_type": file_path.suffix.lower(),
                "metadata": {
                    "size": file_path.stat().st_size,
                    "modified": file_path.stat().st_mtime,
                    "created": file_path.stat().st_ctime
                }
            }
            
            return document
            
        except Exception as e:
            logger.error(f"Failed to load file {file_path}: {str(e)}")
            return None
    
    async def _extract_text(self, file_path: Path) -> str:
        """
        Extract text from document based on file type
        
        Args:
            file_path: Path to the document file
            
        Returns:
            Extracted text
        """
        file_extension = file_path.suffix.lower()
        
        try:
            if file_extension == '.txt':
                return await self._extract_from_txt(file_path)
            elif file_extension == '.md':
                return await self._extract_from_txt(file_path)  # Markdown as text
            elif file_extension == '.pdf':
                return await self._extract_from_pdf(file_path)
            elif file_extension == '.docx':
                return await self._extract_from_docx(file_path)
            else:
                logger.warning(f"Unsupported file type: {file_extension}")
                return ""
                
        except Exception as e:
            logger.error(f"Failed to extract text from {file_path}: {str(e)}")
            return ""
    
    async def _extract_from_txt(self, file_path: Path) -> str:
        """Extract text from TXT files"""
        try:
            # Try different encodings
            encodings = ['utf-8', 'utf-16', 'latin-1', 'cp1252']
            
            for encoding in encodings:
                try:
                    with open(file_path, 'r', encoding=encoding) as file:
                        return file.read()
                except UnicodeDecodeError:
                    continue
            
            # If all encodings fail, try with errors='ignore'
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as file:
                return file.read()
                
        except Exception as e:
            logger.error(f"Failed to read TXT file {file_path}: {str(e)}")
            return ""
    
    async def _extract_from_pdf(self, file_path: Path) -> str:
        """Extract text from PDF files"""
        try:
            # Try to import PyPDF2
            try:
                import PyPDF2
            except ImportError:
                logger.warning("PyPDF2 not installed. Cannot extract text from PDF files.")
                return ""
            
            text = ""
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                
                for page_num in range(len(pdf_reader.pages)):
                    page = pdf_reader.pages[page_num]
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
            
            return text.strip()
            
        except Exception as e:
            logger.error(f"Failed to extract text from PDF {file_path}: {str(e)}")
            return ""
    
    async def _extract_from_docx(self, file_path: Path) -> str:
        """Extract text from DOCX files"""
        try:
            # Try to import python-docx
            try:
                from docx import Document
            except ImportError:
                logger.warning("python-docx not installed. Cannot extract text from DOCX files.")
                return ""
            
            doc = Document(file_path)
            text = ""
            
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    text += paragraph.text + "\n"
            
            return text.strip()
            
        except Exception as e:
            logger.error(f"Failed to extract text from DOCX {file_path}: {str(e)}")
            return ""
    
    def get_supported_formats(self) -> List[str]:
        """Get list of supported file formats"""
        return list(self.supported_extensions)
    
    def get_document_count(self) -> int:
        """Get count of documents in directory"""
        if not self.documents_dir.exists():
            return 0
        
        count = 0
        for file_path in self.documents_dir.rglob('*'):
            if file_path.is_file() and file_path.suffix.lower() in self.supported_extensions:
                count += 1
        
        return count
