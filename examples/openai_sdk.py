"""Route OpenAI Python SDK calls through the compliance gateway.

Start the gateway with `ai-harness serve` or `ai-harness demo`, then create a key with
`ai-harness keys create --tenant default --role client --name openai-sdk` and export
`AIH_API_KEY=aih_...`. The OpenAI SDK always sends the key as an Authorization header.
"""

import os

from openai import OpenAI

client = OpenAI(
    base_url=os.environ.get("AIH_BASE_URL", "http://127.0.0.1:8080/api/v1"),
    api_key=os.environ.get("AIH_API_KEY", "replace-with-aih-key"),
)

response = client.chat.completions.create(
    model="gpt-4o-mini",
    messages=[{"role": "user", "content": "Contact max.mustermann@example.com about invoice 42."}],
    extra_body={"metadata": {"purpose_id": "customer_support", "locale": "en"}},
)

print(response.choices[0].message.content)
compliance = (response.model_extra or {}).get("compliance")
print(compliance)
