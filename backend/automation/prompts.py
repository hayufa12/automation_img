"""
backend/automation/prompts.py

Prompt template for the single-turn Claude.ai research + generation conversation.

build_prompt — single prompt: Claude researches internally and outputs a JSON array of 10 prompts.
"""


def build_prompt(topic: str, niche: str, notes: str = "") -> str:
    """
    Return a single prompt that asks Claude to research the topic and immediately
    output 10 image prompts as a JSON array — no separate research turn.

    Args:
        topic:  Subject to research (e.g. "sustainable farming").
        niche:  Adobe Stock niche context (e.g. "agriculture").
        notes:  Optional additional instructions from the user.

    Returns:
        A multi-line string ready to submit to Claude.ai.
    """
    prompt = (
        f"You are an expert microstock photographer for Adobe Stock.\n\n"
        f"Topic: {topic}\n"
        f"Niche: {niche}\n\n"
        f"Research this topic internally — consider trending themes, seasonal demand, "
        f"market gaps, and commercial buyer needs for the '{niche}' niche on Adobe Stock. "
        f"Then generate exactly 10 commercially viable image prompts.\n\n"
        f"Each prompt MUST include ALL of the following:\n"
        f"- 16:9 landscape orientation (explicitly stated)\n"
        f"- No visible human faces\n"
        f"- Camera model (e.g. Canon EOS R5, Sony A7R IV, Nikon Z9)\n"
        f"- Shot type (e.g. wide-angle, close-up, aerial, macro)\n"
        f"- Lens focal length (e.g. 24-70mm f/2.8, 50mm f/1.4)\n"
        f"- Lighting conditions (e.g. golden hour, overcast diffused, blue hour)\n"
        f"- Specific place or setting\n"
        f"- Primary subjects\n"
        f"- Objects present in the scene\n\n"
        f"OUTPUT FORMAT — THIS IS MANDATORY:\n"
        f"Start your response with [ and end with ]. "
        f"Output ONLY a raw JSON array of exactly 10 objects. "
        f"No text before the [. No text after the ]. No code fences. No explanation.\n\n"
        f"Each object must have exactly these 4 keys:\n"
        f'  "prompt"   — full detailed image prompt string\n'
        f'  "title"    — Adobe Stock title (title-cased, suitable as filename)\n'
        f'  "keywords" — JSON array of exactly 50 strings\n'
        f'  "category" — Adobe Stock category string\n\n'
        f"Example (structure only — do not copy content):\n"
        f'[{{"prompt":"Wide-angle shot, 16:9 landscape...","title":"Urban Rooftop Garden",'
        f'"keywords":["urban","garden",...],"category":"Lifestyle"}}]'
    )
    if notes:
        prompt += f"\n\nAdditional instructions: {notes}"
    return prompt
