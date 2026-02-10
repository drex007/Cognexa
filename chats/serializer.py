from datetime import datetime
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field


class CreateChatResponse(BaseModel):
    chat_id:str
    
    

class MessageSender(str, Enum):
    AI = "AI"
    USER = "USER"

class MessageSchema(BaseModel):
    message: str = Field(..., description="Message that was sent")
    sender: MessageSender =Field(MessageSender.USER, description="Message was sent by either user or ai")
    created_at: datetime = Field(datetime.utcnow(), description="Date and time the message was sent")



class ChatSerializer(BaseModel):
    chat_id:str = Field(..., description="Id of the chat")
    messages: Optional[List[MessageSchema]] =  Field(default=list, description="Date and time the message was sent")
    created_at: datetime = Field(datetime.utcnow(), description="Date and time the message was sent")



class ChatSerializerList(BaseModel):
    page:int = 1
    page_size:int = 1
    total_pages:int = 1
    chats: Optional[List[ChatSerializer]] = []