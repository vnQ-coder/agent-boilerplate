"""
eBay Skill — Browse API (search/buy) + Sell API (list/manage).

Official SDK: pip install ebaysdk  (legacy)
              Use httpx directly — more control, no legacy baggage
Official MCP: @ebay/npm-public-api-mcp (in .mcp.json)
Official Docs: https://developer.ebay.com/develop/apis

Auth: OAuth 2.0 Client Credentials (app-level) or Authorization Code (user-level)
Sandbox: https://api.sandbox.ebay.com
Production: https://api.ebay.com

Always check: https://developer.ebay.com/develop/apis/api-release-notes for latest changes
"""
import os
import base64
import httpx
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv()

EBAY_ENV = os.environ.get("EBAY_ENV", "production")  # 'sandbox' | 'production'
EBAY_BASE = "https://api.sandbox.ebay.com" if EBAY_ENV == "sandbox" else "https://api.ebay.com"
EBAY_AUTH_URL = f"https://{'api.sandbox' if EBAY_ENV == 'sandbox' else 'api'}.ebay.com/identity/v1/oauth2/token"

_token_cache: dict = {}


def _get_app_token() -> str:
    """Get OAuth application token (client credentials — no user context needed)."""
    global _token_cache
    now = datetime.now(timezone.utc).timestamp()
    if _token_cache.get("expires_at", 0) > now + 60:
        return _token_cache["access_token"]

    credentials = base64.b64encode(
        f"{os.environ['EBAY_CLIENT_ID']}:{os.environ['EBAY_CLIENT_SECRET']}".encode()
    ).decode()

    with httpx.Client(timeout=30) as client:
        r = client.post(
            EBAY_AUTH_URL,
            headers={"Authorization": f"Basic {credentials}", "Content-Type": "application/x-www-form-urlencoded"},
            data={"grant_type": "client_credentials", "scope": "https://api.ebay.com/oauth/api_scope"},
        )
        r.raise_for_status()
        data = r.json()
        _token_cache = {
            "access_token": data["access_token"],
            "expires_at": now + int(data.get("expires_in", 7200)),
        }
    return _token_cache["access_token"]


def _browse_headers() -> dict:
    return {
        "Authorization": f"Bearer {_get_app_token()}",
        "X-EBAY-C-MARKETPLACE-ID": "EBAY_US",
        "X-EBAY-C-ENDUSERCTX": "contextualLocation=country=US",
        "Content-Type": "application/json",
    }


def _sell_headers(user_token: str = None) -> dict:
    """Sell API requires a user OAuth token (authorization code flow)."""
    token = user_token or os.environ.get("EBAY_USER_ACCESS_TOKEN", "")
    if not token:
        raise ValueError("Sell API requires EBAY_USER_ACCESS_TOKEN (user authorization code flow)")
    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Content-Language": "en-US",
    }


# ══════════════════════════════════════════════════════════════════
# BROWSE API — search and buy
# ══════════════════════════════════════════════════════════════════

def search_items(query: str, limit: int = 20, category_ids: str = None,
                  filter: str = None, sort: str = "bestMatch") -> dict:
    """
    Search eBay listings.
    filter examples: "price:[10..50]", "buyingOptions:{FIXED_PRICE}", "itemLocationCountry:US"
    sort: 'bestMatch' | 'price' | '-price' | 'newlyListed' | 'endingSoonest'
    """
    params = {
        "q": query,
        "limit": limit,
        "sort": sort,
    }
    if category_ids:
        params["category_ids"] = category_ids
    if filter:
        params["filter"] = filter

    with httpx.Client(timeout=30) as client:
        r = client.get(f"{EBAY_BASE}/buy/browse/v1/item_summary/search",
                       headers=_browse_headers(), params=params)
        r.raise_for_status()
        data = r.json()
        items = data.get("itemSummaries", [])
        return {
            "total": data.get("total", 0),
            "items": [{
                "id": i.get("itemId"),
                "title": i.get("title"),
                "price": i.get("price", {}).get("value"),
                "currency": i.get("price", {}).get("currency"),
                "condition": i.get("condition"),
                "buying_options": i.get("buyingOptions", []),
                "seller": i.get("seller", {}).get("username"),
                "shipping_cost": i.get("shippingOptions", [{}])[0].get("shippingCost", {}).get("value"),
                "url": i.get("itemWebUrl"),
                "image": i.get("image", {}).get("imageUrl"),
            } for i in items],
        }


def get_item(item_id: str) -> dict:
    """Get full details for a specific eBay listing."""
    with httpx.Client(timeout=30) as client:
        r = client.get(f"{EBAY_BASE}/buy/browse/v1/item/{item_id}", headers=_browse_headers())
        r.raise_for_status()
        return r.json()


def search_by_image(image_url: str, limit: int = 10) -> dict:
    """Visual search — find similar items by image URL."""
    with httpx.Client(timeout=30) as client:
        r = client.post(
            f"{EBAY_BASE}/buy/browse/v1/item_summary/search_by_image",
            headers=_browse_headers(),
            params={"limit": limit},
            json={"imageUrl": image_url},
        )
        r.raise_for_status()
        return r.json()


def get_item_price_history(item_id: str) -> dict:
    """Check if an item has price history / best offer enabled."""
    item = get_item(item_id)
    return {
        "current_price": item.get("price"),
        "original_price": item.get("originalPriceTreatment"),
        "estimated_availabilities": item.get("estimatedAvailabilities", []),
    }


# ══════════════════════════════════════════════════════════════════
# SELL API — list and manage inventory (requires user token)
# ══════════════════════════════════════════════════════════════════

def create_inventory_item(sku: str, title: str, description: str,
                           condition: str, aspects: dict,
                           image_urls: list[str], quantity: int,
                           user_token: str = None) -> dict:
    """
    Create or update an inventory item.
    condition: 'NEW' | 'LIKE_NEW' | 'EXCELLENT' | 'VERY_GOOD' | 'GOOD' | 'ACCEPTABLE'
    aspects: category-specific attributes, e.g. {"Brand": ["Nike"], "Size": ["10"]}
    """
    payload = {
        "product": {
            "title": title,
            "description": description,
            "aspects": aspects,
            "imageUrls": image_urls,
        },
        "condition": condition,
        "availability": {
            "shipToLocationAvailability": {"quantity": quantity}
        },
    }
    with httpx.Client(timeout=30) as client:
        r = client.put(
            f"{EBAY_BASE}/sell/inventory/v1/inventory_item/{sku}",
            headers=_sell_headers(user_token),
            json=payload,
        )
        r.raise_for_status()
        return {"sku": sku, "status": "created" if r.status_code == 201 else "updated"}


def create_offer(sku: str, marketplace_id: str, category_id: str,
                  price_value: str, price_currency: str = "USD",
                  listing_duration: str = "GTC",
                  fulfillment_policy_id: str = None,
                  payment_policy_id: str = None,
                  return_policy_id: str = None,
                  user_token: str = None) -> dict:
    """
    Create an offer to list an inventory item.
    listing_duration: 'GTC' (Good Till Cancelled, recommended) | 'DAYS_3' | 'DAYS_7' | 'DAYS_30'
    """
    payload = {
        "sku": sku,
        "marketplaceId": marketplace_id,
        "format": "FIXED_PRICE",
        "availableQuantity": 1,
        "categoryId": category_id,
        "listingDescription": f"Listing for {sku}",
        "listingDuration": listing_duration,
        "pricingSummary": {
            "price": {"value": price_value, "currency": price_currency}
        },
        "merchantLocationKey": "default",
    }
    if fulfillment_policy_id:
        payload["fulfillmentPolicyId"] = fulfillment_policy_id
    if payment_policy_id:
        payload["paymentPolicyId"] = payment_policy_id
    if return_policy_id:
        payload["returnPolicyId"] = return_policy_id

    with httpx.Client(timeout=30) as client:
        r = client.post(f"{EBAY_BASE}/sell/inventory/v1/offer",
                        headers=_sell_headers(user_token), json=payload)
        r.raise_for_status()
        return r.json()


def publish_offer(offer_id: str, user_token: str = None) -> dict:
    """Publish an offer to make the listing live on eBay."""
    with httpx.Client(timeout=30) as client:
        r = client.post(f"{EBAY_BASE}/sell/inventory/v1/offer/{offer_id}/publish",
                        headers=_sell_headers(user_token))
        r.raise_for_status()
        return r.json()


def get_orders(filter: str = None, limit: int = 20, user_token: str = None) -> dict:
    """
    Get seller orders.
    filter examples: "orderfulfillmentstatus:{NOT_STARTED}", "creationdate:[2024-01-01T00:00:00Z..]"
    """
    params = {"limit": limit}
    if filter:
        params["filter"] = filter
    with httpx.Client(timeout=30) as client:
        r = client.get(f"{EBAY_BASE}/sell/fulfillment/v1/order",
                       headers=_sell_headers(user_token), params=params)
        r.raise_for_status()
        return r.json()


def ship_order(order_id: str, carrier_code: str, tracking_number: str,
               line_items: list[dict], user_token: str = None) -> dict:
    """
    Mark an order as shipped.
    carrier_code examples: 'USPS', 'UPS', 'FEDEX', 'DHL'
    line_items: [{"lineItemId": "...", "quantity": 1}]
    """
    payload = {
        "fulfillmentStartInstructions": [{
            "fulfillmentInstructionsType": "SHIP_TO",
            "shippingStep": {
                "shipTo": {},
                "shippingCarrierCode": carrier_code,
                "trackingNumber": tracking_number,
            },
        }],
        "lineItems": line_items,
    }
    with httpx.Client(timeout=30) as client:
        r = client.post(f"{EBAY_BASE}/sell/fulfillment/v1/order/{order_id}/shippingFulfillment",
                        headers=_sell_headers(user_token), json=payload)
        r.raise_for_status()
        return r.json()


def get_seller_analytics(user_token: str = None) -> dict:
    """Get seller performance metrics."""
    with httpx.Client(timeout=30) as client:
        r = client.get(f"{EBAY_BASE}/sell/analytics/v1/seller_standards_profile",
                       headers=_sell_headers(user_token))
        r.raise_for_status()
        return r.json()
