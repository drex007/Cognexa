
from typing import List, Optional
from pydantic import BaseModel
from datetime import datetime

from pydantic import BaseModel, Field


class DocumentUploadResponse(BaseModel):
    """Response for document upload"""

    docId: str




class DocumentSerializer(BaseModel):
    document_id:str
    file_key: str 
    file_name: str 
    created_at: datetime = datetime.utcnow()


class DocumentSerializerList(BaseModel):
    page:int  = 1
    page_size:int = 1
    total_pages: int = 1
    documents: Optional[List[DocumentSerializer]] = []


class DeleteDocumentMessage(BaseModel):
    message: str