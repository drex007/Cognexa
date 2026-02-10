from datetime import datetime
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field


class MessageSender(str, Enum):
    AI = "AI"
    USER = "USER"

class MessageSchema(BaseModel):
    message: str = Field(..., description="Message that was sent")
    sender: MessageSender =Field(MessageSender.USER, description="Message was sent by either user or ai")
    created_at: datetime = Field(datetime.utcnow(), description="Date and time the message was sent")



class ChatSchema(BaseModel):
    user_id:str = Field(..., description="Id of the chat owner")
    chat_id:str = Field(..., description="Id of the chat")
    messages: Optional[List[MessageSchema]] = []
    created_at: datetime = Field(datetime.utcnow(), description="Date and time the message was sent")


class MessagePayload(BaseModel):
    message: str = Field(..., description="Message that was sent")