"""
backend/automation/prompts.py

Prompt templates for the two-turn Claude.ai research + generation conversation.

build_research_prompt  — Turn 1: ask Claude to research the topic and share findings.
build_generation_prompt — Turn 2: ask Claude to generate 10 JSON prompts from its research.
"""


def build_research_prompt(
    topic: str,
    niche: str,
    notes: str = "",
    style: str = "",
    elements: str = "",
) -> str:
    """
    Turn 1 — Research prompt.

    Args:
        topic:    Subject to research (e.g. "sustainable farming").
        niche:    Adobe Stock niche context (e.g. "agriculture").
        notes:    Optional additional instructions from the user.
        style:    Photography style and composition preferences (e.g. "editorial, shallow DOF").
        elements: Optional specific objects/mood/atmosphere constraints (e.g. "bamboo, terracotta pots").

    Returns:
        A multi-line string ready to submit to Claude.ai.
    """
    prompt = (
        f"You are an expert microstock photographer and visual content strategist for Adobe Stock.\n\n"
        f"Topic: {topic}\n"
        f"Niche: {niche}\n"
    )
    if style:
        prompt += f"Photography style: {style}\n"
    if elements:
        prompt += f"Required elements: {elements}\n"
    prompt += (
        f"\nResearch this topic thoroughly. Analyze and share your findings on:\n"
        f"- Trending visual themes and aesthetics in the '{niche}' niche\n"
        f"- Seasonal demand patterns and timing\n"
        f"- Market gaps and underserved visual concepts\n"
        f"- Commercial buyer needs and primary use cases\n"
        f"- Color palettes, moods, and compositional styles performing well\n\n"
        f"Be specific and detailed — your analysis will be used in the next step to generate image prompts.\n\n"
        f"IMPORTANT: Respond in plain paragraphs only. No tables, no bullet lists, no markdown headers, no charts."
    )
    if notes:
        prompt += f"\n\nAdditional context: {notes}"
    return prompt


def build_generation_prompt(style: str = "", elements: str = "") -> str:
    """
    Turn 2 — Generation prompt.

    Args:
        style:    Photography style and composition preferences to weave into every prompt.
        elements: Optional specific elements to require in every prompt.

    Returns:
        A multi-line string ready to submit to Claude.ai.
    """
    requirements = (
        "- 16:9 landscape orientation (explicitly stated)\n"
        "- No visible human faces\n"
        "- Camera model (e.g. Canon EOS R5, Sony A7R IV, Nikon Z9)\n"
        "- Shot type (e.g. wide-angle, close-up, aerial, macro)\n"
        "- Lens focal length (e.g. 24-70mm f/2.8, 50mm f/1.4)\n"
        "- Lighting conditions (e.g. golden hour, overcast diffused, blue hour)\n"
        "- Specific place or setting\n"
        "- Primary subjects\n"
        "- Objects present in the scene\n"
    )
    if style:
        requirements += f"- Photography style and composition: {style}\n"
    if elements:
        requirements += f"- Must include these specific elements: {elements}\n"

    return (
        "Based on your research above, generate exactly 10 commercially viable image prompts "
        "for Adobe Stock.\n\n"
        "Each prompt MUST include ALL of the following:\n"
        + requirements + "\n"
        "OUTPUT FORMAT — THIS IS MANDATORY:\n"
        "Start your response with [ and end with ]. "
        "Output ONLY a raw JSON array of exactly 10 objects. "
        "No text before the [. No text after the ]. No code fences. No explanation.\n\n"
        "Each object must have exactly these 4 keys:\n"
        '  "prompt"   — full detailed image prompt string\n'
        '  "title"    — Adobe Stock title (title-cased, suitable as filename)\n'
        '  "keywords" — JSON array of exactly 50 strings\n'
        '  "category" — Adobe Stock category string\n\n'
        "Example (structure only — do not copy content):\n"
        '[{"prompt":"Wide-angle shot, 16:9 landscape...","title":"Urban Rooftop Garden",'
        '"keywords":["urban","garden",...],"category":"Lifestyle"}]'
    )
