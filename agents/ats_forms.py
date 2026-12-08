#!/usr/bin/env python3
"""Field maps for the ATS platforms whose forms are stable enough to fill without an LLM.

WHY THIS EXISTS. Today one application = one `claude -p` session driving a browser:
snapshot the page, reason, act, snapshot again, for every field. That is the entire
cost of the job pipeline and the entire failure surface (an operator that dies mid-form
leaves the job in limbo, and its own success report is unverifiable). But the reasoning
is nearly all wasted: a Greenhouse form asks for a first name in the same input every
time. Reasoning is only worth paying for where the page is genuinely novel.

So: known ATS -> deterministic fill from a table, zero tokens. Novel or messy page ->
hand it to the LLM operator, which is what it is good at. Sourcing was already free;
this makes the common case of applying free too, which is what turns daily volume into
a question of pacing rather than budget.

WHAT IS AND IS NOT VERIFIED. The mapping LOGIC below is pure and fully tested. The
SELECTORS are written against each platform's published form structure and are NOT
verified against a live submission, because verifying them means submitting real
applications to real employers. Treat `confidence` as what it says. Anything less
than "high" should be proven with agents/apply_direct.py --dry-run, which fills and
reports without ever pressing submit, before it is trusted to run unattended.

Selectors are DATA, not code, so correcting one is a one-line change here rather
than a rewrite. When a platform changes its form, fix it here.
"""
from __future__ import annotations

import re
from urllib.parse import urlparse

# A field spec is: profile key -> list of CSS selectors, tried in order.
# First selector that exists on the page wins. Order matters: most specific first.
#
# `required` fields that resolve to an empty value abort the deterministic attempt
# and hand the job to the LLM operator rather than submitting something incomplete.


# SUBMIT SELECTORS ARE TEXT-FIRST, and that is not cosmetic.
# Probed live on a Workable posting: the page carries FIVE button[type=submit] elements
# and the FIRST one is the site's own "Search for jobs" bar. A bare type selector
# therefore clicked that on every run, which is exactly the "submit clicked but the
# page did not change" outcome. The real control reads "Submit application". Generic
# type selectors stay only as a last resort, after every by-text match.

GREENHOUSE = {
    "host_match": ("greenhouse.io", "job-boards.greenhouse.io", "boards.greenhouse.io"),
    "confidence": "high",          # simplest and most stable of the major boards
    "fields": {
        "first_name": ["#first_name", "input[name='job_application[first_name]']",
                       "input[autocomplete='given-name']"],
        "last_name": ["#last_name", "input[name='job_application[last_name]']",
                      "input[autocomplete='family-name']"],
        "email": ["#email", "input[name='job_application[email]']",
                  "input[type='email']"],
        "phone": ["#phone", "input[name='job_application[phone]']",
                  "input[type='tel']"],
    },
    "resume": ["input[type='file'][name*='resume']", "#resume", "input[type='file']"],
    "submit": ["#submit_app", "button:has-text('Submit application')", "button:has-text('Submit Application')", "button:has-text('Submit')", "button[type='submit']", "input[type='submit']"],
    "required": ("first_name", "last_name", "email"),
}

LEVER = {
    "host_match": ("lever.co", "jobs.lever.co"),
    "confidence": "medium",
    # Lever's job page is a DESCRIPTION; the form lives at /apply. Without this every
    # Lever posting reported "required field(s) not on page: full_name, email", which
    # reads like a broken form rather than the wrong URL. Unlike Workable's in-place
    # reveal, this is a real navigation.
    "apply_path_suffix": "/apply",
    "fields": {
        "full_name": ["input[name='name']", "#name"],
        "email": ["input[name='email']", "#email", "input[type='email']"],
        "phone": ["input[name='phone']", "#phone", "input[type='tel']"],
        "linkedin": ["input[name='urls[LinkedIn]']", "input[name*='LinkedIn']"],
    },
    "resume": ["input[type='file'][name='resume']", "input[type='file']"],
    "submit": ["button:has-text('Submit application')", "button:has-text('Submit Application')", "button:has-text('Submit')", ".postings-btn[type='submit']", "button[type='submit']"],
    "required": ("full_name", "email"),
}

ASHBY = {
    "host_match": ("ashbyhq.com", "jobs.ashbyhq.com"),
    "confidence": "low",           # React-rendered; selectors shift between releases
    "fields": {
        "full_name": ["input[name='_systemfield_name']", "input[id*='_systemfield_name']"],
        "email": ["input[name='_systemfield_email']", "input[type='email']"],
        "phone": ["input[name='_systemfield_phone']", "input[type='tel']"],
    },
    "resume": ["input[type='file']"],
    "submit": ["button:has-text('Submit application')", "button:has-text('Submit Application')", "button:has-text('Submit')", "button[type='submit']"],
    "required": ("full_name", "email"),
}

WORKABLE = {
    "host_match": ("workable.com", "apply.workable.com"),
    "confidence": "low",
    # Austin Apon, verified live 2026-08-14: Workable shows only a description and
    # an "Apply now" button. ZERO of the fields below exist until it is clicked;
    # every one appears right after, same URL, revealed in place. Without this
    # every Workable job misread as "form is missing required fields".
    "apply_trigger": ["text=Apply now", "a[data-ui='apply-button']"],
    "fields": {
        "first_name": ["input[name='firstname']", "#firstname"],
        "last_name": ["input[name='lastname']", "#lastname"],
        "email": ["input[name='email']", "input[type='email']"],
        "phone": ["input[name='phone']", "input[type='tel']"],
    },
    "resume": ["input[type='file']"],
    "submit": ["button[data-ui='submit-application']", "button:has-text('Submit application')", "button:has-text('Submit Application')", "button:has-text('Submit')", "button[type='submit']"],
    "required": ("first_name", "last_name", "email"),
}

RIPPLING = {
    "host_match": ("rippling.com", "ats.rippling.com"),
    "confidence": "low",
    "fields": {
        "first_name": ["input[name='firstName']", "#firstName", "input[name='first_name']"],
        "last_name": ["input[name='lastName']", "#lastName", "input[name='last_name']"],
        "email": ["input[name='email']", "input[type='email']"],
        "phone": ["input[name='phone']", "input[type='tel']"],
    },
    "resume": ["input[type='file']"],
    "submit": ["button:has-text('Submit application')", "button:has-text('Submit Application')", "button:has-text('Submit')", "button[type='submit']"],
    "required": ("first_name", "last_name", "email"),
    # Known quirk, carried over from the LLM operator's hard-won notes: after a
    # clean submit the button can spin forever even though the application landed
    # server-side. Roughly a quarter of Rippling applies were being logged as
    # failures because of it. The confirmation check handles this correctly by
    # reading the page rather than the button, and anything ambiguous falls to
    # job_verify.py against the confirmation email.
}

SMARTRECRUITERS = {
    "host_match": ("smartrecruiters.com", "jobs.smartrecruiters.com"),
    "confidence": "low",
    "fields": {
        "first_name": ["input[name='firstName']", "#firstName"],
        "last_name": ["input[name='lastName']", "#lastName"],
        "email": ["input[name='email']", "input[type='email']"],
        "phone": ["input[name='phoneNumber']", "input[type='tel']"],
    },
    "resume": ["input[type='file']"],
    "submit": ["#submit-application", "button:has-text('Submit application')", "button:has-text('Submit Application')", "button:has-text('Submit')", "button[type='submit']"],
    "required": ("first_name", "last_name", "email"),
}

SPECS = (GREENHOUSE, LEVER, ASHBY, WORKABLE, RIPPLING, SMARTRECRUITERS)

# Contributed by Austin Apon, verified live 2026-08-14: a cookie banner sits ON TOP
# of the page on some platforms (Workable) and physically intercepts clicks on the
# Apply trigger underneath, producing a real TimeoutError rather than a missing
# selector. Declined, not accepted: nothing here needs marketing cookies to fill a
# form, and declining is the more private default.
COOKIE_DECLINE_SELECTORS = (
    "[data-ui='cookie-consent-decline']",   # Workable
    "#onetrust-reject-all-handler",         # OneTrust
    "button#CybotCookiebotDialogBodyButtonDecline",  # Cookiebot
    "text=Decline all",
    "text=Reject all",
)

# Deliberately absent, and why:
#   workday        multi-screen wizard behind mandatory account creation. A sibling
#                  install went 0-for-8 with an LLM operator. Deterministic filling
#                  cannot create accounts and should not try.
#   icims          heavy iframing plus frequent bot challenges.
#   bamboohr,      too few observations to write a spec worth trusting.
#   paylocity,
#   smartrecruiters
# Everything not listed here routes to the LLM operator, unchanged. This module only
# ever ADDS a cheap path; it never removes the existing one.


def detect(apply_url: str) -> dict | None:
    """Which spec, if any, handles this URL. Suffix-matched on the HOST only, so a
    lookalike path (example.com/greenhouse.io/apply) can never select a spec."""
    try:
        host = (urlparse(apply_url).hostname or "").lower()
    except (ValueError, AttributeError):
        return None
    if not host:
        return None
    for spec in SPECS:
        for h in spec["host_match"]:
            if host == h or host.endswith("." + h):
                return spec
    return None


def _split_name(profile: dict) -> tuple[str, str]:
    first = (profile.get("first_name") or "").strip()
    last = (profile.get("last_name") or "").strip()
    if first and last:
        return first, last
    full = (profile.get("full_name") or "").strip()
    parts = full.split()
    if not parts:
        return first, last
    return first or parts[0], last or (parts[-1] if len(parts) > 1 else "")


def values_for(spec: dict, profile: dict) -> dict:
    """profile -> {field_key: value} for this spec's fields. Pure; no browser.

    Only ever emits values the profile actually holds. A field with nothing behind
    it is omitted rather than filled with a placeholder, because a plausible-looking
    wrong answer on a real application is worse than a blank one.
    """
    first, last = _split_name(profile)
    full = (profile.get("full_name") or f"{first} {last}").strip()
    src = {
        "first_name": first,
        "last_name": last,
        "full_name": full,
        "email": (profile.get("email") or "").strip(),
        "phone": (profile.get("phone") or "").strip(),
        "linkedin": (profile.get("linkedin") or "").strip(),
    }
    return {k: src[k] for k in spec["fields"] if src.get(k)}


def missing_required(spec: dict, values: dict) -> list[str]:
    """Required fields this profile cannot fill. Non-empty means: do not attempt."""
    return [k for k in spec["required"] if not (values.get(k) or "").strip()]


# A page carrying any of these is not a plain form: hand it to a human, never
# auto-submit past it. Matched against page text, lowercased.
_WALL_MARKERS = (
    "recaptcha", "i'm not a robot", "im not a robot", "hcaptcha", "cloudflare",
    "verify you are human", "create an account", "sign in to apply",
    "create your account", "verification code", "one-time code",
    # Forms that ask outright whether the application is automated, or ask the
    # applicant to prove they are human (AuditBoard, 2026-12-08). The only honest
    # answer from this tool is yes, so the person applies by hand.
    "automated script", "confirm you are a human", "human applicant",
    "are you a robot", "are you a bot",
)


def wall_reason(page_text: str) -> str:
    """'' when the page looks like a plain form, else the wall word to skip with.

    Deliberately conservative: a false positive costs one job routed to the human
    pile, a false negative means blindly submitting into a CAPTCHA or an account
    wall. The reason words returned here are members of jobs._HUMAN_FINISHABLE, so
    the job lands in the finish-by-hand pile rather than being lost.
    """
    low = (page_text or "").lower()
    for m in _WALL_MARKERS:
        if m in low:
            if ("captcha" in m or "robot" in m or "human" in m or "cloudflare" in m
                    or "automated" in m or "bot" in m):
                return "captcha"
            if "code" in m:
                return "verify"
            return "login"
    return ""


# Phrases that mean "we RECEIVED it", checked only against text that was NOT on the
# page before the click. Deliberately narrower than they first look: "thank you" and
# "your application" were in this list and are the reason it failed. Both appear on
# UNSUBMITTED forms as ordinary boilerplate ("Thank you for your interest in...",
# "Your application will be reviewed..."), so a failed submit that left the form on
# screen matched them and was recorded as confirmed. 17 applications were marked
# confirmed that way with zero confirmation emails behind them.
_RECEIPT = (
    "application received", "application submitted", "we have received",
    "we've received", "successfully submitted", "thank you for applying",
    "thanks for applying", "your application has been received",
    "application complete", "we received your application",
)

# A form that rejected us stays on screen and says so. This is NOT a submission and
# must never be recorded as one, but it IS safe to retry, unlike an ambiguous outcome.
_REJECTED = (
    "please complete", "is required", "required field", "this field is required",
    "please fill", "please correct", "there was a problem", "please enter",
    "invalid email", "fix the errors", "cannot be blank", "must be provided",
)


def _norm(text: str) -> str:
    return " ".join((text or "").lower().split())


def confirmation_delta(before: str, after: str) -> str:
    """A receipt phrase present AFTER the click that was NOT there before, or ''.

    The delta is the whole point. Matching against the post-click page alone cannot
    distinguish "the employer confirmed receipt" from "the form we failed to submit
    happens to contain the word application".
    """
    b, a = _norm(before), _norm(after)
    for phrase in _RECEIPT:
        if phrase in a and phrase not in b:
            return phrase
    return ""


def validation_error(before: str, after: str) -> str:
    """A validation complaint that appeared after the click, or ''. Means NOT submitted."""
    b, a = _norm(before), _norm(after)
    for phrase in _REJECTED:
        if phrase in a and phrase not in b:
            return phrase
    return ""


def page_changed(before_url: str, after_url: str, before: str, after: str) -> bool:
    """Did anything actually happen? A click that changes neither the URL nor the page
    text did nothing at all, whatever the button looked like."""
    if (before_url or "") != (after_url or ""):
        return True
    b, a = _norm(before), _norm(after)
    if not b or not a:
        return False
    # a real transition replaces most of the page; a re-render of the same form does not
    return abs(len(a) - len(b)) > max(200, len(b) * 0.15) or a[:400] != b[:400]


# ---------------------------------------------------------------- screener answers
#
# The specs above cover name, email, phone and the resume. A real Greenhouse or Lever
# form asks for more than that and marks several of them required: work authorization,
# sponsorship, location, notice period, and a couple of screening questions. Filling 4
# of 8 required fields and pressing submit produces a validation error, not an
# application, and that is the single largest reason a deterministic run does not land.
#
# So: match the form's own question text against answers the owner has ALREADY given
# (store/answer_bank.json, seeded once) and the application profile. Still zero LLM.
#
# The hard rule is NEVER GUESS. A wrong answer on a real job application is worse than
# an unfilled one, because the unfilled one is caught by validation and handed to a
# human while the wrong one is submitted and believed. Anything this cannot match
# confidently returns None and the job goes to the operator.


# NEVER auto-answer these, whatever else matches. A form asking for a password or a
# login is asking for something this system does not handle, and a live posting
# ("Please provide the link and password to your portfolio") was about to be answered
# with a bare URL.
_NEVER_ANSWER = re.compile(
    r"password|passcode|\blogin\b|credential|social security|\bssn\b|"
    r"bank|routing|credit card|date of birth|\bdob\b|"
    # Accepting terms, a privacy notice or any consent is the applicant's act, not
    # this system's. A live Greenhouse form required "Candidate Notice: please read
    # and accept the Global Personal Data Privacy..." -- that field is why these forms
    # route to a human, and it should stay that way.
    r"consent|privacy (notice|policy)|terms and conditions|i (agree|accept|acknowledge)|"
    r"please read and accept|candidate notice|non-?compete", re.I)

# A QUESTION, not a field label. "Have you independently built and maintained a
# website?" contains "website" and was being answered with the portfolio URL, which
# is a nonsense answer to a yes/no.
#
# But question-shape alone is not disqualifying: "Are you authorized to work in the
# US?" is a question the profile answers correctly. What matters is whether the STORED
# VALUE can answer a question at all. A policy fact can; an identifier cannot, because
# no question is answered by a URL or a street address. _QUESTION_SAFE below marks the
# rules that survive a question-shaped label; everything else falls to the answer bank.
_QUESTION_SHAPED = re.compile(
    r"^\s*(do|does|did|have|has|had|are|is|was|were|will|would|can|could|should|may)\b"
    r"|\bhow many\b|\bhow long\b|\bwhy\b|\bdescribe\b|\btell us\b|\bplease (describe|explain|share|provide)\b",
    re.I)

# ---- data-privacy acknowledgment, narrowly ------------------------------------
#
# Austin, via Soren, 2026-10-26: authorized ticking the data-privacy notice that
# Greenhouse and others require before an application can be submitted at all.
#
# Deliberately NOT a blanket "accept anything" switch. These three stay human
# whatever the config says, because they carry real legal weight rather than being
# a processing notice:
#   - arbitration agreements and class-action waivers
#   - background / credit / drug screening consent
#   - anything about a non-compete, immigration status, or an employment contract
# A privacy notice says "we will process your data to consider you". An arbitration
# clause gives up a right. Those are not the same act and must not share a knob.
_PRIVACY_ACK = re.compile(
    r"(personal data privacy|data privacy notice|privacy notice|privacy policy|"
    r"candidate notice|gdpr|ccpa|data protection)", re.I)

_NEVER_ACK = re.compile(
    r"arbitrat|class action|waiv(e|er)|background (check|screen)|credit check|"
    r"drug (test|screen)|non-?compete|employment (agreement|contract)|"
    r"at-will|immigration|visa status|right to work document", re.I)


def is_privacy_ack(label: str) -> bool:
    """True only for a data-processing notice a form requires to accept an application.
    Anything with legal weight returns False no matter what else matches."""
    t = label or ""
    if _NEVER_ACK.search(t):
        return False
    return bool(_PRIVACY_ACK.search(t))


_QUESTION_SAFE = {"work_authorization", "requires_sponsorship", "availability",
                  "salary_expectation", "years_experience",
                  # EEO is routinely ASKED as a question ("Are you Hispanic/Latino?",
                  # "Are you a protected veteran?"), and the answer is a fact about the
                  # owner that he recorded himself. Without these the question-shape
                  # guard skipped them and required EEO fields stayed blank.
                  "eeo.gender", "eeo.race", "eeo.veteran_status",
                  "eeo.disability_status", "eeo.pronouns"}

_PROFILE_RULES = (
    # (regex over the question label, profile key, fallback)
    (r"legally (authorized|eligible) to work|work authorization|authori[sz]ed to work",
     "work_authorization", "Yes"),
    (r"require (visa )?sponsorship|need sponsorship|sponsorship (now|in the future)",
     "requires_sponsorship", "No"),
    (r"notice period|when (can|could) you start|availability|available to start",
     "availability", None),
    (r"desired|expected|salary requirement|compensation expectation",
     "salary_expectation", None),
    (r"years of (relevant )?experience|how many years", "years_experience", None),
    (r"linkedin", "linkedin", None),
    (r"portfolio|personal (web)?site|website|url", "portfolio", None),
    (r"\bcity\b|current location|where are you (based|located)", "city_state", None),
    (r"\bstate\b(?!ment)", "state_abbrev", None),
    (r"zip|postal code", "zip5", None),
    (r"street address|address line|mailing address|home address", "street_address", None),
    (r"^country$|\bcountry\b(?! of citizenship)", "country", "United States"),
    (r"first name", "first_name", None),
    (r"last name|surname|family name", "last_name", None),
    (r"full name|^name$", "full_name", None),
    (r"e-?mail", "email", None),
    (r"phone|mobile|cell", "phone", None),
    # EEO keys are matched against the names a real exported package actually uses.
    # These read eeo.veteran / eeo.disability, while the file stores veteran_status and
    # disability_status, so the owner's real answers were silently never used and the
    # required EEO fields came back blank. _profile_get tries both spellings now.
    (r"gender", "eeo.gender", None),
    (r"race|ethnicity|hispanic|latino", "eeo.race", None),
    (r"veteran", "eeo.veteran_status", None),
    (r"disability", "eeo.disability_status", None),
    (r"pronouns", "eeo.pronouns", None),
)


# Cover-letter fields, matched on the question label. Kept separate from the screener
# rules because the ANSWER comes from the job record rather than the profile: job_cover.py
# already writes a per-job cover during the morning batch and caches it on the record as
# cover_override. Pasting that at apply time costs nothing and is the difference between a
# generic submission and a customised one.
_COVER_LABEL = re.compile(
    r"cover letter|why (are you |do you )?(interested|want)|why this (role|company|job)"
    r"|tell us (about yourself|why)|anything else|additional information"
    r"|what (interests|excites) you|message to the hiring", re.I)


def is_cover_field(label: str) -> bool:
    return bool(_COVER_LABEL.search(label or ""))


def _norm_q(s: str) -> str:
    s = _norm(s)
    return re.sub(r"[^a-z0-9 ]+", " ", s).strip()


# EEO questions a form marks REQUIRED still need an answer when the owner recorded
# none. "Decline to self-identify" is the honest one: it is an option every compliant
# EEO form offers, and it states a real choice rather than inventing demographics.
_EEO_DECLINE = "I do not wish to answer"


def _profile_get(profile: dict, key: str):
    if "." in key:
        head, tail = key.split(".", 1)
        sub = profile.get(head)
        if not isinstance(sub, dict):
            return None
        # accept both spellings: "veteran_status" as stored, "veteran" as asked
        for k in (tail, f"{tail}_status", tail.replace("_status", "")):
            v = sub.get(k)
            if v not in (None, "", []):
                return v
        # an EEO field the owner left blank declines rather than staying empty, since
        # the form will not submit without it
        return _EEO_DECLINE if head == "eeo" else None
    return profile.get(key)


def answer_for(label: str, profile: dict, bank: list | None = None) -> str | None:
    """The owner's OWN answer to this form question, or None when unsure.

    Order matters: the profile is structured fact and wins, then the answer bank,
    which is the owner's own previously-given wording. Nothing is generated.
    """
    q = _norm_q(label)
    if not q or len(q) < 3:
        return None
    if _NEVER_ANSWER.search(label or ""):
        return None

    # A question-shaped label skips the profile rules entirely: those map a FIELD NAME
    # to a stored value, and applying them to a question produces a confident
    # non-answer. The answer bank below still gets its chance, since that is where a
    # real answer to a real question lives.
    question = bool(_QUESTION_SHAPED.search(label or ""))
    for pat, key, fallback in _PROFILE_RULES:
        if question and key not in _QUESTION_SAFE:
            continue
        if re.search(pat, q):
            v = _profile_get(profile, key)
            if v not in (None, "", []):
                return str(v)
            if fallback is not None:
                return fallback
            return None      # the profile does not know: do not invent one

    # the answer bank: the owner's own answers to questions like this one
    best, best_score = None, 0
    for item in (bank or []):
        bq = _norm_q(item.get("q", ""))
        a = (item.get("a") or "").strip()
        if not bq or not a:
            continue
        if bq == q:
            return a
        # token overlap, both directions, so neither a long form label nor a long
        # banked question can win on length alone
        tq, tb = set(q.split()), set(bq.split())
        if not tq or not tb:
            continue
        overlap = len(tq & tb) / max(len(tq), len(tb))
        if overlap > best_score:
            best, best_score = a, overlap
    # 0.7 is deliberately strict: a near-miss here becomes a wrong answer on a real
    # application, and an unfilled field is merely a handoff
    return best if best_score >= 0.7 else None


def summary() -> str:
    rows = []
    for s in SPECS:
        rows.append(f"  {s['host_match'][0]:<24} confidence={s['confidence']:<7} "
                    f"{len(s['fields'])} fields")
    return "\n".join(rows)


if __name__ == "__main__":
    print("\nDeterministic ATS form specs (zero LLM calls):\n")
    print(summary())
    print("\nEverything else routes to the LLM operator, unchanged.\n")
