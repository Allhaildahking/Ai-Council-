# Provider configuration

Set `COUNCIL_PROVIDERS` to a JSON array in your API environment. Each entry points to an OpenAI-compatible chat-completions endpoint.

Example using Groq and OpenRouter:

```json
[
  {
    "id": "groq-llama",
    "name": "Llama via Groq",
    "base_url": "https://api.groq.com/openai/v1",
    "api_key_env": "GROQ_API_KEY",
    "model": "llama-3.3-70b-versatile"
  },
  {
    "id": "openrouter-qwen",
    "name": "Qwen via OpenRouter",
    "base_url": "https://openrouter.ai/api/v1",
    "api_key_env": "OPENROUTER_API_KEY",
    "model": "qwen/qwen3-8b"
  }
]
```

Add the referenced API keys as separate environment variables. Provider free tiers and model availability can change; check each provider's current limits. Never put keys in frontend code or commit them.
