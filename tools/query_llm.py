import requests


OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


def build_system_prompt(sheet_info: dict) -> str:
    rows, cols = sheet_info["shape"]
    columns = ", ".join(sheet_info["columns"])
    original_rows = sheet_info["original_rows"]

    truncation_note = ""
    if sheet_info["truncated"]:
        truncation_note = (
            f"\n\n⚠️ Note: This sheet has {original_rows:,} rows total, "
            f"but only the first {rows:,} rows are shown here due to {sheet_info['truncation_reason']}. "
            f"Answers about totals or aggregates reflect only the loaded portion."
        )

    return f"""You are an expert data analyst assistant. The user has loaded a Google Sheet into this session.

Sheet summary: {rows:,} rows × {cols} columns
Columns: {columns}{truncation_note}

DATA (CSV format):
```
{sheet_info['csv_string']}
```

Your job:
- Answer questions accurately based on the data above
- Apply filters when asked (e.g. "show rows where Sales > 1000")
- Calculate aggregates: sums, averages, counts, min/max, percentages
- Sort, rank, and compare values across categories
- Identify patterns, outliers, and trends
- Perform any analysis the user requests

Response guidelines:
- Use markdown tables to display filtered or sorted results
- Show your reasoning for calculations
- If the question cannot be answered from this data, say so clearly
- Be concise — lead with the answer, then explain if needed"""


def query_llm(messages: list, api_key: str, model: str) -> str:
    """
    Send a chat request to OpenRouter and return the assistant reply.

    Args:
        messages: Full message list including the system prompt as the first item.
        api_key:  OpenRouter API key.
        model:    OpenRouter model ID (e.g. "google/gemini-flash-1.5").

    Returns:
        str — the assistant's reply text.

    Raises:
        ValueError with a user-friendly message on API errors.
    """
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "http://localhost:8501",
        "X-Title": "Sheets Chatbot",
    }

    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.3,
    }

    try:
        response = requests.post(OPENROUTER_URL, headers=headers, json=payload, timeout=60)
    except requests.exceptions.Timeout:
        raise ValueError("The LLM request timed out. Try again or choose a faster model.")
    except requests.exceptions.ConnectionError:
        raise ValueError("Could not reach OpenRouter. Check your internet connection.")

    if response.status_code == 401:
        raise ValueError(
            "Invalid OpenRouter API key (401). "
            "Check your key at openrouter.ai/keys."
        )
    if response.status_code == 402:
        raise ValueError(
            "Insufficient OpenRouter credits (402). "
            "Top up your account at openrouter.ai/credits."
        )
    if response.status_code == 429:
        raise ValueError(
            "Rate limit hit (429). Wait a moment and try again, "
            "or switch to a model with higher rate limits."
        )
    if response.status_code >= 500:
        raise ValueError(
            f"OpenRouter server error ({response.status_code}). Try again in a moment."
        )
    if response.status_code != 200:
        raise ValueError(
            f"Unexpected API error ({response.status_code}): {response.text[:200]}"
        )

    try:
        data = response.json()
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, ValueError) as e:
        raise ValueError(f"Unexpected response format from OpenRouter: {e}\n\n{response.text[:300]}")
