"""Use the compliance gateway as the base URL for LangChain's OpenAI-compatible chat model.

Create a key with `ai-harness keys create --tenant default --role client --name langchain`
and export `AIH_API_KEY=aih_...`. Every call then passes through risk classification,
PII redaction, grounding gates and the hash-chained audit trail.
"""

import os

from langchain_openai import ChatOpenAI

llm = ChatOpenAI(
    model="gpt-4o-mini",
    base_url=os.environ.get("AIH_BASE_URL", "http://127.0.0.1:8080/api/v1"),
    api_key=os.environ.get("AIH_API_KEY", "replace-with-aih-key"),
)

reply = llm.invoke("Summarise the customer request about invoice 42.")
print(reply.content)
