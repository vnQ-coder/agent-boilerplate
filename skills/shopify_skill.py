"""
Shopify Skill — Admin API + Storefront API.

Official SDKs:
  pip install ShopifyAPI          (Admin API — Python)
  npm install @shopify/shopify-api (Admin API — Node)
  npm install @shopify/storefront-api-client (Storefront)

Official MCP: @shopify/dev-mcp (docs search, no auth), shopify-mcp-server (admin, needs token)
API Version: always check https://shopify.dev/docs/api/release-notes for latest (currently 2026-01)

Authentication:
  Admin API → Private App Access Token (SHOPIFY_ACCESS_TOKEN)
  Storefront API → Storefront Public Access Token (different from admin token)
"""
import os
import json
import httpx
from typing import Any
from dotenv import load_dotenv

load_dotenv()

SHOPIFY_API_VERSION = "2026-01"  # update each quarter — Shopify releases Jan, Apr, Jul, Oct


def _admin_headers() -> dict:
    return {
        "X-Shopify-Access-Token": os.environ["SHOPIFY_ACCESS_TOKEN"],
        "Content-Type": "application/json",
    }


def _admin_url(endpoint: str) -> str:
    domain = os.environ["SHOPIFY_STORE_DOMAIN"]  # e.g. my-store.myshopify.com
    return f"https://{domain}/admin/api/{SHOPIFY_API_VERSION}/{endpoint}"


def _storefront_headers() -> dict:
    return {
        "X-Shopify-Storefront-Access-Token": os.environ["SHOPIFY_STOREFRONT_TOKEN"],
        "Content-Type": "application/json",
    }


def _storefront_url() -> str:
    domain = os.environ["SHOPIFY_STORE_DOMAIN"]
    return f"https://{domain}/api/{SHOPIFY_API_VERSION}/graphql.json"


# ── Products (Admin API — REST) ───────────────────────────────────────────────

def list_products(limit: int = 50, status: str = "active") -> list[dict]:
    """List products from the store."""
    with httpx.Client() as client:
        r = client.get(
            _admin_url("products.json"),
            headers=_admin_headers(),
            params={"limit": limit, "status": status},
        )
        r.raise_for_status()
        return r.json().get("products", [])


def get_product(product_id: int) -> dict:
    with httpx.Client() as client:
        r = client.get(_admin_url(f"products/{product_id}.json"), headers=_admin_headers())
        r.raise_for_status()
        return r.json().get("product", {})


def create_product(title: str, body_html: str, vendor: str, product_type: str,
                   variants: list[dict], images: list[dict] = None) -> dict:
    """
    Create a product with variants.

    variants example:
    [{"price": "29.99", "sku": "SKU-001", "inventory_quantity": 100,
      "option1": "Small", "weight": 0.5, "weight_unit": "kg"}]
    """
    payload = {
        "product": {
            "title": title,
            "body_html": body_html,
            "vendor": vendor,
            "product_type": product_type,
            "variants": variants,
            "images": images or [],
        }
    }
    with httpx.Client() as client:
        r = client.post(_admin_url("products.json"), headers=_admin_headers(), json=payload)
        r.raise_for_status()
        return r.json().get("product", {})


def update_product(product_id: int, **fields) -> dict:
    with httpx.Client() as client:
        r = client.put(
            _admin_url(f"products/{product_id}.json"),
            headers=_admin_headers(),
            json={"product": {"id": product_id, **fields}},
        )
        r.raise_for_status()
        return r.json().get("product", {})


def update_inventory(inventory_item_id: int, location_id: int, quantity: int) -> dict:
    """Set inventory level at a specific location."""
    payload = {
        "location_id": location_id,
        "inventory_item_id": inventory_item_id,
        "available": quantity,
    }
    with httpx.Client() as client:
        r = client.post(_admin_url("inventory_levels/set.json"), headers=_admin_headers(), json=payload)
        r.raise_for_status()
        return r.json().get("inventory_level", {})


# ── Orders (Admin API) ────────────────────────────────────────────────────────

def list_orders(limit: int = 50, status: str = "any", financial_status: str = None) -> list[dict]:
    params = {"limit": limit, "status": status}
    if financial_status:
        params["financial_status"] = financial_status
    with httpx.Client() as client:
        r = client.get(_admin_url("orders.json"), headers=_admin_headers(), params=params)
        r.raise_for_status()
        return r.json().get("orders", [])


def get_order(order_id: int) -> dict:
    with httpx.Client() as client:
        r = client.get(_admin_url(f"orders/{order_id}.json"), headers=_admin_headers())
        r.raise_for_status()
        return r.json().get("order", {})


def fulfill_order(order_id: int, location_id: int, tracking_number: str = None,
                  tracking_company: str = None, notify_customer: bool = True) -> dict:
    """Create a fulfillment for an order."""
    payload = {
        "fulfillment": {
            "location_id": location_id,
            "notify_customer": notify_customer,
        }
    }
    if tracking_number:
        payload["fulfillment"]["tracking_number"] = tracking_number
    if tracking_company:
        payload["fulfillment"]["tracking_company"] = tracking_company
    with httpx.Client() as client:
        r = client.post(_admin_url(f"orders/{order_id}/fulfillments.json"), headers=_admin_headers(), json=payload)
        r.raise_for_status()
        return r.json().get("fulfillment", {})


def cancel_order(order_id: int, reason: str = "customer", email: bool = True) -> dict:
    with httpx.Client() as client:
        r = client.post(
            _admin_url(f"orders/{order_id}/cancel.json"),
            headers=_admin_headers(),
            json={"reason": reason, "email": email},
        )
        r.raise_for_status()
        return r.json().get("order", {})


def create_refund(order_id: int, refund_line_items: list[dict],
                  shipping: dict = None, notify: bool = True) -> dict:
    """
    Refund line items on an order.
    refund_line_items: [{"line_item_id": 123, "quantity": 1, "restock_type": "return"}]
    """
    payload = {
        "refund": {
            "notify": notify,
            "refund_line_items": refund_line_items,
            "shipping": shipping or {"full_refund": True},
        }
    }
    with httpx.Client() as client:
        r = client.post(_admin_url(f"orders/{order_id}/refunds.json"), headers=_admin_headers(), json=payload)
        r.raise_for_status()
        return r.json().get("refund", {})


# ── Customers (Admin API) ─────────────────────────────────────────────────────

def list_customers(limit: int = 50, query: str = None) -> list[dict]:
    params = {"limit": limit}
    if query:
        params["query"] = query  # e.g. "email:test@example.com"
    with httpx.Client() as client:
        r = client.get(_admin_url("customers.json"), headers=_admin_headers(), params=params)
        r.raise_for_status()
        return r.json().get("customers", [])


def create_customer(email: str, first_name: str, last_name: str,
                    phone: str = None, tags: str = None) -> dict:
    payload = {"customer": {"email": email, "first_name": first_name, "last_name": last_name}}
    if phone:
        payload["customer"]["phone"] = phone
    if tags:
        payload["customer"]["tags"] = tags
    with httpx.Client() as client:
        r = client.post(_admin_url("customers.json"), headers=_admin_headers(), json=payload)
        r.raise_for_status()
        return r.json().get("customer", {})


# ── Discounts (Admin API) ─────────────────────────────────────────────────────

def create_discount_code(title: str, code: str, value: float,
                          value_type: str = "percentage",
                          usage_limit: int = None) -> dict:
    """
    Create a discount code.
    value_type: 'percentage' | 'fixed_amount'
    value: 10 for 10% off, or 5.00 for $5 off
    """
    payload = {
        "price_rule": {
            "title": title,
            "value_type": value_type,
            "value": f"-{value}",
            "customer_selection": "all",
            "target_type": "line_item",
            "target_selection": "all",
            "allocation_method": "across",
            "starts_at": "2024-01-01T00:00:00Z",
            "usage_limit": usage_limit,
        }
    }
    with httpx.Client() as client:
        r = client.post(_admin_url("price_rules.json"), headers=_admin_headers(), json=payload)
        r.raise_for_status()
        price_rule_id = r.json()["price_rule"]["id"]
        r2 = client.post(
            _admin_url(f"price_rules/{price_rule_id}/discount_codes.json"),
            headers=_admin_headers(),
            json={"discount_code": {"code": code}},
        )
        r2.raise_for_status()
        return {"price_rule_id": price_rule_id, "discount_code": r2.json().get("discount_code", {})}


# ── Storefront API (GraphQL — for customer-facing queries) ────────────────────

def storefront_query(query: str, variables: dict = None) -> dict:
    """Execute a Storefront API GraphQL query (public, customer-facing)."""
    with httpx.Client() as client:
        r = client.post(
            _storefront_url(),
            headers=_storefront_headers(),
            json={"query": query, "variables": variables or {}},
        )
        r.raise_for_status()
        data = r.json()
        if "errors" in data:
            raise ValueError(f"Storefront GraphQL errors: {data['errors']}")
        return data.get("data", {})


def get_products_storefront(first: int = 10, after: str = None) -> dict:
    """Get products via Storefront API — safe for public-facing use."""
    query = """
    query GetProducts($first: Int!, $after: String) {
      products(first: $first, after: $after) {
        pageInfo { hasNextPage endCursor }
        edges {
          node {
            id title handle
            priceRange { minVariantPrice { amount currencyCode } }
            images(first: 1) { edges { node { url altText } } }
            variants(first: 5) {
              edges { node { id title price { amount currencyCode } availableForSale } }
            }
          }
        }
      }
    }
    """
    return storefront_query(query, {"first": first, "after": after})


# ── Webhooks ──────────────────────────────────────────────────────────────────

def register_webhook(topic: str, address: str, format: str = "json") -> dict:
    """
    Register a webhook for a specific event.
    topic examples: 'orders/create', 'products/update', 'customers/create',
                    'checkouts/create', 'fulfillments/create'
    """
    payload = {"webhook": {"topic": topic, "address": address, "format": format}}
    with httpx.Client() as client:
        r = client.post(_admin_url("webhooks.json"), headers=_admin_headers(), json=payload)
        r.raise_for_status()
        return r.json().get("webhook", {})


def verify_webhook(data: bytes, hmac_header: str) -> bool:
    """
    Verify Shopify webhook HMAC signature.
    ALWAYS verify before processing any webhook.
    """
    import base64, hmac as hmac_lib, hashlib
    secret = os.environ["SHOPIFY_WEBHOOK_SECRET"].encode("utf-8")
    digest = hmac_lib.new(secret, data, hashlib.sha256).digest()
    computed = base64.b64encode(digest).decode()
    return hmac_lib.compare_digest(computed, hmac_header)


# ── Analytics ────────────────────────────────────────────────────────────────

def get_store_stats() -> dict:
    """Get basic store statistics."""
    with httpx.Client() as client:
        orders_r = client.get(_admin_url("orders/count.json"), headers=_admin_headers(), params={"status": "any"})
        products_r = client.get(_admin_url("products/count.json"), headers=_admin_headers())
        customers_r = client.get(_admin_url("customers/count.json"), headers=_admin_headers())
        return {
            "total_orders": orders_r.json().get("count", 0),
            "total_products": products_r.json().get("count", 0),
            "total_customers": customers_r.json().get("count", 0),
        }
