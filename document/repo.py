from abc import ABC, abstractmethod
import math
from typing import List, Optional, Tuple
import pymongo
from document.schema import DocumentSchema
from document.serializer import DocumentSerializer



class DocumentBaseRepository(ABC):

    @abstractmethod
    async def create(
        self, document: DocumentSchema
    ) -> DocumentSchema:
        pass
    @abstractmethod
    async def list_by_user(
        self, user_id: str
    ) ->  Optional[Tuple[int, int, List[DocumentSerializer]]]:
        pass



class DocumentRepository(DocumentBaseRepository):
    def __init__(self, db):
        self.document_collection = db["documents"]

    async def create(
        self, document: DocumentSchema
    ) -> DocumentSchema:
        await self.document_collection.insert_one(document.model_dump())
        return document

    async def list_by_user(
        self,
        page:int,
        page_size:int,
        user_id: str,
        order:str = "desc"
    ) -> Optional[Tuple[int, int, List[DocumentSerializer]]]:
        total_count = await self.document_collection.count_documents({"user_id": user_id})

        total_pages = math.ceil(total_count / page_size) if total_count > 0 else 1

        skip = (page - 1) * page_size
        sort_order = pymongo.DESCENDING if order.lower() == "desc" else pymongo.ASCENDING

        document_cursor = self.document_collection.find({"user_id":user_id}).sort("created_at", sort_order).skip(skip).limit(page_size)
        docs = await document_cursor.to_list(length=page_size)

        document_list = [DocumentSerializer(**doc) for doc in docs]
    
        return page, total_pages, document_list
