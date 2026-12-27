from typing import Any, Dict, List

# OpenAI/Groq-compatible function calling JSON schemas
TOOL_SCHEMAS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_order_details",
            "description": (
                "Verify a customer's identity using order ID and the last 4 digits of their phone number, "
                "then retrieve authoritative order details, delivery notes, and policy eligibility. "
                "Never call without both order_id and phone_last_four."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "Order ID such as ORD-101, ORD-102, ORD-103, ORD-104, ORD-105, ORD-106.",
                    },
                    "phone_last_four": {
                        "type": "string",
                        "description": "Exactly 4 digits representing the last four digits of the customer's phone number.",
                    },
                },
                "required": ["order_id", "phone_last_four"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "cancel_order",
            "description": (
                "Cancel an order ONLY IF it has already been verified in this active call, "
                "its status is Processing, Aria has explicitly asked for cancellation confirmation mentioning the order ID, "
                "and the customer has replied with a clear yes."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "The verified order ID to cancel, e.g., ORD-103.",
                    },
                },
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "transfer_to_human",
            "description": (
                "Create a human support handoff card when: (1) a product arrived damaged or defective, "
                "(2) the customer explicitly requests a human representative, or "
                "(3) the customer's question falls outside known Aura Skincare policies."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "reason": {
                        "type": "string",
                        "description": "Concise reason for the handoff (e.g., Damaged product ORD-106, Customer requested human support, Policy info unavailable).",
                    },
                    "summary": {
                        "type": "string",
                        "description": "Short factual summary of the issue and any next steps needed.",
                    },
                },
                "required": ["reason", "summary"],
            },
        },
    },
]
