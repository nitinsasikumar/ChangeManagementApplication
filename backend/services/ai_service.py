"""Anthropic Claude integration for AI-powered change request analysis.

Falls back gracefully when ANTHROPIC_API_KEY is not set.
"""
import os
import json
import logging
from typing import Optional

logger = logging.getLogger(__name__)

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")


def analyze_change_request(title: str, description: str, risk_level: str) -> dict:
    """
    Use Claude to analyse a change request and return:
      - suggested_classification: "Standard" | "Emergency/Critical"
      - reasoning: brief explanation
      - risk_flags: list of specific risk concerns

    Returns a fallback dict if the API key is missing or the call fails.
    """
    if not ANTHROPIC_API_KEY:
        logger.warning("ANTHROPIC_API_KEY not set — returning mock AI analysis")
        return _mock_analysis(description)

    try:
        import anthropic

        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

        prompt = f"""You are a senior cybersecurity change management expert reviewing a proposed change.

Analyse the following change request and provide a structured JSON response only — no extra text.

Change Request:
  Title: {title}
  Description: {description}
  Stated Risk Level: {risk_level}

Provide:
1. suggested_classification — "Standard" or "Emergency/Critical"
   (Emergency/Critical if the change involves active threats, exploits, outages, or severe data risks)
2. reasoning — 2-3 sentences explaining your classification decision
3. risk_flags — list of up to 6 specific, actionable risk concerns for the CAB to consider

Respond ONLY with valid JSON in this exact format:
{{
  "suggested_classification": "Standard",
  "reasoning": "...",
  "risk_flags": ["...", "..."]
}}"""

        message = client.messages.create(
            model="claude-opus-4-5",
            max_tokens=800,
            messages=[{"role": "user", "content": prompt}],
        )

        response_text = message.content[0].text.strip()

        # Strip markdown code fences if Claude wraps the JSON
        if response_text.startswith("```"):
            response_text = response_text.split("```")[1]
            if response_text.startswith("json"):
                response_text = response_text[4:]

        result = json.loads(response_text)

        # Sanitise the classification value
        if result.get("suggested_classification") not in {"Standard", "Emergency/Critical"}:
            result["suggested_classification"] = "Standard"

        return result

    except Exception as exc:
        logger.error("AI analysis failed: %s", exc)
        return {
            "suggested_classification": "Standard",
            "reasoning": f"AI analysis unavailable: {str(exc)[:120]}",
            "risk_flags": ["Manual review required — AI analysis could not be completed"],
        }


def _mock_analysis(description: str) -> dict:
    """Simple keyword-based mock when API key is absent."""
    desc_lower = description.lower()
    emergency_keywords = {
        "exploit", "breach", "attack", "ransomware", "malware", "vulnerability",
        "zero-day", "critical", "emergency", "outage", "compromised", "incident",
    }
    is_emergency = any(kw in desc_lower for kw in emergency_keywords)

    return {
        "suggested_classification": "Emergency/Critical" if is_emergency else "Standard",
        "reasoning": (
            "Keywords in the description suggest an active security incident requiring immediate attention."
            if is_emergency
            else "No immediate threat indicators detected; standard change process recommended."
        ),
        "risk_flags": [
            "Verify that all stakeholders have been notified",
            "Ensure rollback procedures are documented",
            "Confirm change window does not conflict with business-critical operations",
            "Review firewall and access-control impacts",
        ],
    }
