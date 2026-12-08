"""A form that asks whether the application is automated, or asks the applicant to prove
they are human, is a wall. The only honest answer from an automated applier is yes, so the
job goes to the human's finish-by-hand pile instead of being answered or pushed through."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "agents"), str(ROOT / "app"), str(ROOT)]

import ats_forms  # noqa: E402
import jobs  # noqa: E402


def test_automation_question_is_a_wall():
    assert ats_forms.wall_reason("Are you applying via an automated script or spam?") == "captcha"


def test_prove_you_are_human_is_a_wall():
    assert ats_forms.wall_reason("To confirm you are a human applicant, please spell the word") == "captcha"


def test_wall_word_routes_to_the_human_pile():
    assert "captcha" in jobs._HUMAN_FINISHABLE


def test_ordinary_text_is_not_a_wall():
    for t in ("Built automated reporting dashboards for agency clients",
              "Human Resources Business Partner", "Location, Phone, LinkedIn"):
        assert ats_forms.wall_reason(t) == "", t
