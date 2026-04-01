"""
Meta Skill — Facebook, Instagram, WhatsApp Business APIs.

Official SDKs:
  pip install facebook-sdk          (basic Graph API)
  pip install httpx                 (recommended — direct Graph API calls)
  WhatsApp: Meta Cloud API (no official Python SDK — use httpx)

Official Docs:
  Graph API: https://developers.facebook.com/docs/graph-api
  WhatsApp: https://developers.facebook.com/docs/whatsapp/cloud-api
  Instagram: https://developers.facebook.com/docs/instagram-api
  Ads: https://developers.facebook.com/docs/marketing-api

Always use the latest Graph API version — check developers.facebook.com/docs/graph-api/changelog
Current stable: v22.0
"""
import os
import httpx
from dotenv import load_dotenv

load_dotenv()

GRAPH_API_VERSION = "v22.0"
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_API_VERSION}"


def _graph_get(endpoint: str, params: dict = None, token: str = None) -> dict:
    token = token or os.environ["META_ACCESS_TOKEN"]
    with httpx.Client(timeout=30) as client:
        r = client.get(
            f"{GRAPH_BASE}/{endpoint}",
            params={"access_token": token, **(params or {})},
        )
        r.raise_for_status()
        data = r.json()
        if "error" in data:
            raise ValueError(f"Graph API error: {data['error']['message']} (code {data['error']['code']})")
        return data


def _graph_post(endpoint: str, payload: dict = None, token: str = None) -> dict:
    token = token or os.environ["META_ACCESS_TOKEN"]
    with httpx.Client(timeout=30) as client:
        r = client.post(
            f"{GRAPH_BASE}/{endpoint}",
            json={**(payload or {}), "access_token": token},
        )
        r.raise_for_status()
        data = r.json()
        if "error" in data:
            raise ValueError(f"Graph API error: {data['error']['message']}")
        return data


# ══════════════════════════════════════════════════════════════════
# WHATSAPP BUSINESS CLOUD API
# ══════════════════════════════════════════════════════════════════

def _wa_headers() -> dict:
    return {
        "Authorization": f"Bearer {os.environ['WHATSAPP_ACCESS_TOKEN']}",
        "Content-Type": "application/json",
    }


def _wa_url(path: str = "") -> str:
    phone_id = os.environ["WHATSAPP_PHONE_NUMBER_ID"]
    return f"{GRAPH_BASE}/{phone_id}/messages{path}"


def wa_send_text(to: str, message: str, preview_url: bool = False) -> dict:
    """
    Send a plain text WhatsApp message.
    to: phone number with country code, no +, no spaces (e.g. '14155238886')
    """
    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": to,
        "type": "text",
        "text": {"preview_url": preview_url, "body": message},
    }
    with httpx.Client(timeout=30) as client:
        r = client.post(_wa_url(), headers=_wa_headers(), json=payload)
        r.raise_for_status()
        return r.json()


def wa_send_template(to: str, template_name: str, language_code: str = "en_US",
                     components: list[dict] = None) -> dict:
    """
    Send an approved WhatsApp message template.
    Templates must be pre-approved by Meta before use.

    components example (for a template with a header image + body variables):
    [
        {"type": "header", "parameters": [{"type": "image", "image": {"link": "https://..."}}]},
        {"type": "body", "parameters": [{"type": "text", "text": "John"}, {"type": "text", "text": "$50"}]},
    ]
    """
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "template",
        "template": {
            "name": template_name,
            "language": {"code": language_code},
            "components": components or [],
        },
    }
    with httpx.Client(timeout=30) as client:
        r = client.post(_wa_url(), headers=_wa_headers(), json=payload)
        r.raise_for_status()
        return r.json()


def wa_send_interactive_buttons(to: str, body_text: str, buttons: list[dict]) -> dict:
    """
    Send an interactive message with reply buttons (max 3).

    buttons example:
    [{"id": "confirm", "title": "Yes, confirm"}, {"id": "cancel", "title": "Cancel"}]
    """
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "interactive",
        "interactive": {
            "type": "button",
            "body": {"text": body_text},
            "action": {
                "buttons": [{"type": "reply", "reply": b} for b in buttons[:3]]
            },
        },
    }
    with httpx.Client(timeout=30) as client:
        r = client.post(_wa_url(), headers=_wa_headers(), json=payload)
        r.raise_for_status()
        return r.json()


def wa_send_media(to: str, media_type: str, media_url: str, caption: str = None) -> dict:
    """
    Send media (image, video, document, audio).
    media_type: 'image' | 'video' | 'document' | 'audio'
    """
    media_payload: dict = {"link": media_url}
    if caption and media_type in ("image", "video", "document"):
        media_payload["caption"] = caption
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": media_type,
        media_type: media_payload,
    }
    with httpx.Client(timeout=30) as client:
        r = client.post(_wa_url(), headers=_wa_headers(), json=payload)
        r.raise_for_status()
        return r.json()


def wa_verify_webhook(mode: str, token: str, challenge: str) -> str | None:
    """Verify WhatsApp webhook subscription during setup."""
    if mode == "subscribe" and token == os.environ["WHATSAPP_WEBHOOK_VERIFY_TOKEN"]:
        return challenge
    return None


def wa_parse_webhook(body: dict) -> list[dict]:
    """
    Parse incoming WhatsApp webhook payload into a list of message events.
    Returns list of dicts with: from, message_id, type, text/media, timestamp
    """
    messages = []
    for entry in body.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for msg in value.get("messages", []):
                messages.append({
                    "from": msg.get("from"),
                    "message_id": msg.get("id"),
                    "timestamp": msg.get("timestamp"),
                    "type": msg.get("type"),
                    "text": msg.get("text", {}).get("body") if msg.get("type") == "text" else None,
                    "media_id": msg.get(msg.get("type"), {}).get("id") if msg.get("type") != "text" else None,
                })
    return messages


# ══════════════════════════════════════════════════════════════════
# INSTAGRAM GRAPH API (Business/Creator accounts only)
# ══════════════════════════════════════════════════════════════════

def ig_get_media(ig_user_id: str, limit: int = 20) -> list[dict]:
    """List recent media posts from an Instagram business account."""
    data = _graph_get(
        f"{ig_user_id}/media",
        params={"fields": "id,caption,media_type,media_url,thumbnail_url,timestamp,like_count,comments_count", "limit": limit},
    )
    return data.get("data", [])


def ig_create_post(ig_user_id: str, image_url: str, caption: str) -> dict:
    """
    Publish a photo to Instagram Business account.
    Two-step: create container → publish.
    """
    # Step 1: Create media container
    container = _graph_post(f"{ig_user_id}/media", {"image_url": image_url, "caption": caption})
    container_id = container["id"]

    # Step 2: Publish the container
    result = _graph_post(f"{ig_user_id}/media_publish", {"creation_id": container_id})
    return {"container_id": container_id, "media_id": result.get("id")}


def ig_create_story(ig_user_id: str, image_url: str) -> dict:
    """Publish an image as an Instagram Story."""
    container = _graph_post(f"{ig_user_id}/media", {"image_url": image_url, "media_type": "IMAGE", "is_story": True})
    result = _graph_post(f"{ig_user_id}/media_publish", {"creation_id": container["id"]})
    return {"media_id": result.get("id")}


def ig_get_insights(ig_user_id: str, metric: str = "reach,impressions,profile_views",
                     period: str = "day") -> dict:
    """
    Get Instagram account insights.
    metric: comma-separated list of metrics
    period: 'day' | 'week' | 'month' | 'lifetime'
    """
    return _graph_get(
        f"{ig_user_id}/insights",
        params={"metric": metric, "period": period},
    )


def ig_reply_to_comment(comment_id: str, message: str) -> dict:
    """Reply to an Instagram comment."""
    return _graph_post(f"{comment_id}/replies", {"message": message})


# ══════════════════════════════════════════════════════════════════
# FACEBOOK PAGE API
# ══════════════════════════════════════════════════════════════════

def fb_get_page_info(page_id: str) -> dict:
    """Get Facebook Page info (name, category, fan_count, etc.)."""
    return _graph_get(f"{page_id}", params={"fields": "id,name,category,fan_count,website,about"})


def fb_create_post(page_id: str, message: str, link: str = None,
                   page_access_token: str = None) -> dict:
    """
    Publish a post to a Facebook Page.
    Requires page_access_token (different from user access token).
    """
    payload = {"message": message}
    if link:
        payload["link"] = link
    if page_access_token:
        payload["access_token"] = page_access_token
    return _graph_post(f"{page_id}/feed", payload)


def fb_get_page_posts(page_id: str, limit: int = 20) -> list[dict]:
    data = _graph_get(
        f"{page_id}/feed",
        params={"fields": "id,message,created_time,likes.summary(true),comments.summary(true)", "limit": limit},
    )
    return data.get("data", [])


def fb_get_page_insights(page_id: str, metric: str,
                          period: str = "day", since: str = None, until: str = None) -> dict:
    """
    Get Facebook Page insights.
    metric examples: 'page_impressions', 'page_engaged_users', 'page_fans'
    period: 'day' | 'week' | 'days_28' | 'month' | 'lifetime'
    """
    params = {"metric": metric, "period": period}
    if since:
        params["since"] = since
    if until:
        params["until"] = until
    return _graph_get(f"{page_id}/insights", params=params)


# ══════════════════════════════════════════════════════════════════
# META ADS (Marketing API)
# ══════════════════════════════════════════════════════════════════

def ads_list_campaigns(ad_account_id: str, limit: int = 20) -> list[dict]:
    """List campaigns for an ad account."""
    data = _graph_get(
        f"act_{ad_account_id}/campaigns",
        params={"fields": "id,name,status,objective,daily_budget,lifetime_budget", "limit": limit},
    )
    return data.get("data", [])


def ads_get_campaign_insights(campaign_id: str, date_preset: str = "last_30d") -> dict:
    """
    Get performance metrics for a campaign.
    date_preset: 'today' | 'yesterday' | 'last_7d' | 'last_30d' | 'last_quarter'
    """
    return _graph_get(
        f"{campaign_id}/insights",
        params={
            "fields": "impressions,clicks,spend,cpc,cpm,ctr,reach,actions",
            "date_preset": date_preset,
        },
    )


def ads_create_campaign(ad_account_id: str, name: str, objective: str,
                         daily_budget_cents: int, status: str = "PAUSED") -> dict:
    """
    Create a new ad campaign.
    objective: 'OUTCOME_AWARENESS' | 'OUTCOME_TRAFFIC' | 'OUTCOME_ENGAGEMENT'
               'OUTCOME_LEADS' | 'OUTCOME_APP_PROMOTION' | 'OUTCOME_SALES'
    status: 'PAUSED' (always start paused — review before activating)
    """
    return _graph_post(f"act_{ad_account_id}/campaigns", {
        "name": name,
        "objective": objective,
        "daily_budget": str(daily_budget_cents),
        "status": status,
        "special_ad_categories": [],
    })


def ads_get_audiences(ad_account_id: str) -> list[dict]:
    """List saved and custom audiences for an ad account."""
    data = _graph_get(
        f"act_{ad_account_id}/customaudiences",
        params={"fields": "id,name,subtype,approximate_count"},
    )
    return data.get("data", [])
