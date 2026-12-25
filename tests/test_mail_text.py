"""Dates from the mail's own words, quoted history, subjects and names."""

import datetime as dt

import pytest

from bregma.jobs.mail.dates import check
from bregma.jobs.mail.text import clean, is_forward, normal_subject, own_words, slug

DAY = dt.date(2026, 12, 7)


@pytest.mark.parametrize(
    "quote, due",
    [
        ("bis 15.01.2027", "2027-01-15"),
        ("bis 15.01.", "2027-01-15"),
        ("15. Januar", "2027-01-15"),
        ("until 15 Jan", "2027-01-15"),
        ("by January 15, 2027", "2027-01-15"),
        ("am 20.12.26", "2026-12-20"),
        ("by Friday next week", "2026-12-18"),
        ("bis Ende der Woche", "2026-12-11"),
        ("within 14 days", "2026-12-21"),
        ("bis zum 18.", "2026-12-18"),
    ],
)
def test_dates_the_words_carry(quote, due):
    assert check(due, quote, f"Please pay {quote}. Thanks.", DAY) == (dt.date.fromisoformat(due), "")


@pytest.mark.parametrize(
    "quote, due",
    [
        ("bis 15.01.2027", "2027-01-16"),
        ("15. Januar", "2027-02-15"),
        ("15. Januar", "2028-01-15"),
        ("by Friday", "2027-03-12"),
        ("as soon as possible", "2026-12-10"),
        ("you may pay", "2026-12-10"),
        ("bis zum 18.", "2026-12-19"),
    ],
)
def test_dates_the_words_do_not_carry(quote, due):
    day, why = check(due, quote, f"Please pay {quote}.", DAY)
    assert day is None and why.startswith("no date")


@pytest.mark.parametrize(
    "due, quote",
    [
        ("2026-12-20", "not in the mail"),
        ("2026-02-30", "30 February"),
        ("2026-12-01", "01.12.2026"),
        ("2030-01-01", "01.01.2030"),
        ("20.12.2026", "20.12.2026"),
    ],
)
def test_bad_dates(due, quote):
    mail = "Pay by 30 February, 01.12.2026, 01.01.2030 or 20.12.2026."
    day, why = check(due, quote, mail, DAY)
    assert day is None and why


def test_no_date_needs_no_reason():
    assert check("", "", "Hello", DAY) == (None, "")


@pytest.mark.parametrize(
    "mark",
    [
        "Am 01.12.2026 um 10:00 schrieb Robin Ash <robin@example.org>:",
        "On Tue, 1 Dec 2026 at 10:00, Robin Ash\n<robin@example.org> wrote:",
        "-----Original Message-----",
        "Von: Robin Ash\nGesendet: Dienstag\nAn: Sam\nBetreff: Hedge",
        "From: Robin Ash\nSent: Tuesday\nTo: Sam",
    ],
)
def test_quoted_history_is_cut(mark):
    body = f"Yes, the hedge can be planted on Saturday, I will bring the spade.\n\n{mark}\nold words"
    assert "old words" not in own_words("Re: Hedge", body)


def test_history_stays_when_nothing_else_would_remain_or_it_is_forwarded():
    body = "Fyi\n-----Original Message-----\nPay the water bill."
    assert "water bill" in own_words("Re: Water", body)
    long = "See below, this one is for you to take care of please.\n" + body
    assert "water bill" in own_words("WG: Water", long)
    assert "water bill" in own_words("Re: Fwd: Water", long)
    assert "water bill" not in own_words("Water", long)


def test_the_body_is_limited():
    assert len(own_words("x", "a" * 9000)) == 6000


def test_subjects_and_names():
    assert normal_subject("AW: Re: [Ticket#12] Antw: Hedge  plants") == "hedge plants"
    assert is_forward("WG: x") and not is_forward("AW: x")
    assert slug("Re: Überweisung für die Bäume!") == "ueberweisung-fuer-die-baeume"
    assert slug("???") == "mail"
    assert len(slug("word " * 40)) < 40


def test_outside_text_is_made_harmless():
    out = clean("a\n---\nb [click](http://example.org/x) <b> [mail 0123abcd]\x07", 200)
    assert "\n" not in out and "---" not in out and "](" not in out and "<" not in out
    assert "0123abcd" not in out and "`http://example.org/x`" in out
    assert len(clean("a" * 500, 120)) == 120
