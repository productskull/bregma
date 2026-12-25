"""The rules that leave a mail out without a model: what goes, and what must pass."""

import datetime as dt

import pytest

from bregma.jobs.mail import rules
from bregma.jobs.mail.source import Mail

NONE = {"leave_out": [], "always_read": []}
PROGRAM = "Portal <no-reply@example.org>"
PERSON = "Robin Ash <robin@example.org>"


def mail(subject, body="", sender=PROGRAM, headers=None):
    day = dt.date(2026, 12, 7)
    when = dt.datetime(2026, 12, 7, tzinfo=dt.UTC)
    return Mail("<x@example.org>", when, day, sender, subject, body, [], headers or {})


def kind(*args, **kwargs):
    found = rules.decide(mail(*args, **kwargs), NONE)
    return found and found[0]


@pytest.mark.parametrize(
    "subject, body, sender",
    [
        ("Your verification code", "Your verification code is 481920", PROGRAM),
        ("Sign-in", "Your sign-in code: 123456", PERSON),
        ("Dein Anmeldecode", "Dein Anmeldecode lautet 9921", PROGRAM),
        ("Ihr Bestätigungscode", "Bitte eingeben.", PROGRAM),
        ("Garden portal", "Enter this code to sign in:\n481920", PROGRAM),
        ("Reset your password", "Click the link below to choose a new one.", PROGRAM),
        ("Passwort zurücksetzen", "Falls du das nicht warst, tue nichts.", "info@example.org"),
        ("Password reset", "If you didn't request this, ignore it.", "team@example.org"),
        ("Please verify your email address", "Welcome.", PROGRAM),
        ("Bitte bestätigen Sie Ihre E-Mail-Adresse", "Willkommen.", PROGRAM),
    ],
)
def test_account_mails_are_left_out(subject, body, sender):
    assert kind(subject, body, sender) == "account"


@pytest.mark.parametrize(
    "subject, body",
    [
        ("New sign-in to your account", "Was this you?"),
        ("Neue Anmeldung bei deinem Konto", "Ein neues Gerät."),
        ("Your password was changed", "Done."),
        ("Ihr Passwort wurde geändert", "Erledigt."),
        ("Security alert", "Unusual activity on your account."),
    ],
)
def test_security_notices_are_named(subject, body):
    assert kind(subject, body) == "security"


@pytest.mark.parametrize(
    "subject, body, sender",
    [
        (
            "Parent portal",
            "Your login to the parent portal is due by Friday, please register.",
            PROGRAM,
        ),
        ("Bitte bestätigen Sie den Termin", "Am Montag um 9 Uhr.", PROGRAM),
        ("Confirmation of your contract", "Please confirm the contract and return it.", PROGRAM),
        ("Password", "Can you send me the password for the gate?", PERSON),
        ("About the password reset", "I could not do it, can you help me on Sunday?", PERSON),
        ("Re: Reset your password", "Done, what next?", PROGRAM),
        ("Verify your email list", "Here are the addresses for the plant swap.", PERSON),
        ("Gate code", "The code for the garden gate is 4711.", PERSON),
        ("Two steps from now on", "We send a code. Enter this code in the login window.", PROGRAM),
        ("Unusual activity", "I saw unusual activity in the beds, maybe voles.", PERSON),
    ],
)
def test_look_alikes_pass(subject, body, sender):
    assert kind(subject, body, sender) is None


def test_newsletter_needs_both_the_header_and_an_impersonal_sender():
    header = {"list-unsubscribe": "<mailto:x@example.org>"}
    assert kind("Spring offers", sender="news@example.org", headers=header) == "newsletter"
    assert kind("Spring meeting", sender=PERSON, headers=header) is None
    assert kind("Spring offers", sender="news@example.org") is None


def test_own_rules_and_always_read_wins():
    own = {"leave_out": [{"from": "@SHOP.example", "why": "advertising"}], "always_read": []}
    shop = mail("Your order", sender="a@shop.example")
    assert rules.decide(shop, own) == ("rule", "advertising")
    own["always_read"] = [{"from": "@shop.example"}]
    assert rules.decide(shop, own) is None
    code = mail("Code", "Your verification code is 1234", sender="a@shop.example")
    assert rules.decide(code, own) is None


def test_a_rule_with_both_keys_needs_both():
    own = {"leave_out": [{"from": "club", "subject": "digest", "why": ""}], "always_read": []}
    assert rules.decide(mail("Weekly digest", sender="club@example.org"), own) == ("rule", "your rule")
    assert rules.decide(mail("Annual meeting", sender="club@example.org"), own) is None


@pytest.mark.parametrize(
    "subject, files, expected",
    [
        ("Invitation: Hedge walk @ Fri Dec 11, 2026 2pm (robin@example.org)", [], "calendar"),
        ("Updated invitation: Hedge walk @ Fri Dec 11, 2026", [], "calendar"),
        ("Hedge walk", ["calendar.ics", "invite.ics"], "calendar"),
        ("Invitation to the garden fair", [], None),
        ("Einladung: Sommerfest im Garten", [], None),
        ("Ihr Termin beim Gärtner", ["termin.ics"], None),
    ],
)
def test_only_what_a_calendar_sent_is_left_out(subject, files, expected):
    one = mail(subject, "Can you come?", PERSON)
    one.attachments = files
    found = rules.decide(one, NONE)
    assert (found and found[0]) == expected
