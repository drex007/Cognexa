from typing import Optional
from pydantic import BaseModel


class ConversationRagResponse(BaseModel):
    question:Optional[str] = None
    answer:Optional[str] = None
    