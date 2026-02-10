from typing import List

from document.repo import DocumentBaseRepository, DocumentRepository
from document.schema import DocumentSchema
from document.serializer import DeleteDocumentMessage, DocumentSerializer, DocumentSerializerList



class DocumentService:
    def __init__(self, repo: DocumentRepository):
        self.repo = repo

    async def create_document(
        self, document: DocumentSchema
    ) -> DocumentSchema:
        return await self.repo.create(document)

    async def list_user_documents(
        self, page:int, page_size:int, user_id: str
    ) -> DocumentSerializerList:
        
        page, total_pages, docs =  await self.repo.list_by_user(page, page_size, user_id)
        return DocumentSerializerList(page=page, page_size=page_size, total_pages = total_pages, documents=docs)
