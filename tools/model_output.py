"""Local checks for the small structured output schema used by both builders and critics."""


def conforms(value, node):
    kind = node["type"]
    if kind == "object":
        props = node["properties"]
        return (isinstance(value, dict) and value.keys() == props.keys()
                and all(conforms(value[k], sub) for k, sub in props.items()))
    if kind == "array":
        return isinstance(value, list) and all(conforms(v, node["items"]) for v in value)
    if kind == "boolean":
        return type(value) is bool
    return (kind == "string" and isinstance(value, str)
            and ("enum" not in node or value in node["enum"]))


def response_text(result):
    """Accept one completed assistant message. Reasoning may accompany the answer."""
    output = result.get("output")
    if (result.get("error") is not None or result.get("incomplete_details") is not None
            or not isinstance(output, list) or not all(isinstance(i, dict) for i in output)):
        return None
    messages = [i for i in output if i.get("type") != "reasoning"]
    if len(messages) != 1:
        return None
    message = messages[0]
    parts = message.get("content")
    if (message.get("type") != "message" or message.get("role") != "assistant"
            or message.get("status") != "completed" or not isinstance(parts, list)
            or len(parts) != 1 or not isinstance(parts[0], dict)
            or parts[0].get("type") != "output_text"):
        return None
    return parts[0].get("text")
