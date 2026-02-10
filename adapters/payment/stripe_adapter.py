from typing import Optional, Tuple

import stripe
from fastapi import HTTPException
from starlette import status
from stripe.api_resources.customer import Customer

from adapters.payment.base_payment_adapter import (
    BasePaymentAdapter,
    SubscriptionDetails,
    SubscriptionPayment,
    BaseSubscription,
    PaymentMethodInfo,
)
from config import logger, StripeConfig
from payment.helper import remove_suffix


class StripePaymentAdapter(BasePaymentAdapter):
    def __init__(self, config: StripeConfig):
        stripe.api_key = config.api_key
        self.config = config
        self.stripe = stripe

    def _get_variant(self, plan: str, subscription: str):
        products = self.config.product.dict().get(plan.lower())
        variant = products.get(subscription.lower(), None)
        if not variant:
            raise ValueError(f"Invalid subscription selected: {subscription}")

        return variant[-1]

    def get_product_id(self, plan: str):
        products = self.config.product.dict().get(plan.lower())
        product_id = products.get("product_id", None)
        if not product_id:
            raise ValueError(f"Invalid plan selected: {plan}")

        return product_id

    def _get_price_id(self, product: str):
        prices = self.config.one_time_purchase.dict().get(product.lower())
        return prices[-1]

    def _get_one_time_purchase_product(self, price_id: str):
        products = self.config.one_time_purchase.dict()
        for product, price_list in products.items():
            if price_id in price_list:
                return product

    def get_plan_and_subscription_from_config(self, variant_id: str) -> Optional[BaseSubscription]:
        products = self.config.product.dict()
        for plan, variants in products.items():
            for subscription, id_value in variants.items():
                if str(variant_id) in id_value:
                    return BaseSubscription(plan=plan, subscription=subscription)
        return None

    def get_subscription_using_plan(self, plan: str) -> Optional[str]:
        subscription = self.config.product.dict().get(plan.lower())
        return subscription

    @staticmethod
    def get_variant_name(plan: str, subscription: str):
        return f"{remove_suffix(plan).upper()}_{subscription.upper()}"

    def select_plan_to_upgrade(self, subscriptions, plan: str):
        product_id = self.get_product_id(plan)
        if "api" in plan.lower():
            existing_subscription = next(
                (sub for sub in subscriptions.data if sub["plan"]["product"] == product_id), None
            )
        else:
            api_product_id = self.get_product_id("api_premium")
            existing_subscriptions = list(
                filter(lambda sub: sub["plan"]["product"] != api_product_id, subscriptions.data)
            )
            existing_subscription = existing_subscriptions[0] if existing_subscriptions else None
        return existing_subscription

    async def upgrade_existing_subscription(
        self, customer_id: str, plan: str, subscription: str, payment_type: str
    ) -> SubscriptionPayment:
        """Upgrade existing subscription if available"""
        subscriptions = stripe.Subscription.list(customer=customer_id, status='active')
        existing_subscription = None

        if subscriptions.data:
            existing_subscription = self.select_plan_to_upgrade(subscriptions, plan)

        if existing_subscription:
            subscription_item_id = existing_subscription['items']['data'][0]['id']
            updated_subscription = stripe.Subscription.modify(
                existing_subscription.id,
                items=[
                    {
                        'id': subscription_item_id,
                        'price': self._get_variant(plan, subscription),
                    }
                ],
                automatic_tax={"enabled": True},
                proration_behavior=None,
            )
            return SubscriptionPayment(
                url=f'{self.config.frontend_success_url}{payment_type}&plan={self.get_variant_name(plan, subscription)}',
                customer_id=customer_id,
                subscription_id=updated_subscription.id,
            )

    async def has_customer_had_trial(self, customer_id: str) -> bool:
        """
        Check if a customer has had a trial before by querying Stripe's API.
        """
        try:
            subscriptions = self.stripe.Subscription.list(
                customer=customer_id, status='all', expand=['data.plan.product']
            )

            for subscription in subscriptions.data:
                if subscription.trial_end:
                    return True

            return False
        except Exception as e:
            logger.error(f"Stripe API error: {str(e)}")
            return False

    async def create_new_subscription(
        self,
        customer_id: str,
        plan: str,
        subscription: str,
        payment_type: str,
        give_trial: bool = False,
        give_paid_trial: bool = False,
        coupon_id: str = None,
    ) -> SubscriptionPayment:
        """Create a new subscription"""

        has_had_trial = await self.has_customer_had_trial(customer_id)
        subscription_data = {}
        line_items = []

        if not has_had_trial and give_trial and "api" not in plan.lower():
            subscription_data["trial_period_days"] = 3
            if give_paid_trial:
                line_items.append({"price": "price_1PzdCOFPrHOtsgj3P4gwVQJZ", "quantity": 1})

        line_items.append({"price": self._get_variant(plan, subscription), "quantity": 1})

        session_args = {
            "customer": customer_id,
            "line_items": line_items,
            "automatic_tax": {"enabled": True},
            "customer_update": {"address": "auto"},
            "mode": "subscription",
            "success_url": f'{self.config.frontend_success_url}{payment_type}&plan={self.get_variant_name(plan, subscription)}',
            "cancel_url": self.config.frontend_cancel_url,
            "subscription_data": subscription_data,
        }

        if coupon_id:
            session_args["discounts"] = [{"coupon": coupon_id}]
        else:
            session_args["allow_promotion_codes"] = True

        new_subscription = stripe.checkout.Session.create(**session_args)
        return SubscriptionPayment(url=new_subscription.url, customer_id=customer_id)

    async def create_subscription_payment(
        self,
        user_email: str,
        user_id: str,
        subscription: str,
        plan: str,
        give_trial: bool = False,
        give_paid_trial: bool = False,
        coupon_id: str = None,
        **kwargs,
    ) -> SubscriptionPayment:
        """Create or upgrade subscription payment checkout"""
        payment_type = "&type=api" if "api" in plan.lower() else "&type=web"
        customer_id = kwargs.get("customer_id")

        upgraded_subscription = await self.upgrade_existing_subscription(customer_id, plan, subscription, payment_type)
        if upgraded_subscription:
            return upgraded_subscription
        return await self.create_new_subscription(
            customer_id,
            plan,
            subscription,
            payment_type,
            give_trial=give_trial,
            give_paid_trial=give_paid_trial,
            coupon_id=coupon_id,
        )

    async def create_one_time_payment(self, **kwargs) -> SubscriptionPayment:
        """Create subscription payment checkout"""
        payment_type = "&type=one_time"
        product = kwargs.get("product")
        quantity = kwargs.get("quantity")
        customer_id = kwargs.get("customer_id")

        subscription = stripe.checkout.Session.create(
            customer=customer_id,
            line_items=[{"price": self._get_price_id(product), "quantity": quantity}],
            automatic_tax={"enabled": True},
            allow_promotion_codes=True,
            customer_update={
                'address': 'auto',
            },
            mode="payment",
            success_url=f'{self.config.frontend_success_url}{payment_type}',
            cancel_url=self.config.frontend_cancel_url,
        )
        return SubscriptionPayment(url=subscription.url, customer_id=customer_id)

    async def get_item_purchase(self, session_id: str) -> Tuple[str, int]:
        """Get item purchase details"""
        item = stripe.checkout.Session.list_line_items(session_id).get("data")
        quantity = item[0]["quantity"]
        price_id = item[0]["price"]["id"]
        product = self._get_one_time_purchase_product(price_id)
        return product, quantity

    async def cancel_subscription(self, subscription_id: str):
        """Cancel subscription"""
        try:
            self.stripe.Subscription.modify(subscription_id, cancel_at_period_end=True)
        except Exception as e:
            logger.error(e)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid subscription id")

    async def create_customer_portal(self, customer_id: str, action: str, subscription_id: str) -> str:
        """create a payment management session"""
        flow_data = (
            {
                "type": action,
                action: None if action == "payment_method_update" else {"subscription": f"{subscription_id}"},
            }
            if action
            else {}
        )
        session = stripe.billing_portal.Session.create(
            customer=customer_id,
            flow_data=flow_data,
            return_url=self.config.frontend_return_url,
        )
        return session.url

    async def get_subscription(self, subscription_id: str) -> SubscriptionDetails:
        """Get subscription details when a user tries to change payment method"""
        subscription = self.stripe.Subscription.retrieve(subscription_id)

        variant_id = subscription["items"]["data"][0]["price"].id
        response = self.get_plan_and_subscription_from_config(variant_id)

        product = self.stripe.Product.retrieve(subscription["plan"]["product"])
        product_name = product["name"]

        return SubscriptionDetails(
            subscription_id=subscription.id,
            status=subscription.status,
            status_formatted=subscription.status.upper(),
            variant_id=variant_id,
            product_name=product_name,
            variant_name=f"{remove_suffix(response.plan).upper()} {response.subscription.upper()}",
            created_at=subscription.created,
            updated_at=subscription.created,
            renews_at=subscription.current_period_end,
            subscription_start_date=subscription.current_period_start,
            default_payment_method=subscription.default_payment_method,
            end_date=subscription.ended_at,
            trial_end=subscription.trial_end,
        )

    async def payment_method(self, default_payment_method_id: str) -> PaymentMethodInfo:
        try:
            if not default_payment_method_id:
                return PaymentMethodInfo()
            payment_method = self.stripe.PaymentMethod.retrieve(default_payment_method_id)
            return PaymentMethodInfo(
                user_name=payment_method.billing_details.name,
                card_brand=payment_method.card.brand,
                card_last_four=payment_method.card.last4,
            )
        except AttributeError:
            return PaymentMethodInfo()

    async def create_customer(self, user_email: str, user_id: str, idempotency_key=None) -> Customer:
        customer = self.stripe.Customer.create(
            email=user_email,
            metadata={"user_id": user_id},
            idempotency_key=idempotency_key,
        )
        return customer

    @staticmethod
    def get_active_subscriptions(customer_id: str):
        subscriptions = stripe.Subscription.list(customer=customer_id, status='active')
        products = [sub["plan"]["product"] for sub in subscriptions["data"]]
        return products

    def get_api_product_ids(self):
        """
        Extracts product IDs for API-related products.

        :param products: Dictionary of products
        :return: List of API product IDs
        """
        api_product_ids = []
        for key, value in self.config.product.dict().items():
            if key.startswith("api_"):
                api_product_ids.append(value["product_id"])
        return api_product_ids

    def get_normal_product_ids(self):
        """
        Extracts product IDs for non-API products.

        :param products: Dictionary of products
        :return: List of normal product IDs
        """
        normal_product_ids = []
        for key, value in self.config.product.dict().items():
            if not key.startswith("api_"):
                normal_product_ids.append(value["product_id"])
        return normal_product_ids

    def has_another_active_sub(self, customer_id: str, plan: str):
        """
        Checks if the user has another active subscription of the same type.
        :param customer_id: The customer ID
        :param plan: The plan type
        :return: True if the user has another active subscription of the same type, False otherwise.
        """
        if "api" in plan.lower():
            product_ids = self.get_api_product_ids()
        else:
            product_ids = self.get_normal_product_ids()

        active_product_ids = self.get_active_subscriptions(customer_id)
        for product_id in product_ids:
            if product_id in active_product_ids:
                return True

        return False

    async def refund_charge(self, charge_id: str):
        try:
            self.stripe.Refund.create(charge=charge_id)
        except Exception as e:
            logger.error(f"Failed to refund charge {charge_id}: {str(e)}")

    async def get_stripe_customer(self, customer_id: str):
        customer = self.stripe.Customer.retrieve(customer_id)
        return customer

    async def update_stripe_customer_metadata(self, customer_id: str, user_id: str, idempotency_key=None):
        customer = self.stripe.Customer.modify(
            customer_id, metadata={"user_id": user_id}, idempotency_key=idempotency_key
        )
        return customer

    async def generate_stripe_anonymous_payment_link(self, promotion_code: str, plan: str, subscription: str) -> str:
        promotion_codes = self.stripe.PromotionCode.list(code=promotion_code)
        promo_code = None
        if promotion_codes.data:
            promo_code = promotion_codes.data[0].id

        line_items = [{"price": self._get_variant(plan, subscription), "quantity": 1}]
        subscription = self.stripe.checkout.Session.create(
            line_items=line_items,
            automatic_tax={"enabled": True},
            mode="subscription",
            discounts=[{'promotion_code': promo_code}] if promo_code else [],
            success_url=f'{self.config.anonymous_success_url}',
            cancel_url=self.config.frontend_cancel_url,
        )
        return subscription.url
