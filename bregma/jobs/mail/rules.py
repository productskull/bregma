"""What is left out without asking a model. The rules are data: German and English, narrow.

A wrongly left out mail is far worse than a dull one that gets through, so each rule needs a
clear phrase, and most also need a sender that is plainly a program.
"""

import re

from .source import Mail
from .text import address, is_reply_or_forward

FIRST_LINES = 8

# A sign-in code is unmistakable: the words and the digits together, from anyone.
CODE_IN_TEXT = [
    r"\b(?:verification|sign[- ]?in|log[- ]?in|security|one[- ]time|confirmation|access) (?:pass)?code"
    r"(?: is)?\s*:?\s*\n?\s*\d{4,8}\b",
    r"\byour (?:otp|one[- ]time password) is\s*:?\s*\d{4,8}\b",
    r"\b(?:bestätigungs|anmelde|sicherheits|einmal|verifizierungs|login-?)code"
    r"(?: lautet| ist)?\s*:?\s*\n?\s*\d{4,8}\b",
]
# Only with a code in the first lines: an announcement may explain how codes work.
ENTER_CODE = [
    r"\b(?:use|enter|gib|geben sie) (?:this |the |den )?(?:following |folgenden )?code\b[^\n]{0,60}"
    r"(?:sign ?in|log ?in|anzumelden|einzuloggen|anmeldung)",
]
A_CODE = r"(?<![\w.,/-])\d{4,8}(?![\w.,/-]?\d)"

# These need a program as sender or a line that only a program writes.
ACCOUNT_SUBJECT = [
    r"\b(?:verification|sign[- ]?in|log[- ]?in|security|one[- ]time) (?:pass)?code\b",
    r"\b(?:bestätigungs|anmelde|sicherheits|einmal|verifizierungs)code\b",
    r"\b(?:reset (?:your |the )?password|password reset)\b",
    r"\b(?:passwort|kennwort) (?:zurücksetzen|zurückzusetzen|neu vergeben)\b",
    r"\b(?:zurücksetzen (?:ihres|deines) (?:passworts|kennworts))\b",
    r"\b(?:confirm|verify) (?:your |the )?e-?mail(?: address)?\b",
    r"\bbestätig(?:e|en sie) (?:bitte )?(?:deine|ihre) e-?mail(?:-adresse)?\b",
    r"\be-?mail-adresse bestätigen\b",
]
ACCOUNT_TEXT = [
    r"\bclick (?:here|the link|the button|below)[^\n]{0,40}(?:reset your password|verify your e-?mail)",
    r"\b(?:we received a request|you requested|someone requested) (?:to reset|a reset of) your password\b",
    r"\b(?:du hast|sie haben)[^\n]{0,60}(?:passwort|kennwort)[^\n]{0,30}(?:zurückzusetzen|angefordert)\b",
]
PROGRAM_LINES = [
    r"\bif you (?:did not|didn't) (?:request|ask for|make) th(?:is|e)\b",
    r"\b(?:this |the )?(?:link|code) (?:will )?expires? in\b",
    r"\b(?:falls|wenn) (?:du|sie) (?:das|dies|diese anfrage)[^\n]{0,20}nicht\b",
    r"\b(?:der |dieser )?(?:link|code) ist[^\n]{0,30}gültig\b",
]

SECURITY = [
    r"\bnew (?:sign[- ]?in|log[- ]?in) (?:to|on|from|detected|attempt)\b",
    r"\bneue anmeldung\b",
    r"\b(?:your )?password (?:was|has been) (?:changed|reset)\b",
    r"\b(?:passwort|kennwort) (?:wurde )?(?:geändert|zurückgesetzt)\b",
    r"\bunusual (?:sign[- ]?in |log[- ]?in |account )activity\b",
    r"\bungewöhnliche (?:anmelde|konto)?aktivität\b",
    r"\bverdächtige (?:anmeldung|aktivität)\b",
    r"\bsecurity alert\b",
    r"\bsicherheitswarnung\b",
]
NOT_YOU = [r"\bif (?:this|that) (?:was not|wasn't) you\b", r"\b(?:wenn|falls) (?:du|sie) das nicht wa"]

PROGRAM_SENDER = (
    r"(?:no-?reply|do-?not-?reply|accounts?|security|notifications?|notify|support|service|system|"
    r"mailer|verify|auth)(?:[.+_-].*)?"
)
NEVER_PERSONAL = (
    r"(?:no-?reply|do-?not-?reply|news|newsletter|marketing|offers?|promo(?:tions)?|deals|mailing|"
    r"updates|digest)(?:[.+_-].*)?"
)


# An invoice that came as a file is a step of its own, unless the mail says how it is or was paid.
INVOICE_FILE = r"rechnung|invoice|mahnung|zahlungserinnerung|kostenbescheid|gebührenbescheid"
NOT_TO_PAY = [
    r"korrekturrechnung|gutschrift|credit note|stornorechnung",
    r"\b(?:abgebucht|abbuchung|lastschrift|eingezogen|sepa|bereits (?:bezahlt|beglichen)|dankend erhalten)\b",
    r"\b(?:zahlung|zahlungseingang) (?:ist |wurde )?(?:erhalten|eingegangen|verbucht)\b",
    r"\b(?:already paid|has been paid|payment received|direct debit|charged to|paid in full|receipt)\b",
]


# Sent by a calendar, which already holds the event. A person asking for a time is not one of these.
CALENDAR_SUBJECT = (
    r"\s*(?:(?:updated |cancell?ed |aktualisierte |abgesagte )?(?:invitation|einladung|event|termin)"
    r"|accepted|declined|tentative|zugesagt|abgelehnt|abgesagt)[^:\n]{0,20}:.*@.*\d{4}"
)


def from_calendar(mail: Mail) -> bool:
    invite = any(name.casefold() == "invite.ics" for name in mail.attachments)
    return invite or bool(re.match(CALENDAR_SUBJECT, mail.subject, re.IGNORECASE))


def to_pay(mail: Mail, body: str) -> bool:
    """An invoice is attached and nothing in the mail says that it is settled."""
    if not any(re.search(INVOICE_FILE, name, re.IGNORECASE) for name in mail.attachments):
        return False
    return not _any(NOT_TO_PAY, f"{mail.subject}\n{' '.join(mail.attachments)}\n{body}")


def _any(patterns: list[str], text: str) -> bool:
    return any(re.search(p, text, re.IGNORECASE) for p in patterns)


def _local(sender: str) -> str:
    return address(sender).partition("@")[0]


def _person_rule(entry: dict, mail: Mail) -> bool:
    have = {"from": mail.sender, "subject": mail.subject}
    return all(entry[k].casefold() in have[k].casefold() for k in ("from", "subject") if k in entry)


def decide(mail: Mail, own: dict) -> tuple[str, str] | None:
    """(kind, why) when the mail is left out; kind is security, account,
    newsletter, calendar or rule."""
    if any(_person_rule(e, mail) for e in own["always_read"]):
        return None
    head = "\n".join([line for line in mail.body.splitlines() if line.strip()][:FIRST_LINES])[:800]
    head = head.replace("’", "'")
    program = bool(re.fullmatch(PROGRAM_SENDER, _local(mail.sender)))
    if not is_reply_or_forward(mail.subject):
        written = f"{mail.subject}\n{head}"
        if _any(SECURITY, written) and (program or _any(NOT_YOU, head)):
            return "security", "security notice"
        if _any(CODE_IN_TEXT, written) or (_any(ENTER_CODE, written) and re.search(A_CODE, head)):
            return "account", "sign-in code"
        automated = program or _any(PROGRAM_LINES, mail.body[:3000].replace("’", "'"))
        if automated and (_any(ACCOUNT_SUBJECT, mail.subject) or _any(ACCOUNT_TEXT, head)):
            return "account", "account mail"
    if "list-unsubscribe" in mail.headers and re.fullmatch(NEVER_PERSONAL, _local(mail.sender)):
        return "newsletter", "list mail from a sender that never writes personally"
    if from_calendar(mail):
        return "calendar", "calendar invitation"
    for entry in own["leave_out"]:
        if _person_rule(entry, mail):
            return "rule", entry["why"] or "your rule"
    return None
