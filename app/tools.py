import json
from openai import OpenAI

from app.config import CHAT_MODEL, MAX_TOOL_ROUNDS, OPENAI_API_KEY
from app.prompts import SYSTEM_PROMPT
from app.retrieval import ProductRetriever, FAQRetriever

client = OpenAI(api_key=OPENAI_API_KEY, timeout=30, max_retries=2)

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
                        "description": (
                            "Words to match against product name or description, e.g. 'running'. "
                            "Don't repeat the brand, color or category here."
                        ),
                    },
                    # The allowed values come from the catalog, so the model can't invent a category.
                    "category": {"type": "string", "enum": product_retriever.values("category")},
                    "brand": {"type": "string", "description": "Brand name, e.g. Nike, Adidas."},
                    "color": {"type": "string", "description": "Product color."},
                    "size": {"type": "string", "description": "Product size, e.g. S, M, L, XL, 42."},
                    "min_price": {"type": "number", "description": "Minimum price in BDT."},
                    "max_price": {"type": "number", "description": "Maximum price in BDT."},
                    "in_stock_only": {
                        "type": "boolean",
                        "description": "If true, only return products currently in stock.",
                    },
                    "sort_by": {
                        "type": "string",
                        "enum": ["price_asc", "price_desc"],
                        "description": "Use price_asc for cheapest, price_desc for most expensive.",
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

TOOL_EXECUTORS = {
    "search_products": lambda args: product_retriever.search(**args),
    "search_faq": lambda args: faq_retriever.search(args["query"]),
}


def _run_tool_call(tool_call) -> dict:
    """Executes a single tool call requested by the model and returns its result."""
    name = tool_call.function.name

    executor = TOOL_EXECUTORS.get(name)
    if not executor:
        return {"error": f"Unknown tool: {name}"}

    try:
        args = json.loads(tool_call.function.arguments)
        return {"result": executor(args)}
    except Exception as exc:
        # The error goes back to the model so it can correct its arguments.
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

    # The model can call tools, look at the results, and call tools again.
    # In the last round tools are switched off, so it always ends with an answer.
    for round_number in range(MAX_TOOL_ROUNDS + 1):
        is_last_round = round_number == MAX_TOOL_ROUNDS
        response = client.chat.completions.create(
            model=CHAT_MODEL,
            messages=messages,
            tools=TOOLS,
            tool_choice="none" if is_last_round else "auto",
            temperature=0,
        )

        reply = response.choices[0].message
        if not reply.tool_calls:
            break

        messages.append(reply)
        for tool_call in reply.tool_calls:
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": json.dumps(_run_tool_call(tool_call)),
            })

    return reply.content or "Sorry, I couldn't find an answer to that."
