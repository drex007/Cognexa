from typing import List, Optional
from chats.schema import ChatSchema, MessageSchema
from chats.repo import ChatMongoRepo
from chats.serializer import ChatSerializer, ChatSerializerList


class ChatService:
    def __init__(self, repo: ChatMongoRepo):
        self.repo = repo

    async def create_chat(self, chat_data: ChatSchema) -> ChatSchema:
        return await self.repo.create(chat_data)

    async def get_chat(self, user_id:str,  chat_id: str) -> Optional[ChatSchema]:
        return await self.repo.get_by_id(user_id, chat_id)

    async def get_user_chats(self, page:int, page_size:int, user_id: str) -> Optional[ChatSerializerList]:
        page, page_size, total_pages, chats=  await self.repo.get_all(page, page_size, user_id)
        return ChatSerializerList(page=page, page_size=page_size, total_pages=total_pages, chats=[ChatSerializer(**chat.model_dump()) for chat in chats])

    async def update_chat(self,user_id:str,  chat_id: str, message_data: List[MessageSchema]) -> Optional[ChatSerializer]:
        return await self.repo.update(user_id, chat_id, message_data)
