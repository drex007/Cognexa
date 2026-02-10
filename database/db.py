import os
from motor.motor_asyncio import AsyncIOMotorClient

from config import CONFIG


def get_db() -> AsyncIOMotorClient:
    return MongoConnection.get_db()


class MongoConnection:
    _client = None

    @classmethod
    def get_client(cls):
        if cls._client is None:
            config = CONFIG.mongo
            if os.environ.get("DEV"):
                CONFIG.mongo.db_name = "ai-chatbot"
                cls._client = AsyncIOMotorClient("mongodb://localhost:27017")
            else:
                cls._client = AsyncIOMotorClient(
                    f"mongodb+srv://{config.username}:{config.password}@"
                    f"{config.cluster}/{config.db_name}?retryWrites=true&w=majority"
                )
        return cls._client

    @classmethod
    def get_db(cls):
        return cls.get_client()[CONFIG.mongo.db_name]

    @classmethod
    def close_client(cls):
        if cls._client:
            cls._client.close()
            cls._client = None
