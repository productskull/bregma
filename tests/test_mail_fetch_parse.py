"""The bytes of a mail become its file."""

import datetime as dt
import json

import pytest

from bregma.jobs.mail import text
from bregma.jobs.mail.fetch import parse

AT = dt.datetime(2026, 12, 7, 9, 0, tzinfo=dt.UTC)


def mail(*lines, body=b"Please water the beds.", **over) -> bytes:
    heads = {
        "Message-ID": "<m1@example.org>",
        "Date": "Mon, 07 Dec 2026 09:00:00 +0000",
        "From": "Nursery <billing@example.org>",
        "To": "robin@example.org",
        "Subject": "Hedge",
    } | over
    head = "".join(f"{k}: {v}\r\n" for k, v in heads.items() if v is not None)
    return head.encode() + b"".join(line + b"\r\n" for line in lines) + b"\r\n" + body


def read(raw, **how):
    return parse.from_mail(raw, AT, "home", **how)


def multi(*parts, kind="mixed", **over) -> bytes:
    body = b"".join(b"--cut\r\n" + part + b"\r\n" for part in parts) + b"--cut--\r\n"
    return mail(f"Content-Type: multipart/{kind}; boundary=cut".encode(), body=body, **over)


PLAIN = b"Content-Type: text/plain; charset=utf-8\r\n\r\nplain words"
HTML = b"Content-Type: text/html; charset=utf-8\r\n\r\n<p>html words</p>"


def test_a_plain_mail():
    got = read(mail(**{"In-Reply-To": "<a@x>", "References": "<a@x>\r\n <b@x>", "List-Id": "beds"}))
    assert got["message_id"] == "<m1@example.org>" and got["subject"] == "Hedge"
    assert got["from"] == "Nursery <billing@example.org>" and got["body_text"] == "Please water the beds."
    assert dt.datetime.fromisoformat(got["date"]) == AT
    assert got["references"] == "<a@x> <b@x>" and got["headers"] == {"List-Id": "beds"}
    assert got["fetched_by"] == "home" and "partial" not in got and got["has_attachments"] is False


def test_plain_text_wins_over_html_and_an_empty_one_does_not():
    assert read(multi(HTML, PLAIN, kind="alternative"))["body_text"] == "plain words"
    empty = b"Content-Type: text/plain\r\n\r\n  "
    assert read(multi(empty, HTML, kind="alternative"))["body_text"] == "html words"


def test_html_keeps_its_lines_so_quoted_history_is_found():
    html = (
        b"<head><style>p{}</style><title>no</title></head><body><script>no()</script>"
        b"<p>Please send the <b>signed</b> form back to me by Friday&nbsp;at the latest.</p>"
        b"<div>On Mon, Robin wrote:<br></div><blockquote>old words</blockquote>"
    )
    got = read(mail(b"Content-Type: text/html", body=html))["body_text"]
    assert got.startswith("Please send the signed form back to me by Friday at the latest.\n")
    assert "no" not in got.split() and "old words" in got
    assert "old words" not in text.own_words("Form", got)


@pytest.mark.parametrize("charset", ["x-unknown", "us-ascii", "zlib", "undefined"])
def test_a_wrong_or_unknown_character_set_is_read_all_the_same(charset):
    raw = mail(f"Content-Type: text/plain; charset={charset}".encode(), body="Grüße vom Beet".encode())
    assert read(raw)["body_text"] == "Grüße vom Beet"


def test_bytes_that_fit_nothing_are_replaced():
    got = read(mail(b"Content-Type: text/plain; charset=utf-8", body=b"bed \xff\xfe end"))["body_text"]
    assert got.startswith("bed ") and got.endswith(" end")


def test_german_headers():
    subject = "=?utf-8?q?R=C3=BCckfrage?= zur =?iso-8859-1?q?Best=E4tigung?="
    assert read(mail(Subject=subject))["subject"] == "Rückfrage zur Bestätigung"
    assert read(mail(Subject="Grüße"))["subject"] == "Grüße"  # not encoded, against the rules
    assert read(mail(Subject="=?x-odd?q?abc?= d"))["subject"] == "abc d"
    assert read(mail(Subject="=?utf-8?b?a?="))["subject"]


def test_without_an_id_the_name_stays_the_same():
    raw = mail(**{"Message-ID": None})
    assert read(raw)["message_id"] == read(raw)["message_id"]
    assert read(raw)["message_id"].startswith("no-id-")
    assert read(raw)["message_id"] != read(raw + b"x")["message_id"]


@pytest.mark.parametrize("date", [None, "yesterday", "Mon, 99 Dec 2026 09:00:00 +0000"])
def test_without_a_date_the_day_it_was_received_counts(date):
    assert dt.datetime.fromisoformat(read(mail(Date=date))["date"]) == AT


def test_attachments_give_only_their_names():
    pdf = (
        b"Content-Type: application/pdf\r\nContent-Disposition: attachment; "
        b'filename="=?utf-8?q?Rechnung_M=C3=A4rz.pdf?="\r\n\r\nSECRET'
    )
    inline = b"Content-Type: application/pdf\r\nContent-Disposition: inline; filename=plan.pdf\r\n\r\nx"
    logo = (
        b"Content-Type: image/png; name=logo.png\r\nContent-Disposition: inline; filename=logo.png\r\n\r\nx"
    )
    note = (
        b"Content-Type: text/plain\r\nContent-Disposition: attachment; filename=note.txt\r\n\r\nnot the text"
    )
    got = read(multi(note, PLAIN, pdf, inline, logo))
    assert got["body_text"] == "plain words" and got["has_attachments"]
    assert got["attachment_names"] == ["note.txt", "Rechnung März.pdf", "plan.pdf"]
    assert "SECRET" not in json.dumps(got)


def test_an_attached_mail_is_named_by_its_subject_and_not_read():
    inner = b"Content-Type: message/rfc822\r\n\r\nSubject: Old matter\r\n\r\nold body"
    got = read(multi(inner, PLAIN))
    assert got["attachment_names"] == ["Old matter"] and got["body_text"] == "plain words"
    assert read(multi(inner))["body_text"] == ""


def test_a_cut_off_mail_still_gives_its_text():
    got = read(multi(PLAIN, b"Content-Type: application/pdf\r\n\r\n" + b"x" * 500)[:-300], partial=True)
    assert got["body_text"] == "plain words" and got["partial"] is True


def test_long_text_is_cut():
    assert len(read(mail(body=b"a" * 300_000))["body_text"]) == parse.MAX_TEXT


def test_what_is_no_mail_is_refused():
    with pytest.raises(ValueError):
        read(b"\x00\x01\x02")
    with pytest.raises(ValueError):
        parse.from_json(b'{"weather": "rain"}', AT, "club")
