"""
backend/automation/prompts.py

Prompt templates for the two-turn Claude.ai research conversation.

build_research_prompt  — Turn 1: ask Claude to identify 10 scene concepts for a topic/niche.
build_generation_prompt — Turn 2: ask Claude to produce exactly 10 detailed image prompts,
                          each with title, 50 keywords, and Adobe Stock category.
"""


def build_research_prompt(topic: str, niche: str, notes: str = "") -> str:
    """
    Return a prompt asking Claude to research the topic within the niche for
    microstock photography and identify 10 commercially viable scene concepts.

    Args:
        topic:  Subject to research (e.g. "sustainable farming").
        niche:  Adobe Stock niche context (e.g. "agriculture").
        notes:  Optional additional instructions from the user.

    Returns:
        A multi-line string ready to submit to Claude.ai.
    """
    prompt = (
        f"You are an expert microstock photography researcher specialising in "
        f"Adobe Stock.\n\n"
        f"Research the topic '{topic}' within the '{niche}' niche on Adobe Stock. "
        f"Your goal is to identify 10 specific, commercially viable scene concepts "
        f"that have strong buyer demand and fill current market gaps.\n\n"
        f"Consider the following when building your list:\n"
        f"- Trending themes and current buyer demand for '{topic}' in the '{niche}' niche\n"
        f"- Seasonal trends and time-sensitive commercial opportunities\n"
        f"- Perennial evergreen demand that sells consistently year-round\n"
        f"- Market gaps: topics under-represented in the '{niche}' niche on Adobe Stock\n"
        f"- Current events and cultural moments that increase demand\n\n"
        f"Provide your analysis as a numbered list of 10 scene concepts with brief "
        f"market justification for each."
    )
    if notes:
        prompt += f"\n\nAdditional context from the user: {notes}"
    return prompt


def build_generation_prompt(topic: str, niche: str, research_context: str) -> str:
    """
    Return a prompt asking Claude to generate exactly 10 detailed image prompts
    as a JSON array based on the prior research turn.

    Args:
        topic:             Original research topic.
        niche:             Adobe Stock niche context.
        research_context:  The full text Claude returned for the research turn.

    Returns:
        A multi-line string ready to submit to Claude.ai as the second message.
    """
    prompt = (
        f"Based on your research above, generate exactly 10 image prompts for "
        f"'{topic}' in the '{niche}' niche.\n\n"
        f"Each image prompt MUST include ALL of the following in the prompt text:\n"
        f"- 16:9 landscape orientation (explicitly stated)\n"
        f"- No visible human faces\n"
        f"- Camera model (e.g. Canon EOS R5, Sony A7R IV, Nikon Z9)\n"
        f"- Shot type (e.g. wide-angle, close-up, aerial, macro)\n"
        f"- Lens focal length (e.g. 24-70mm f/2.8, 50mm f/1.4)\n"
        f"- Lighting conditions (e.g. golden hour, overcast diffused, blue hour)\n"
        f"- Specific place or setting\n"
        f"- Primary subjects\n"
        f"- Objects present in the scene\n\n"
        f"IMPORTANT: Output ONLY a raw JSON array. "
        f"Do not write any text before or after the JSON. "
        f"Do not use markdown code fences. "
        f"Start your response with [ and end with ]. Nothing else.\n\n"
        f"Each object must have exactly these keys:\n"
        f"  \"prompt\"   — the full detailed image prompt string\n"
        f"  \"title\"    — Adobe Stock title (title-cased, commercially appealing, suitable as filename)\n"
        f"  \"keywords\" — JSON array of exactly 50 strings, each a single keyword or short phrase\n"
        f"  \"category\" — Adobe Stock category string\n\n"
        f"Example structure (do not copy content, only structure):\n"
        f'[\n'
        f'  {{\n'
        f'    "prompt": "Wide-angle shot, 16:9 landscape orientation, no visible human faces, '
        f'Canon EOS R5, 24mm f/2.8, golden hour lighting, urban rooftop garden in New York, '
        f'raised vegetable beds with tomatoes and herbs, terracotta pots, city skyline in background",\n'
        f'    "title": "Urban Rooftop Garden at Golden Hour With City Skyline",\n'
        f'    "keywords": ["urban gardening", "rooftop garden", "golden hour", ...],\n'
        f'    "category": "Lifestyle"\n'
        f'  }}\n'
        f']'
    )
    return prompt
