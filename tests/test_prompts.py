"""
tests/test_prompts.py

Unit tests for backend/automation/prompts.py.

Tests cover:
  - build_research_prompt: style and elements injection, omission when empty, topic/niche preservation
  - build_generation_prompt: style and elements injection, omission when empty, mandatory fields
"""

from backend.automation.prompts import build_research_prompt, build_generation_prompt


def test_build_research_prompt_includes_style():
    result = build_research_prompt("sunset", "nature", style="editorial, shallow DOF")
    assert "editorial, shallow DOF" in result


def test_build_research_prompt_includes_elements_when_provided():
    result = build_research_prompt("sunset", "nature", elements="bamboo, terracotta pots")
    assert "bamboo, terracotta pots" in result


def test_build_research_prompt_omits_elements_label_when_empty():
    result = build_research_prompt("sunset", "nature", elements="")
    assert "Required elements" not in result


def test_build_research_prompt_omits_style_line_when_empty():
    result = build_research_prompt("sunset", "nature", style="")
    assert "Photography style" not in result


def test_build_research_prompt_preserves_topic_and_niche():
    result = build_research_prompt("mountain lakes", "travel", style="cinematic")
    assert "mountain lakes" in result
    assert "travel" in result


def test_build_generation_prompt_includes_style():
    result = build_generation_prompt(style="cinematic, wide-angle")
    assert "cinematic, wide-angle" in result


def test_build_generation_prompt_includes_elements_when_provided():
    result = build_generation_prompt(style="editorial", elements="red umbrella, cobblestones")
    assert "red umbrella, cobblestones" in result


def test_build_generation_prompt_omits_elements_line_when_empty():
    result = build_generation_prompt(style="editorial", elements="")
    assert "Must include these specific elements" not in result


def test_build_generation_prompt_omits_style_line_when_empty():
    result = build_generation_prompt(style="")
    assert "Photography style and composition" not in result


def test_build_generation_prompt_preserves_mandatory_fields():
    result = build_generation_prompt(style="any style")
    assert "16:9 landscape orientation" in result
    assert "No visible human faces" in result
    assert "Camera model" in result
    assert "Shot type" in result
