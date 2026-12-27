"""Decide whether a text is one plain SELECT. This is the second fence; the read-only login is the first.

It is also the only fence for what the login does not stop: table functions that read or write files, COPY ... TO, and a
login changing its own password. So it reads the SQL piece by piece and refuses anything it does not recognise.
"""
import re

MAX = 5000
PIECE = re.compile(r"""\s+ | (?P<text>'(?:[^']|'')*') | (?P<quoted>"[^"]+") | (?P<word>[A-Za-z_][A-Za-z0-9_$]*)
  | (?P<number>\d+(?:\.\d*)?(?:[eE][+-]?\d+)? | \.\d+) | (?P<sign><>|<=|>=|!=|\|\||[-+*/%<>=(),.\[\]{};])""", re.X)
REFUSED = set("""insert update delete drop create alter truncate copy grant revoke dump restore rename into table lateral kill
  show explain describe optimize validate refresh reassign archive merge upsert replace call execute exec set reset use attach
  detach load import export evaluate""".split())


def check(sql):
    """Return the statement without a closing semicolon, or raise ValueError saying why it is refused."""
    if not isinstance(sql, str) or not sql.strip():
        raise ValueError("The query is empty.")
    if len(sql) > MAX:
        raise ValueError(f"The query is longer than {MAX} characters.")
    if "\\" in sql or "--" in sql or "/*" in sql or "\0" in sql:
        raise ValueError("Comments, optimizer hints and backslashes are not accepted.")
    sql = sql.strip()
    if sql.endswith(";"):
        sql = sql[:-1].rstrip()
    at, first = 0, None
    while at < len(sql):
        m = PIECE.match(sql, at)
        if not m:
            raise ValueError(f"Unexpected character {sql[at]!r}.")
        at = m.end()
        if m["sign"] == ";":
            raise ValueError("Only one statement is accepted.")
        name = (m["word"] or (m["quoted"] or "").strip('"')).strip().lower()
        if first is None and m[0].strip():
            first = m["word"] and name
            if first not in ("select", "with"):
                raise ValueError("Only a SELECT is accepted.")
        if name in REFUSED or name.startswith("tf_"):
            raise ValueError(f"{name.upper()} is not accepted: only a plain SELECT from the listed tables, without table functions.")
    if first is None:
        raise ValueError("The query is empty.")
    return sql
