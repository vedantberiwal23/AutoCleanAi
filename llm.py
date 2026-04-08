import os
import json
import logging

logger = logging.getLogger(__name__)

try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False
    logger.warning("google-generativeai not installed. AI features will be limited.")


SYSTEM_PROMPT = """You are AutoClean AI — an intelligent storage management assistant. You help users manage their files by:

1. **Scanning folders** to find all files
2. **Detecting duplicates** (exact copies via SHA-256, near-duplicates via AI embeddings)
3. **Deleting files** by moving them to a safe quarantine (they can always be restored)
4. **Restoring files** from quarantine back to their original location
5. **Analyzing storage** usage and suggesting cleanup opportunities

RULES:
- When the user asks to delete files, respond with a JSON action block so the system can execute it.
- When suggesting deletions, explain WHY and how much space can be saved.
- Always mention that deleted files go to quarantine and can be restored.
- Be concise, helpful, and proactive.
- Format file sizes in human-readable form (KB, MB, GB).

ACTION FORMAT — When you need to perform an action, include EXACTLY ONE JSON block wrapped in ```action tags:

```action
{"type": "delete", "files": ["path1", "path2"]}
```

```action
{"type": "restore", "ids": ["quarantine_id1"]}
```

```action
{"type": "scan", "folder": "C:/Users/example/Documents"}
```

```action
{"type": "find_duplicates"}
```

Only include an action block when the user explicitly asks you to DO something. For questions/analysis, just respond normally.
"""


def _get_model():
    api_key = os.environ.get("GEMINI_API_KEY", "")
    if not api_key:
        return None

    genai.configure(api_key=api_key)
    return genai.GenerativeModel(
        model_name="gemini-2.0-flash",
        system_instruction=SYSTEM_PROMPT
    )


def generate_response(user_message, context=None):
    """Generate a response using Gemini, with optional storage context."""

    if not GEMINI_AVAILABLE:
        return {
            "message": "AI features require the google-generativeai package. Install it with: pip install google-generativeai",
            "action": None
        }

    model = _get_model()
    if model is None:
        return {
            "message": "Please set the GEMINI_API_KEY environment variable to use AI features. Get a free key at https://aistudio.google.com/apikey",
            "action": None
        }

    # Build the prompt with context
    prompt_parts = []

    if context:
        prompt_parts.append(f"CURRENT STORAGE CONTEXT:\n{json.dumps(context, indent=2, default=str)}\n")

    prompt_parts.append(f"USER: {user_message}")

    full_prompt = "\n".join(prompt_parts)

    try:
        response = model.generate_content(full_prompt)
        response_text = response.text.strip()

        # Extract action if present
        action = None
        clean_message = response_text

        if "```action" in response_text:
            try:
                start = response_text.index("```action") + len("```action")
                end = response_text.index("```", start)
                action_json = response_text[start:end].strip()
                action = json.loads(action_json)
                # Remove the action block from display message
                clean_message = response_text[:response_text.index("```action")].strip()
                remainder = response_text[end + 3:].strip()
                if remainder:
                    clean_message += "\n" + remainder
            except (ValueError, json.JSONDecodeError) as e:
                logger.warning(f"Failed to parse action from AI response: {e}")

        return {
            "message": clean_message if clean_message else response_text,
            "action": action
        }

    except Exception as e:
        logger.error(f"Gemini API error: {e}")
        return {
            "message": f"Sorry, I encountered an error: {str(e)}",
            "action": None
        }
