from fastapi import APIRouter, Depends, HTTPException
from typing import List

from auth.helper import current_active_or_anonymous_user
from chats.repo import ChatMongoRepo
from chats.schema import ChatSchema, MessagePayload, MessageSchema, MessageSender
from chats.serializer import ChatSerializer, ChatSerializerList,CreateChatResponse
from chats.service import ChatService
from database.db import get_db
from embedder.document_processor import DocumentProcessor
from rag.rag_service import ConversationalRAG
from langchain_core.messages import HumanMessage, AIMessage
from utils import generate_unique_id


router = APIRouter(prefix="/chats", tags=["Chats"])
chat_service = ChatService(ChatMongoRepo(db=get_db()))
document_processor = DocumentProcessor()
conversation_rag = ConversationalRAG(document_processor=document_processor)

@router.get("", response_model=CreateChatResponse)
async def create_chat(user=Depends(current_active_or_anonymous_user())):
    chat_id = generate_unique_id()
    payload = ChatSchema(user_id=str(user.id), chat_id=chat_id)
    return await chat_service.create_chat(chat_data=payload)

@router.get("/all", response_model=ChatSerializerList)
async def get_user_chats(page:int = 1, page_size:int =1, user=Depends(current_active_or_anonymous_user())):
    return await chat_service.get_user_chats(page, page_size, str(user.id))

@router.get("/{chat_id}", response_model=ChatSerializer)
async def get_chat(chat_id: str,user=Depends(current_active_or_anonymous_user())):
    chat_data = await chat_service.get_chat(str(user.id),chat_id)
    if not chat_data:
        raise HTTPException(status_code=404, detail="Chat not found")
    return chat_data


@router.put("/{chat_id}", response_model=ChatSerializer)
async def start_conversation(chat_id: str, payload: MessagePayload, user=Depends(current_active_or_anonymous_user())):
    
    message_data = []
    
    get_chat = await chat_service.get_chat(user_id=str(user.id),chat_id=chat_id)
    if len(get_chat.messages) == 0:
        response = conversation_rag.query(user_id=str(user.id), question = payload.message)
    else:
        chat_history = []
    
        for message in get_chat.messages:
            if message.sender == MessageSender.AI:
               chat_history.append(HumanMessage(content=message.message))
            else:
                chat_history.append(AIMessage(content=message.message)) 
        response = conversation_rag.query(user_id=str(user.id), question = payload.message, chat_history=chat_history)
        
    schema = MessageSchema(**payload.model_dump())
    message_data.append(schema)
    message_data.append(MessageSchema(message = response.answer, sender=MessageSender.AI))
    
    updated_chat = await chat_service.update_chat(user_id = str(user.id), chat_id = chat_id, message_data=message_data)
    if not updated_chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    return updated_chat
