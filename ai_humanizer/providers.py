"""Official Hugging Face demos. Config discovery never makes network requests."""

import os


def cloud_presets():
    key_available = bool(os.environ.get("HF_TOKEN", "").strip())
    return [
        {
            "provider": "Hugging Face Spaces",
            "model": model,
            "space": space,
            "base_url": base_url,
            "api_name": "/humanize",
            "key_env": "HF_TOKEN",
            "key_available": key_available,
            "enabled": False,
        }
        for model, space, base_url in (
            ("akhaliq/open-humanizer-4b", "akhaliq/open-humanizer-4b-demo",
             "https://akhaliq-open-humanizer-4b-demo.hf.space"),
            ("jialinyyzz/humanizer", "jialinyyzz/humanizer",
             "https://jialinyyzz-humanizer.hf.space"),
        )
    ]
