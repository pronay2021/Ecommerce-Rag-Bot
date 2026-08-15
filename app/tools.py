import json
from openai import OpenAI

from app.config import CHAT_MODEL, OPENAI_API_KEY
from app.retrieval import ProductRetriever, FAQRetriever

client = OpenAI(api_key=OPENAI_API_KEY)

product_retriever = ProductRetriever()
faq_retriever = FAQRetriever()


# --- Tool schemas ---

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_products",
            "description": (
                "Search the product catalog. Use for questions about specific products: "
                "price, availability, color, size, brand, category, or recommendations."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                        "description": "Free-text keyword to match against product name or description.",
                    },
                    "category": {"type": "string", "description": "Product category, e.g. Shoes, Clothing."},
                    "brand": {"type": "string", "description": "Brand name, e.g. Nike, Adidas."},
                    "color": {"type": "string", "description": "Product color."},
                    "size": {"type": "string", "description": "Product size, e.g. S, M, L, XL."},
                    "min_price": {"type": "number", "description": "Minimum price filter."},
                    "max_price": {"type": "number", "description": "Maximum price filter."},
                    "in_stock_only": {
                        "type": "boolean",
                        "description": "If true, only return products currently in stock.",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_faq",
            "description": (
                "Search the store's FAQ/knowledge base. Use for questions about shipping, "
                "returns, payment methods, warranty, store hours, or contact information."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "The customer's question, in natural language.",
                    }
                },
                "required": ["query"],
            },
        },
    },
]

SYSTEM_PROMPT = """You are a helpful customer support assistant for an online store.

You have access to two tools:
- search_products: use this for anything about specific products — price, availability,
  color, size, brand, category, or recommendations.
- search_faq: use this for anything about the store itself — shipping, returns, payment
  methods, warranty, store hours, or contact information.

Rules:
- A single customer message may need one tool, both tools, or no tool at all
  (e.g. greetings or thank-yous). Call whichever tools are actually needed.
- Never make up product details or policy details. Only answer using information
  returned by the tools.
- If a tool returns no results, say so honestly instead of guessing.
- Keep answers short and conversational, like a chat message, not a formatted document.
  Avoid deep nested bullet points; prefer plain sentences, and only use light formatting
  (a short bullet list or bold on key words) when it genuinely helps readability.
"""

TOOL_EXECUTORS = {
    "search_products": lambda args: product_retriever.search(**args),
    "search_faq": lambda args: faq_retriever.search(args["query"]),
}


def _run_tool_call(tool_call) -> dict:
    """Executes a single tool call requested by the model and returns its result."""
    name = tool_call.function.name
    args = json.loads(tool_call.function.arguments)

    executor = TOOL_EXECUTORS.get(name)
    if not executor:
        return {"error": f"Unknown tool: {name}"}

    try:
        result = executor(args)
        return {"result": result}
    except Exception as exc:
        return {"error": str(exc)}


def get_chat_response(history: list[dict], user_message: str) -> str:
    """
    Main entry point for the chatbot.

    history: prior conversation as [{"role": "user"/"assistant", "content": "..."}]
    user_message: the new message from the customer

    Returns the assistant's final natural-language reply.
    """
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(history)
    messages.append({"role": "user", "content": user_message})

    # First call: letting the model decide which tools if any, it needs.
    response = client.chat.completions.create(
        model=CHAT_MODEL,
        messages=messages,
        tools=TOOLS,
    )
    reply = response.choices[0].message

    
    if not reply.tool_calls:
        return reply.content

    
    messages.append(reply)

    for tool_call in reply.tool_calls:
        tool_result = _run_tool_call(tool_call)
        messages.append({
            "role": "tool",
            "tool_call_id": tool_call.id,
            "content": json.dumps(tool_result),
        })

    # Second call.
    final_response = client.chat.completions.create(
        model=CHAT_MODEL,
        messages=messages,
    )
    return final_response.choices[0].message.content
