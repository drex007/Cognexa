import asyncio
from enum import Enum
from typing import Callable, Dict, List


class EventTypes(Enum):
    STRIPE_USER_SIGN_UP = "STRIPE_USER_SIGN_UP"
    BOOK_CREATED = "BOOK_CREATED"


class EventBus:
    event_bus = None

    def __init__(self):
        self.listeners: Dict[str, List[Callable]] = {}

    def subscribe(self, event_type: EventTypes, listener: Callable):
        if event_type not in self.listeners:
            self.listeners[event_type.value] = []
        self.listeners[event_type.value].append(listener)

    async def publish(self, event_type: EventTypes, *args, **kwargs):
        if event_type.value in self.listeners:
            for listener in self.listeners[event_type.value]:
                asyncio.create_task(listener(*args, **kwargs))

    @classmethod
    def get_event_bus(cls):
        """
        Singleton pattern to get the event bus
        Avoids creating multiple instances of the event bus
        """
        if not cls.event_bus:
            cls.event_bus = EventBus()
        return cls.event_bus


def event_bus() -> EventBus:
    return EventBus().get_event_bus()
