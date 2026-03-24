# Workflow: Google Sheets Chatbot

## Objective
Let a user connect any Google Sheet by URL and ask questions about its data in plain English. The LLM receives the sheet data as context and answers questions, applies filters, computes aggregates, and performs analyses on demand.

## Required Inputs
| Input | Where | Notes |
|---|---|---|
| Google Sheet URL | Sidebar | Sheet must be shared as "Anyone with link → Viewer" |
| OpenRouter API key | Sidebar | From openrouter.ai/keys |
| Model ID | Sidebar dropdown or custom field | See model recommendations below |

## Step-by-Step

1. **User opens** `http://localhost:8501` (run `streamlit run app.py`)
2. **Enter Google Sheet URL** in the sidebar
3. **Enter OpenRouter API key** (stored in session only, never written to disk)
4. **Select a model** from the dropdown (or enter a custom OpenRouter model ID)
5. **Click "Load Sheet"** — the app fetches the sheet via CSV export, parses it, and stores it in session state
6. **Chat** — type any question in the chat input; the LLM receives the full CSV as context and responds

## Tools Used
- `tools/fetch_sheet.py` → `fetch_sheet(url)` — fetches and parses the Google Sheet
- `tools/query_llm.py` → `query_llm(messages, api_key, model)` — calls OpenRouter API
- `tools/query_llm.py` → `build_system_prompt(sheet_info)` — constructs the system prompt with sheet data

## Edge Cases

### Private sheet (403 error)
- **Symptom:** "Cannot access this sheet (403 Forbidden)"
- **Fix:** In Google Sheets → Share → Change to "Anyone with the link" → set to Viewer

### Invalid URL
- **Symptom:** "Could not find a Google Sheet ID in that URL"
- **Fix:** Make sure the URL contains `/spreadsheets/d/{ID}/`

### Empty sheet
- **Symptom:** "The sheet appears to be empty"
- **Fix:** Ensure the sheet has data in the first tab (or append `gid=` to the URL for a specific tab)

### Sheet too large
- **What happens:** Sheet is automatically truncated to 1,000 rows or ~60k characters (whichever triggers first). A warning is shown in the sidebar.
- **Workaround:** Filter the sheet in Google Sheets before sharing, or export a subset

### Bad API key (401)
- **Symptom:** "Invalid OpenRouter API key (401)"
- **Fix:** Check key at openrouter.ai/keys — make sure there are no leading/trailing spaces

### No credits (402)
- **Symptom:** "Insufficient OpenRouter credits (402)"
- **Fix:** Top up at openrouter.ai/credits, or switch to a free-tier model

### Rate limit (429)
- **Symptom:** "Rate limit hit (429)"
- **Fix:** Wait a few seconds and retry, or switch to a model with higher limits

## Known Limitations
- **Single tab only:** The CSV export always fetches the first tab. To access a different tab, add `#gid={tab_id}` to the URL — the app extracts and uses the `gid` parameter automatically.
- **Merged cells:** Google Sheets exports merged cells as empty values in the CSV. This may confuse the LLM for those columns.
- **Row/character caps:** Maximum 1,000 rows or ~60k characters of CSV context. Aggregates and totals only reflect the loaded portion for larger sheets.
- **No real-time updates:** If the sheet changes after loading, click "Load Sheet" again to refresh.
- **No code execution:** The LLM reasons over the CSV text — it does not run pandas or SQL. For very complex computations on large datasets, results may be approximate.

## Model Recommendations

| Use case | Recommended model |
|---|---|
| Fast, cheap, most questions | `google/gemini-flash-1.5` |
| Complex analysis, large context | `google/gemini-pro-1.5` |
| Best reasoning quality | `anthropic/claude-3.5-sonnet` |
| Budget / quick queries | `openai/gpt-4o-mini` |
| Free tier | `meta-llama/llama-3.1-70b-instruct` |

## Self-Improvement Notes
- If a model consistently produces wrong aggregates, try a stronger model or reduce the sheet size
- If the 60k character cap is hit frequently, consider adding a column-selection feature to drop irrelevant columns before building the CSV string
- OpenRouter occasionally returns non-200 for valid requests under high load — the error handler surfaces the status code; check openrouter.ai/status if errors persist
