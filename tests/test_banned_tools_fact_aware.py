"""The banned-tool gate bans tools NOT ON THE OWNER'S RESUME, not a fixed list.

It was written against one person's resume and shipped absolute, so an inherited install
had 11 of 28 honest resume variants flagged for Salesforce, Jira and Shopify, tools its
owner's resume names. The anti-fabrication intent stays: a tool the resume never mentions
is still rejected.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "app"), str(ROOT / "agents")]

import resume_tailor as rt  # noqa: E402

TAG = "Marketing Operations Manager | CRM and Automation"
SUM = ("Marketing operations manager who builds the systems that make growth repeatable. "
       "Ran paid search, lifecycle email and reporting for agency clients, rebuilt the CRM "
       "pipeline, and automated the handoffs between sales and delivery so nothing waited on "
       "a person to move it. Tools: HubSpot, Salesforce, Zapier, Google Analytics.")


def _v(facts=None):
    if facts is None:
        return rt.validate(TAG, SUM, set())
    return rt.validate(TAG, SUM, rt.allowed_numbers(facts), facts=facts)


def test_summary_fixture_clears_the_length_gate():
    assert 280 <= len(SUM) <= 700


def test_tool_the_resume_lists_passes():
    assert _v("Skills: HubSpot, Salesforce, Zapier, Google Analytics") is None


def test_tool_the_resume_never_mentions_is_still_banned():
    assert _v("Skills: HubSpot, Zapier, Google Analytics") == "banned tool: salesforce"


def test_without_facts_the_list_stays_absolute():
    assert _v() == "banned tool: salesforce"


def test_resume_side_match_respects_word_boundaries():
    # "segments" on the resume must not whitelist the Segment CDP
    s = SUM.replace("Salesforce", "Segment")
    facts = "Skills: HubSpot, Zapier, Google Analytics. Built customer segments."
    assert rt.validate(TAG, s, rt.allowed_numbers(facts), facts=facts) == "banned tool: segment"
