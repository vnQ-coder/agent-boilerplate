"""
Stripe Skill — production-ready payments, subscriptions, webhooks.

Official SDK: pip install stripe
Official MCP: npx -y @stripe/mcp --api-key=... (in .mcp.json)
Official Docs: https://docs.stripe.com

Always use the latest API version — check https://docs.stripe.com/upgrades for changes.
Never log or store raw card data. Never log secret keys.
"""
import os
import hashlib
import hmac
from dotenv import load_dotenv

load_dotenv()


def get_stripe():
    """Get configured Stripe client (always use this — never import stripe directly)."""
    import stripe
    stripe.api_key = os.environ["STRIPE_SECRET_KEY"]
    stripe.api_version = "2025-02-24.acacia"  # pin to latest stable — update when upgrading
    return stripe


# ── Customers ─────────────────────────────────────────────────────────────────

def create_customer(email: str, name: str, metadata: dict = None) -> dict:
    """Create a Stripe customer. Always create before creating a PaymentIntent."""
    stripe = get_stripe()
    customer = stripe.Customer.create(
        email=email,
        name=name,
        metadata=metadata or {},
    )
    return {"id": customer.id, "email": customer.email, "name": customer.name}


def get_customer(customer_id: str) -> dict:
    stripe = get_stripe()
    c = stripe.Customer.retrieve(customer_id)
    return {"id": c.id, "email": c.email, "name": c.name, "metadata": c.metadata}


def update_customer(customer_id: str, **kwargs) -> dict:
    stripe = get_stripe()
    c = stripe.Customer.modify(customer_id, **kwargs)
    return {"id": c.id, "email": c.email}


def list_customers(limit: int = 20, email: str = None) -> list[dict]:
    stripe = get_stripe()
    params = {"limit": limit}
    if email:
        params["email"] = email
    customers = stripe.Customer.list(**params)
    return [{"id": c.id, "email": c.email, "name": c.name} for c in customers.data]


# ── One-time Payments ─────────────────────────────────────────────────────────

def create_payment_intent(
    amount_cents: int,
    currency: str,
    customer_id: str = None,
    metadata: dict = None,
    description: str = None,
) -> dict:
    """
    Create a PaymentIntent for a one-time charge.
    Returns client_secret for frontend confirmation.

    amount_cents: amount in smallest currency unit (e.g. 1000 = $10.00 USD)
    currency: lowercase ISO 4217 (e.g. 'usd', 'eur', 'gbp')
    """
    stripe = get_stripe()
    intent = stripe.PaymentIntent.create(
        amount=amount_cents,
        currency=currency.lower(),
        customer=customer_id,
        metadata=metadata or {},
        description=description,
        automatic_payment_methods={"enabled": True},
    )
    return {
        "id": intent.id,
        "client_secret": intent.client_secret,
        "amount": intent.amount,
        "currency": intent.currency,
        "status": intent.status,
    }


def confirm_payment_intent(payment_intent_id: str, payment_method_id: str) -> dict:
    """Confirm a PaymentIntent server-side (for server-side confirmation flow)."""
    stripe = get_stripe()
    intent = stripe.PaymentIntent.confirm(
        payment_intent_id,
        payment_method=payment_method_id,
    )
    return {"id": intent.id, "status": intent.status}


def create_payment_link(
    price_id: str,
    quantity: int = 1,
    success_url: str = None,
    cancel_url: str = None,
) -> dict:
    """Create a hosted Stripe payment link — no frontend code needed."""
    stripe = get_stripe()
    params = {
        "line_items": [{"price": price_id, "quantity": quantity}],
    }
    if success_url:
        params["after_completion"] = {"type": "redirect", "redirect": {"url": success_url}}
    link = stripe.PaymentLink.create(**params)
    return {"id": link.id, "url": link.url, "active": link.active}


# ── Products & Prices ─────────────────────────────────────────────────────────

def create_product(name: str, description: str = None, metadata: dict = None) -> dict:
    stripe = get_stripe()
    product = stripe.Product.create(
        name=name,
        description=description,
        metadata=metadata or {},
    )
    return {"id": product.id, "name": product.name}


def create_price(
    product_id: str,
    amount_cents: int,
    currency: str,
    recurring: dict = None,
) -> dict:
    """
    Create a price for a product.

    For subscriptions:
        recurring={"interval": "month"}  or  {"interval": "year"}

    For one-time:
        recurring=None
    """
    stripe = get_stripe()
    params = {
        "product": product_id,
        "unit_amount": amount_cents,
        "currency": currency.lower(),
    }
    if recurring:
        params["recurring"] = recurring
    price = stripe.Price.create(**params)
    return {
        "id": price.id,
        "product": price.product,
        "unit_amount": price.unit_amount,
        "currency": price.currency,
        "recurring": price.recurring,
    }


def list_prices(product_id: str = None, active: bool = True) -> list[dict]:
    stripe = get_stripe()
    params = {"active": active, "limit": 100}
    if product_id:
        params["product"] = product_id
    prices = stripe.Price.list(**params)
    return [{"id": p.id, "unit_amount": p.unit_amount, "currency": p.currency, "recurring": p.recurring} for p in prices.data]


# ── Subscriptions ─────────────────────────────────────────────────────────────

def create_subscription(
    customer_id: str,
    price_id: str,
    trial_days: int = None,
    metadata: dict = None,
) -> dict:
    """
    Create a subscription for a customer.
    Customer must have a default payment method attached.
    """
    stripe = get_stripe()
    params = {
        "customer": customer_id,
        "items": [{"price": price_id}],
        "metadata": metadata or {},
        "payment_behavior": "default_incomplete",
        "expand": ["latest_invoice.payment_intent"],
    }
    if trial_days:
        params["trial_period_days"] = trial_days
    sub = stripe.Subscription.create(**params)
    return {
        "id": sub.id,
        "status": sub.status,
        "current_period_end": sub.current_period_end,
        "client_secret": sub.latest_invoice.payment_intent.client_secret if sub.latest_invoice and sub.latest_invoice.payment_intent else None,
    }


def cancel_subscription(subscription_id: str, at_period_end: bool = True) -> dict:
    """Cancel a subscription. at_period_end=True cancels at next billing date (safer)."""
    stripe = get_stripe()
    if at_period_end:
        sub = stripe.Subscription.modify(subscription_id, cancel_at_period_end=True)
    else:
        sub = stripe.Subscription.cancel(subscription_id)
    return {"id": sub.id, "status": sub.status, "cancel_at_period_end": sub.cancel_at_period_end}


def get_subscription(subscription_id: str) -> dict:
    stripe = get_stripe()
    sub = stripe.Subscription.retrieve(subscription_id)
    return {
        "id": sub.id,
        "status": sub.status,
        "current_period_start": sub.current_period_start,
        "current_period_end": sub.current_period_end,
        "cancel_at_period_end": sub.cancel_at_period_end,
    }


def create_billing_portal_session(customer_id: str, return_url: str) -> str:
    """Create a Stripe-hosted billing portal link. Customer can manage their own subscription."""
    stripe = get_stripe()
    session = stripe.billing_portal.Session.create(
        customer=customer_id,
        return_url=return_url,
    )
    return session.url


# ── Checkout Sessions ─────────────────────────────────────────────────────────

def create_checkout_session(
    price_id: str,
    mode: str,
    success_url: str,
    cancel_url: str,
    customer_id: str = None,
    quantity: int = 1,
    trial_days: int = None,
    metadata: dict = None,
) -> dict:
    """
    Create a Stripe Checkout session.
    mode: 'payment' (one-time) | 'subscription' | 'setup'
    """
    stripe = get_stripe()
    params = {
        "mode": mode,
        "line_items": [{"price": price_id, "quantity": quantity}],
        "success_url": success_url,
        "cancel_url": cancel_url,
        "metadata": metadata or {},
    }
    if customer_id:
        params["customer"] = customer_id
    if trial_days and mode == "subscription":
        params["subscription_data"] = {"trial_period_days": trial_days}
    session = stripe.checkout.Session.create(**params)
    return {"id": session.id, "url": session.url}


# ── Refunds ───────────────────────────────────────────────────────────────────

def create_refund(payment_intent_id: str, amount_cents: int = None, reason: str = "requested_by_customer") -> dict:
    """
    Refund a payment. Omit amount_cents for full refund.
    reason: 'duplicate' | 'fraudulent' | 'requested_by_customer'
    """
    stripe = get_stripe()
    params = {"payment_intent": payment_intent_id, "reason": reason}
    if amount_cents:
        params["amount"] = amount_cents
    refund = stripe.Refund.create(**params)
    return {"id": refund.id, "status": refund.status, "amount": refund.amount}


# ── Webhooks ──────────────────────────────────────────────────────────────────

def verify_webhook(payload: bytes, signature: str) -> dict:
    """
    Verify and parse a Stripe webhook event.
    ALWAYS verify the signature — never trust raw payload.
    Returns the parsed event dict or raises ValueError.

    Usage in FastAPI:
        @app.post("/webhooks/stripe")
        async def stripe_webhook(request: Request):
            payload = await request.body()
            sig = request.headers.get("stripe-signature")
            event = verify_webhook(payload, sig)
            handle_event(event)
    """
    stripe = get_stripe()
    webhook_secret = os.environ["STRIPE_WEBHOOK_SECRET"]
    try:
        event = stripe.Webhook.construct_event(payload, signature, webhook_secret)
        return dict(event)
    except stripe.error.SignatureVerificationError as e:
        raise ValueError(f"Invalid Stripe webhook signature: {e}")


def handle_webhook_event(event: dict) -> str:
    """
    Route webhook events to the right handler.
    Add your business logic in each branch.

    Key events to handle:
    - payment_intent.succeeded       → fulfil order
    - payment_intent.payment_failed  → notify customer
    - customer.subscription.created  → activate subscription
    - customer.subscription.deleted  → deactivate access
    - invoice.payment_failed         → send dunning email
    - customer.subscription.updated  → update plan in your DB
    """
    event_type = event["type"]
    data = event["data"]["object"]

    handlers = {
        "payment_intent.succeeded": lambda d: f"Order fulfilled for PI {d['id']}",
        "payment_intent.payment_failed": lambda d: f"Payment failed for PI {d['id']}",
        "customer.subscription.created": lambda d: f"Subscription created: {d['id']}",
        "customer.subscription.deleted": lambda d: f"Subscription cancelled: {d['id']}",
        "invoice.payment_failed": lambda d: f"Invoice payment failed: {d['id']}",
        "customer.subscription.updated": lambda d: f"Subscription updated: {d['id']}",
        "checkout.session.completed": lambda d: f"Checkout completed: {d['id']}",
    }

    handler = handlers.get(event_type)
    if handler:
        return handler(data)
    return f"Unhandled event type: {event_type}"


# ── Reporting / Analytics ─────────────────────────────────────────────────────

def get_balance() -> dict:
    """Get current Stripe account balance."""
    stripe = get_stripe()
    balance = stripe.Balance.retrieve()
    return {
        "available": [{"amount": b.amount, "currency": b.currency} for b in balance.available],
        "pending": [{"amount": b.amount, "currency": b.currency} for b in balance.pending],
    }


def list_transactions(limit: int = 20) -> list[dict]:
    stripe = get_stripe()
    txns = stripe.BalanceTransaction.list(limit=limit)
    return [{"id": t.id, "amount": t.amount, "fee": t.fee, "net": t.net, "type": t.type, "created": t.created} for t in txns.data]
