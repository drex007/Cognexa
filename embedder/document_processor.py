import tempfile
from langchain_community.document_loaders import PyPDFLoader, Docx2txtLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings.sentence_transformer import SentenceTransformerEmbeddings
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams
from typing import List, Union
from langchain_core.documents import Document
from qdrant_client.models import PayloadSchemaType
import os

from adapters.cloud_storage import CloudStorage, S3Storage
from config import CURRENT_VECTOR_STORE, QDRANT_API_KEY, QDRANT_HOST


class DocumentProcessor:
    """Handles document loading, splitting, and embedding into Qdrant vector store."""
    
    def __init__(
        self,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        embedding_model: str = "all-MiniLM-L6-v2",
        qdrant_url: str = QDRANT_HOST,
        qdrant_api_key: str = QDRANT_API_KEY,
        collection_name: str = CURRENT_VECTOR_STORE,
        s3_service:CloudStorage = S3Storage()
    ):
        """
        Initialize the document processor.
        
        Args:
            chunk_size: Size of text chunks for splitting
            chunk_overlap: Overlap between chunks
            embedding_model: Name of the sentence transformer model
            qdrant_url: Qdrant cloud URL
            qdrant_api_key: Qdrant API key
            collection_name: Name of the collection in Qdrant
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.collection_name = collection_name
        self._s3_service = s3_service
        
        # Initialize text splitter
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap
        )
        
        # Initialize embeddings
        self.embedding_func = SentenceTransformerEmbeddings(
            model_name=embedding_model
        )
        
        # Initialize Qdrant client
        self.qdrant_url = qdrant_url
        self.qdrant_api_key = qdrant_api_key
   
        self.qdrant_client = QdrantClient(
            url=self.qdrant_url,
            api_key=self.qdrant_api_key
        )
        
        self.vector_store = None
    
    def load_pdf(self, file_input: Union[str, bytes]) -> List[Document]:
        """Load PDF document from file path or bytes."""
        if isinstance(file_input, bytes):
            # Create a temporary file for bytes input
            with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as tmp_file:
                tmp_file.write(file_input)
                tmp_path = tmp_file.name
            
            loader = PyPDFLoader(tmp_path)
            docs = loader.load()
            
            # Clean up temporary file
            import os
            os.unlink(tmp_path)
            return docs
        else:
            loader = PyPDFLoader(file_input)
            return loader.load()

    
    def load_docx(self, file_input: Union[str, bytes]) -> List[Document]:
        """Load DOCX document from file path or bytes."""
        if isinstance(file_input, bytes):
            with tempfile.NamedTemporaryFile(delete=False, suffix='.docx') as tmp_file:
                tmp_file.write(file_input)
                tmp_path = tmp_file.name
            
            loader = Docx2txtLoader(tmp_path)
            docs = loader.load()
            
            import os
            os.unlink(tmp_path)
            return docs
        else:
            loader = Docx2txtLoader(file_input)
            return loader.load()
    
    def load_document(self, file_input: Union[str, bytes], file_extension: str = None) -> List[Document]:
        """Load document based on file extension.
        
        Args:
            file_input: Either a file path (str) or file bytes (bytes)
            file_extension: Required when file_input is bytes (e.g., '.pdf', '.docx')
        
        Returns:
            List of Document objects
        """
        # Determine the file type
        if isinstance(file_input, str):
            # file_input is a path
            if file_input.endswith('.pdf'):
                return self.load_pdf(file_input)
            elif file_input.endswith('.docx'):
                return self.load_docx(file_input)
            else:
                raise ValueError(f"Unsupported file format: {file_input}")
        
        elif isinstance(file_input, bytes):
            # file_input is bytes, need file_extension parameter
            if file_extension is None:
                raise ValueError("file_extension parameter is required when providing bytes input")
            
            # Normalize extension (add dot if missing)
            if not file_extension.startswith('.'):
                file_extension = '.' + file_extension
            
            if file_extension == '.pdf':
                return self.load_pdf(file_input)
            elif file_extension == '.docx':
                return self.load_docx(file_input)
            else:
                raise ValueError(f"Unsupported file format: {file_extension}")
        
        else:
            raise TypeError("file_input must be either str (file path) or bytes")
    
    def split_documents(self, documents: List[Document]) -> List[Document]:
        """Split documents into chunks."""
        splits = self.text_splitter.split_documents(documents)
        return splits
    
    def _create_metadata_indexes(self):
        """Create indexes on metadata fields for efficient filtering."""
        client = QdrantClient(url=self.qdrant_url, api_key=self.qdrant_api_key)
        
        indexes = [
            ("metadata.user_id", PayloadSchemaType.KEYWORD),
            ("metadata.document_id", PayloadSchemaType.KEYWORD),
            ("metadata.file_type", PayloadSchemaType.KEYWORD),
        ]
        
        for field_name, schema_type in indexes:
            try:
                client.create_payload_index(
                    collection_name=self.collection_name,
                    field_name=field_name,
                    field_schema=schema_type
                )
            except Exception as e:
                # Index might already exist, which is fine
                if "already exists" in str(e).lower() or "already has" in str(e).lower():
                    print(f"✓ Index exists: {field_name}")

    
    def create_vector_store(self, documents: List[Document]) -> QdrantVectorStore:
        """Create or update Qdrant vector store with documents."""
        self.vector_store = QdrantVectorStore.from_documents(
            documents=documents,
            embedding=self.embedding_func,
            url=self.qdrant_url,
            api_key=self.qdrant_api_key,
            collection_name=self.collection_name,
            force_recreate=False
        )
         # Create indexes for efficient filtering
        self._create_metadata_indexes()
        
        return self.vector_store
    
    def get_vector_store(self) -> QdrantVectorStore:
        """Get existing vector store."""
        if self.vector_store is None:
            self.vector_store = QdrantVectorStore(
                client=self.qdrant_client,
                collection_name=self.collection_name,
                embedding=self.embedding_func
            )
        return self.vector_store
    
    def process_and_store(self, file_input: bytes, file_key:str, file_extension:str, user_id:str) -> QdrantVectorStore:
        """Complete pipeline: load, split, and store documents."""
      
        documents = self.load_document(file_input=file_input, file_extension=file_extension )
        for doc in documents:
            doc.metadata.update({
            "user_id": user_id,
            "document_id": file_key,
            "file_type": file_extension
            })
            
        
        """Splitting documents..."""
        splits = self.split_documents(documents)
        
        """Creating embeddings and storing in Qdrant..."""
        vector_store = self.create_vector_store(splits)
        
        """✓ Document processing complete!"""
        upload_res = self.upload_document_to_s3(file_input=file_input, file_key=file_key, file_extension=file_extension)
        return vector_store, upload_res
    

    def upload_document_to_s3(self, file_input:bytes, file_key:str,file_extension:str):
        return self._s3_service.upload_file(file=file_input,key=f"{file_key + file_extension}")
