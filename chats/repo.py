from abc import ABC, abstractmethod
import math
from typing import List, Optional

import pymongo
from chats.schema import ChatSchema, MessageSchema
from chats.serializer import CreateChatResponse,ChatSerializer

# Define the abstract base class (interface)
class ChatBaseRepo(ABC):

    @abstractmethod
    async def create(self, chat_history: ChatSchema) -> ChatSchema:
        pass

    @abstractmethod
    async def get_by_id(self, chat_id: str) -> Optional[ChatSchema]:
        pass

    @abstractmethod
    async def get_all(self,page:int, page_size:int, user_id: str) -> Optional[tuple[int,int, int, Optional[List[ChatSerializer]]]]:
        pass

    @abstractmethod
    async def update(self, chat_id: str, message_data: List[MessageSchema]) -> Optional[ChatSerializer]:
        pass

class ChatMongoRepo(ChatBaseRepo):
    
    def __init__(self, db):
        self._chat_collection = db['chats']

    async def create(self, chat_history: ChatSchema) -> ChatSchema:
        await self._chat_collection.insert_one(chat_history.model_dump())
        return CreateChatResponse(chat_id=chat_history.chat_id)
    

    async def get_by_id(self,user_id:str, chat_id: str) -> Optional[ChatSchema]:
        chat = await self._chat_collection.find_one({"user_id": user_id, "chat_id": chat_id})
        return ChatSerializer(**chat) if chat else None

    async def get_all(self,page:int, page_size:int, user_id: str, order:str = "desc") ->Optional[tuple[int,int, int, Optional[List[ChatSerializer]]]]:
        
        total_count = await self._chat_collection.count_documents({"user_id": user_id})

        total_pages = math.ceil(total_count / page_size) if total_count > 0 else 1

        skip = (page - 1) * page_size
        sort_order = pymongo.DESCENDING if order.lower() == "desc" else pymongo.ASCENDING

        document_cursor = self._chat_collection.find({"user_id":user_id}).sort("created_at", sort_order).skip(skip).limit(page_size)
        chats = await document_cursor.to_list(length=page_size)

        chats_list = [ChatSerializer(**chat) for chat in chats]
        
        return page, page_size, total_pages, chats_list

    async def update(self, user_id:str, chat_id: str, message_data: List[MessageSchema]) -> Optional[ChatSerializer]:
  
        chat = await self._chat_collection.find_one_and_update(
            {"user_id":user_id,"chat_id": chat_id},
            {
                "$push": {
                   "messages": {
                    "$each": [m.model_dump() for m in message_data]
                }
                }
            },
            return_document=True  
        )
        
        return ChatSerializer(**chat)
