"""A mailbox on this computer for the tests: just enough IMAP, and a note of every command."""

import contextlib
import re
import socketserver
import ssl
import threading


class Mailbox:
    def __init__(self, tls: ssl.SSLContext | None = None):
        self.folders = {"INBOX": {}}  # name: {uid: (bytes, internal date)}
        self.validity = 7
        self.password = "se cret"
        self.commands: list[str] = []
        self.break_at: int | None = None  # the line breaks when this mail is loaded
        self.refuse: set[int] = set()  # mails the server cannot give
        self.uid_last = False  # name the UID after the content, as some servers do
        outer = self

        class Handler(socketserver.StreamRequestHandler):
            def handle(self):
                with contextlib.suppress(OSError, ValueError):
                    outer._talk(self)

            def setup(self):
                if tls:
                    self.request = tls.wrap_socket(self.request, server_side=True)
                super().setup()

        class Server(socketserver.ThreadingTCPServer):
            allow_reuse_address = daemon_threads = True

            def handle_error(self, request, client_address):
                pass

        self.server = Server(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def add(self, uid: int, raw: bytes, day="07-Dec-2026", folder="INBOX"):
        self.folders.setdefault(folder, {})[uid] = (raw, f"{day} 09:00:00 +0000")

    def said(self, word: str) -> list[str]:
        return [c for c in self.commands if word in c]

    def _talk(self, line):
        def say(text):
            line.wfile.write(text.encode() + b"\r\n" if isinstance(text, str) else text)

        say("* OK ready")
        opened: dict = {}
        while raw := line.rfile.readline():
            tag, _, rest = raw.decode().strip().partition(" ")
            self.commands.append(re.sub(r"(LOGIN \S+) .*", r"\1 ...", rest))
            word = rest.split()[0].upper()
            if word == "CAPABILITY":
                say("* CAPABILITY IMAP4rev1 AUTH=PLAIN")
            elif word == "LOGIN":
                if not rest.endswith(f'"{self.password}"'):
                    say(f"{tag} NO wrong password {rest.split(' ', 2)[2]}")
                    continue
            elif word == "LIST":
                for name in self.folders:
                    say(f'* LIST (\\HasNoChildren) "/" "{name}"')
            elif word == "EXAMINE":
                name = rest.split(" ", 1)[1].strip('"')
                if name not in self.folders:
                    say(f"{tag} NO no such folder")
                    continue
                opened = self.folders[name]
                say(f"* {len(opened)} EXISTS")
                say(f"* OK [UIDVALIDITY {self.validity}] fine")
            elif word == "UID" and rest.split()[1] == "SEARCH":
                say("* SEARCH " + " ".join(map(str, self._search(opened, rest))))
            elif word == "UID" and rest.split()[1] == "FETCH":
                if not self._fetch(say, opened, rest):
                    say(f"{tag} NO cannot be read")
                    continue
            elif word == "LOGOUT":
                say("* BYE")
                say(f"{tag} OK bye")
                return
            else:
                say(f"{tag} BAD {word}")
                continue
            say(f"{tag} OK done")

    def _search(self, opened, rest) -> list[int]:
        found = sorted(opened)
        if mark := re.search(r"UID (\d+):\*", rest):
            # RFC 3501: with nothing above the mark, the range still holds the last mail
            found = [u for u in found if u >= int(mark[1])] or found[-1:]
        if day := re.search(r"SINCE (\d+)-(\w+)-(\d+)", rest):
            months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

            def key(d, m, y):
                return int(y), months.index(m), int(d)

            asked = key(*day.groups())
            found = [u for u in found if key(*opened[u][1].split()[0].split("-")) >= asked]
        return found

    def _fetch(self, say, opened, rest) -> bool:
        _, _, uids, what = rest.split(" ", 3)
        for uid in map(int, uids.split(",")):
            if uid not in opened:
                continue
            raw, date = opened[uid]
            if "HEADER.FIELDS" in what:
                head = re.search(
                    rb"(?im)^message-id:[^\r\n]*(?:\r?\n[ \t][^\r\n]*)*", raw.split(b"\r\n\r\n")[0]
                )
                content = (head[0] if head else b"") + b"\r\n\r\n"
                extra = f'RFC822.SIZE {len(raw)} INTERNALDATE "{date}" '
                label = "BODY[HEADER.FIELDS (MESSAGE-ID)]"
            else:
                if uid == self.break_at:
                    raise ValueError("the line breaks")
                if uid in self.refuse:
                    return False
                part = re.search(r"<0\.(\d+)>", what)
                content, extra = raw[: int(part[1])] if part else raw, ""
                label = "BODY[]<0>" if part else "BODY[]"
            before, after = ("", f" UID {uid}") if self.uid_last else (f"UID {uid} ", "")
            say(f"* {uid} FETCH ({before}{extra}{label} {{{len(content)}}}")
            say(content + after.encode() + b")\r\n")
        return True
