import json
import os
from typing import List, Optional
import sentry_sdk
import qdrant_client
import stripe
from beanie import init_beanie
from fastapi import FastAPI, Depends, Query, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from starlette import status
from starlette.responses import JSONResponse

from adapters.events.event_bus_adapter import EventTypes, event_bus
from adapters.payment.base_payment_adapter import (
    SubscriptionDetails,
    UpdatedSubscription,
)

from auth.models import User
from auth.user_manager import current_active_user

from database.db import get_db, MongoConnection
from document.route import router as document_router
from auth.routers import router as auth_router
from playground.route import router as playground_router
from chats.routes import router as chat_router

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def on_startup():
    await init_beanie(
        database=get_db(),
        document_models=[User],
    )

@app.on_event("shutdown")
async def on_shutdown():
    MongoConnection.close_client()

app.include_router(auth_router)
app.include_router(document_router)
app.include_router(chat_router)
app.include_router(playground_router)