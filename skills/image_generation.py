"""
Image Generation Skill — DALL-E 3, Stable Diffusion, Flux.

Use cases: content creation, mockups, diagrams, product images.
"""
import os
import base64
from dataclasses import dataclass


@dataclass
class GeneratedImage:
    url: str
    revised_prompt: str
    b64_data: str = ""


def generate_dalle3(prompt: str, size: str = "1024x1024", quality: str = "standard") -> GeneratedImage:
    """
    Generate an image with DALL-E 3.
    size: '1024x1024' | '1792x1024' | '1024x1792'
    quality: 'standard' | 'hd'
    """
    from openai import OpenAI
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    response = client.images.generate(
        model="dall-e-3",
        prompt=prompt,
        size=size,
        quality=quality,
        n=1,
    )
    image = response.data[0]
    return GeneratedImage(url=image.url, revised_prompt=image.revised_prompt or prompt)


def generate_flux(prompt: str, width: int = 1024, height: int = 1024) -> GeneratedImage:
    """
    Generate an image with Flux (via Replicate).
    Flux is the current state-of-the-art open model (2026).
    """
    import replicate
    output = replicate.run(
        "black-forest-labs/flux-1.1-pro",
        input={"prompt": prompt, "width": width, "height": height},
    )
    return GeneratedImage(url=str(output), revised_prompt=prompt)


def generate(prompt: str, provider: str = "dalle3") -> str:
    """Unified interface — returns image URL."""
    if provider == "dalle3":
        return generate_dalle3(prompt).url
    if provider == "flux":
        return generate_flux(prompt).url
    raise ValueError(f"Unknown provider: {provider}")
