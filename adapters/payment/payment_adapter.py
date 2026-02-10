from typing import Optional

import httpx

from adapters.payment.base_payment_adapter import BasePaymentAdapter, SubscriptionDetails, UpdatedSubscription, \
    SubscriptionPayment, BaseSubscription
from config import LemonSqueezyConfig


class PaymentAdapter(BasePaymentAdapter):
    def __init__(self, config: LemonSqueezyConfig):
        self.config = config

    @property
    def _headers(self):
        return {"Authorization": f"Bearer {self.config.api_key}",
                "Content-Type": "application/vnd.api+json",
                "Accept": "application/vnd.api+json"
                }

    def _get_variant(self, plan: str, subscription: str):
        products = self.config.product.dict().get(plan.lower())
        variant = products.get(subscription.lower(), None)
        if not variant:
            raise ValueError(f"Invalid subscription selected: {subscription}")
        return variant

    def get_plan_and_subscription_from_config(self, variant_id: str) -> Optional[BaseSubscription]:
        products = self.config.product.dict()
        for plan, variants in products.items():
            for subscription, id_value in variants.items():
                if id_value == str(variant_id):
                    return BaseSubscription(plan=plan, subscription=subscription)
        return None

    def get_subscription_using_plan(self, plan: str) -> Optional[str]:
        subscription = self.config.product.dict().get(plan.lower())
        return subscription

    async def create_subscription_payment(
            self, user_email: str, user_id: str, subscription: str, plan: str
    ) -> SubscriptionPayment:
        """Create subscription payment checkout"""
        payload = {
            "data": {
                "type": "checkouts",
                "attributes": {
                    "checkout_data": {
                        "custom": {
                            "user_id": user_id,
                            "email": user_email
                        }
                    }
                },
                "relationships": {
                    "store": {
                        "data": {
                            "type": "stores",
                            "id": self.config.store_id
                        }
                    },
                    "variant": {
                        "data": {
                            "type": "variants",
                            "id": self._get_variant(plan, subscription)
                        }
                    }
                }
            }
        }

        url = self.config.base_url + "/checkouts"
        async with httpx.AsyncClient() as client:
            response = await client.post(url, json=payload, headers=self._headers)

        if response.status_code == 201:
            data = response.json()
            return SubscriptionPayment(url=data["data"]["attributes"]["url"], checkout_response=data)
        else:
            response.raise_for_status()

    async def update_subscription(self, subscription_id: str, subscription: str, plan: str) -> UpdatedSubscription:
        """Update subscription plan"""
        plan = plan.lower()
        payload = {
            "data": {
                "type": "subscriptions",
                "id": subscription_id,
                "attributes": {
                    "product_id": self.config.product.dict().get(plan)["product_id"],
                    "variant_id": self._get_variant(plan, subscription),
                }
            }
        }
        url = self.config.base_url + f"/subscriptions/{subscription_id}"
        async with httpx.AsyncClient() as client:
            response = await client.patch(url, json=payload, headers=self._headers)

        if response.status_code == 200:
            data = response.json()
            attributes = data["data"]["attributes"]
            payment_plan = self.get_plan_and_subscription_from_config(attributes["variant_id"])
            payment_plan = payment_plan.dict() if payment_plan else {}

            return UpdatedSubscription(
                **payment_plan,
                status=attributes["status"],
                updated_at=attributes["updated_at"],
                subscription_id=subscription_id
            )
        else:
            response.raise_for_status()

    async def get_subscription(self, subscription_id: str) -> SubscriptionDetails:
        """Get subscription details when a user tries to change payment method"""
        url = self.config.base_url + f"/subscriptions/{subscription_id}"
        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=self._headers)

        if response.status_code == 200:
            data = response.json()
            attributes = data["data"]["attributes"]
            return SubscriptionDetails(
                **attributes,
                subscription_id=data["data"]["id"],
                payment_method_url=attributes["urls"]["update_payment_method"])
        else:
            response.raise_for_status()

    async def cancel_subscription(self, subscription_id: str) -> SubscriptionDetails:
        """Cancel subscription"""

        url = self.config.base_url + f"/subscriptions/{subscription_id}"
        async with httpx.AsyncClient() as client:
            response = await client.delete(url, headers=self._headers)

        if response.status_code == 200:
            data = response.json()
            attributes = data["data"]["attributes"]

            return SubscriptionDetails(
                **attributes,
                subscription_id=data["data"]["id"],
                payment_method_url=attributes["urls"]["update_payment_method"])
        else:
            response.raise_for_status()

    async def resume_subscription(self, subscription_id: str) -> UpdatedSubscription:
        """Resume subscription plan"""
        payload = {
            "data": {
                "type": "subscriptions",
                "id": subscription_id,
                "attributes": {
                    "cancelled": False,
                }
            }
        }
        url = self.config.base_url + f"/subscriptions/{subscription_id}"
        async with httpx.AsyncClient() as client:
            response = await client.patch(url, json=payload, headers=self._headers)

        if response.status_code == 200:
            data = response.json()
            attributes = data["data"]["attributes"]
            payment_plan = self.get_plan_and_subscription_from_config(attributes["variant_id"])
            payment_plan = payment_plan.dict() if payment_plan else {}

            return UpdatedSubscription(
                **payment_plan,
                status=attributes["status"],
                updated_at=attributes["updated_at"],
                subscription_id=subscription_id
            )
        else:
            response.raise_for_status()
