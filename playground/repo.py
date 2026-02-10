from typing import Dict, Optional
from datetime import datetime
from abc import ABC, abstractmethod
from typing import Optional

from playground.schema import PlaygroundSchema, UpdatePlaygroundSchema



from playground.schema import PlaygroundSchema
from playground.serializer import CreatePlaygroundResponse, PlaygroundSerializer


class PlaygroundBaseRepository(ABC):
    @abstractmethod
    async def create(
        self, config: PlaygroundSchema
    ) -> CreatePlaygroundResponse:
        ...

    @abstractmethod
    async def get_by_user_id(
        self, user_id: str
    ) -> Optional[PlaygroundSerializer]:
        ...

    @abstractmethod
    async def update(
        self,
        user_id: str,
        data: UpdatePlaygroundSchema
    ) -> Optional[PlaygroundSerializer]:
        ...





class PlaygroundRepository(PlaygroundBaseRepository):
    def __init__(self, db):
        
        self._playground_collection = db['playground']

    async def create(self, schema: PlaygroundSchema) -> PlaygroundSchema:
        self._playground_collection.insert_one(schema.model_dump())
        return CreatePlaygroundResponse(playground_id=schema.playground_id)

    async def get_by_user_id(self, user_id: str) -> Optional[PlaygroundSerializer]:
        res =  await self._playground_collection.find_one({"user_id":user_id})
        return PlaygroundSerializer(**res) if res else None

    
    async def update(
    self, user_id: str, data: UpdatePlaygroundSchema
) -> Optional[PlaygroundSerializer]:
    
        check = await self._playground_collection.find_one({"user_id": user_id})
        if not check:
            return None
        
        update_data = data.model_dump(exclude_unset=True)
        
        # Fill None values from existing data
        def fill_none(update_dict, existing_dict):
            for key, value in update_dict.items():
                if value is None and key in existing_dict:
                    update_dict[key] = existing_dict[key]
                elif isinstance(value, dict) and key in existing_dict:
                    fill_none(value, existing_dict[key])
        
        fill_none(update_data, check)
        
        result = await self._playground_collection.find_one_and_update(
            {"user_id": user_id},
            {"$set": update_data},
            return_document=True,
        )
        
        return PlaygroundSerializer(**result) if result else None

