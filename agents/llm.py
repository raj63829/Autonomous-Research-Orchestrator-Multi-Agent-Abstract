"""
Single shared entry point for calling the LLM. 

Supports both Google Gemini API (via direct HTTP REST requests) and Anthropic Claude
depending on which API key is configured in the environment.
"""

import os
import time
import httpx
from anthropic import Anthropic

_anthropic_client: Anthropic | None = None

def get_anthropic_client() -> Anthropic:
    global _anthropic_client
    if _anthropic_client is None:
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError("ANTHROPIC_API_KEY is not set.")
        _anthropic_client = Anthropic(api_key=api_key)
    return _anthropic_client

def ask_anthropic(system: str, prompt: str, max_tokens: int = 1500) -> str:
    """Query Anthropic Claude."""
    client = get_anthropic_client()
    model = os.environ.get("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest")

    extra_headers = {"anthropic-beta": "prompt-caching-2024-07-31"}
    response = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": prompt}],
    )

    parts = [block.text for block in response.content if block.type == "text"]
    return "\n".join(parts).strip()

def parse_retry_delay(data: dict) -> float | None:
    """Extract retry delay seconds from Google RPC QuotaFailure metadata if present."""
    try:
        details = data.get("error", {}).get("details", [])
        for detail in details:
            if detail.get("@type") == "type.googleapis.com/google.rpc.RetryInfo":
                delay_str = detail.get("retryDelay", "")
                if delay_str.endswith("s"):
                    return float(delay_str[:-1])
    except Exception:
        pass
    return None


def ask_gemini(system: str, prompt: str, max_tokens: int = 1500) -> str:
    """Query Google Gemini API using REST endpoint with model fallback and exponential backoff retries."""
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("Neither GEMINI_API_KEY nor GOOGLE_API_KEY is set.")

    primary_model = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite")
    candidates = ["gemini-3.1-flash-lite", "gemini-3.5-flash", "gemini-3.1-pro-preview", "gemini-3-flash-preview"]
    
    # Build unique list of models to try, starting with the primary model
    models_to_try = [primary_model]
    for candidate in candidates:
        if candidate not in models_to_try:
            models_to_try.append(candidate)

    headers = {
        "Content-Type": "application/json"
    }
    
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": prompt}]
            }
        ],
        "systemInstruction": {
            "parts": [{"text": system}]
        },
        "generationConfig": {
            "maxOutputTokens": max_tokens,
            "temperature": 0.2
        }
    }
    
    gemini_errors = []
    
    for model in models_to_try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        max_retries = 2
        delay = 2.0  # seconds
        
        print(f"Trying Gemini model: {model}...")
        for attempt in range(max_retries + 1):
            try:
                response = httpx.post(url, json=payload, headers=headers, timeout=30.0)
                if response.status_code == 200:
                    data = response.json()
                    try:
                        text = data["candidates"][0]["content"]["parts"][0]["text"]
                        return text.strip()
                    except (KeyError, IndexError) as e:
                        raise RuntimeError(f"Failed to parse Gemini response: {data}. Error: {e}")
                
                # Check for 429 quota error where retry won't help immediately, or 404/403
                if response.status_code == 429:
                    try:
                        err_data = response.json()
                        err_msg = err_data.get("error", {}).get("message", "")
                        if "limit: 0" in err_msg or "Quota exceeded" in err_msg:
                            print(f"Model {model} has 0 limit or quota exceeded. Skipping to next model fallback...")
                            gemini_errors.append(f"Model {model} failed (Quota exceeded): {response.text}")
                            break
                    except Exception:
                        pass
                
                # If rate limited (429) or transient error (5xx)
                if response.status_code in (429, 500, 502, 503, 504):
                    if attempt < max_retries:
                        sleep_time = delay
                        if response.status_code == 429:
                            try:
                                err_data = response.json()
                                parsed_delay = parse_retry_delay(err_data)
                                if parsed_delay is not None:
                                    sleep_time = parsed_delay + 1.0
                            except Exception:
                                pass
                        print(f"Gemini API model {model} rate limited ({response.status_code}). Sleeping {sleep_time:.1f}s before retry...")
                        time.sleep(sleep_time)
                        delay *= 2
                        continue
                
                # If we get a 404, 403, or other non-retryable error, do not retry this model
                gemini_errors.append(f"Model {model} failed with status {response.status_code}: {response.text}")
                break
            except httpx.HTTPError as exc:
                if attempt < max_retries:
                    time.sleep(delay)
                    delay *= 2
                    continue
                gemini_errors.append(f"Model {model} connection error: {exc}")
                break
                
    raise RuntimeError(
        "All Gemini models failed. Errors:\n" + "\n".join(gemini_errors)
    )


def ask_huggingface(system: str, prompt: str, max_tokens: int = 1500) -> str:
    """Query Hugging Face serverless API using OpenAI-compatible chat completions endpoint."""
    api_key = os.environ.get("HF_API_KEY") or os.environ.get("HUGGINGFACE_API_KEY")
    if not api_key:
        raise RuntimeError("Neither HF_API_KEY nor HUGGINGFACE_API_KEY is set.")

    model = os.environ.get("HF_MODEL", "meta-llama/Llama-3.3-70B-Instruct")
    url = "https://api-inference.huggingface.co/v1/chat/completions"
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt}
        ],
        "max_tokens": max_tokens,
        "temperature": 0.2
    }
    
    max_retries = 3
    delay = 2.0
    
    for attempt in range(max_retries + 1):
        try:
            response = httpx.post(url, json=payload, headers=headers, timeout=40.0)
            if response.status_code == 200:
                data = response.json()
                try:
                    return data["choices"][0]["message"]["content"].strip()
                except (KeyError, IndexError) as e:
                    raise RuntimeError(f"Failed to parse Hugging Face response: {data}. Error: {e}")
            
            # Hugging Face serverless model loading code is 503; transient overload is 503 / 429
            if response.status_code in (429, 500, 502, 503, 504):
                if attempt < max_retries:
                    time.sleep(delay)
                    delay *= 2
                    continue
            
            raise RuntimeError(f"Hugging Face API returned status {response.status_code}: {response.text}")
        except httpx.ConnectError as exc:
            # DNS resolution failure or refused connection — persistent, no point retrying
            raise RuntimeError(f"Hugging Face API unreachable (DNS/network): {exc}") from exc
        except httpx.TimeoutException as exc:
            # Timeout is transient — retry with backoff
            if attempt < max_retries:
                time.sleep(delay)
                delay *= 2
                continue
            raise RuntimeError(f"Hugging Face API timed out after {max_retries} retries: {exc}") from exc



def ask_llm(system: str, prompt: str, max_tokens: int = 2000) -> str:
    """Send a request to the configured LLM provider and return the response."""
    errors = []

    # Check if Hugging Face key is set
    hf_key = os.environ.get("HF_API_KEY") or os.environ.get("HUGGINGFACE_API_KEY")
    if hf_key and "your-" not in hf_key:
        try:
            return ask_huggingface(system, prompt, max_tokens)
        except Exception as e:
            err_msg = f"Hugging Face API failed: {e}"
            print(err_msg)
            errors.append(err_msg)
            
    # Check if Gemini key is set
    gemini_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if gemini_key:
        try:
            return ask_gemini(system, prompt, max_tokens)
        except Exception as e:
            err_msg = f"Gemini API failed: {e}"
            print(err_msg)
            errors.append(err_msg)
            
            # Try Claude fallback if available
            anthropic_key = os.environ.get("ANTHROPIC_API_KEY")
            if anthropic_key:
                try:
                    print("Falling back to Anthropic Claude...")
                    return ask_anthropic(system, prompt, max_tokens)
                except Exception as ae:
                    errors.append(f"Claude API failed: {ae}")
            
    # Default to Anthropic Claude if Gemini wasn't tried
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY")
    if anthropic_key and not gemini_key:
        try:
            return ask_anthropic(system, prompt, max_tokens)
        except Exception as e:
            errors.append(f"Claude API failed: {e}")
        
    raise RuntimeError(
        "All LLM providers failed. Errors:\n" + "\n".join(errors)
    )


