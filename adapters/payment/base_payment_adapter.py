from abc import ABC, abstractmethod
from typing import Optional

from pydantic import BaseModel


class BaseSubscription(BaseModel):
    subscription: Optional[str]
    plan: Optional[str]


class UpdatedSubscription(BaseSubscription):
    status: str
    updated_at: str
    subscription_id: str


class SubscriptionPayment(BaseModel):
    url: Optional[str]
    checkout_response: Optional[dict]
    customer_id: Optional[str]


class SubscriptionDetails(BaseModel):
    subscription_id: str
    status: str
    status_formatted: str
    variant_id: str
    product_name: Optional[str]
    variant_name: str
    created_at: str
    updated_at: str
    renews_at: str
    end_date: Optional[str] = None
    payment_method_url: Optional[str]
    default_payment_method: Optional[str]
    subscription_start_date: Optional[str]
    trial_end: Optional[str] = None


class PaymentMethodInfo(BaseModel):
    user_name: Optional[str] = None
    card_brand: Optional[str] = None
    card_last_four: Optional[str] = None


class BasePaymentAdapter(ABC):
    @abstractmethod
    def get_plan_and_subscription_from_config(self, variant_id: str) -> Optional[BaseSubscription]:
        """Get plan from config"""
        raise NotImplementedError

    @abstractmethod
    async def create_subscription_payment(
        self, user_email: str, user_id: str, subscription: str, plan: str, **kwargs
    ) -> SubscriptionPayment:
        """Create subscription payment checkout"""
        raise NotImplementedError

    @abstractmethod
    async def cancel_subscription(self, subscription_id: str):
        """Update subscription plan"""
        raise NotImplementedError

    @abstractmethod
    async def get_subscription(self, subscription_id: str) -> SubscriptionDetails:
        """Get subscription details when a user tries to change payment method"""
        raise NotImplementedError
