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
    based on the prior research turn.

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
        f"Each image prompt MUST specify ALL of the following elements:\n"
        f"- 16:9 landscape orientation (explicitly stated)\n"
        f"- No visible human faces in the image\n"
        f"- Camera model (e.g. Canon EOS R5, Sony A7R IV, Nikon Z9)\n"
        f"- Shot type (e.g. wide-angle shot, close-up, aerial, macro)\n"
        f"- Lens focal length (e.g. 24-70mm f/2.8, 50mm f/1.4, 100-400mm)\n"
        f"- Lighting conditions (e.g. golden hour, overcast diffused light, blue hour)\n"
        f"- Specific place or setting (e.g. rural vineyard in Tuscany, urban rooftop garden)\n"
        f"- Subjects (what the primary subjects of the image are)\n"
        f"- Objects present in the scene\n\n"
        f"Each entry MUST also include:\n"
        f"- An Adobe Stock standard title suitable as a filename (descriptive, "
        f"title-cased, commercially appealing)\n"
        f"- Exactly 50 comma-separated keywords optimised for Adobe Stock search\n"
        f"- An Adobe Stock category\n\n"
        f"Use EXACTLY this output format for all 10 entries:\n\n"
        f"1. [DETAILED IMAGE PROMPT]\n"
        f"Title: [ADOBE STOCK TITLE]\n"
        f"Keywords: [keyword1, keyword2, ... exactly 50 keywords]\n"
        f"Category: [CATEGORY]\n\n"
        f"2. [DETAILED IMAGE PROMPT]\n"
        f"Title: [ADOBE STOCK TITLE]\n"
        f"Keywords: [keyword1, keyword2, ... exactly 50 keywords]\n"
        f"Category: [CATEGORY]\n\n"
        f"(Repeat for all 10)\n\n"
        f"Output ONLY the 10 items in the format above. "
        f"No introductions, no conclusions, no commentary."
    )
    return prompt
