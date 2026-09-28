"""Auto-artifacts: turn a long or structured answer into a live artifact while it streams.

md_to_blocks() converts markdown into artifact blocks: fenced code -> code, pipe tables
-> table, everything else -> markdown text blocks split at headings. It tolerates
half-written input (an unclosed code fence is shown as code in progress).
"""

import re

STRUCTURE = re.compile(r"(^|\n)\s*(#{1,4}\s|[-*•]\s|\d+[.)]\s|\||```)")


def wants_artifact(text: str) -> bool:
    t = strip_topic(text)
    return len(t) > 420 or (len(t) > 200 and bool(STRUCTURE.search(t)))


def strip_topic(text: str) -> str:
    i = text.find("TOPIC:")
    return (text[:i] if i >= 0 else text).strip()


def title_for(question: str, text: str) -> str:
    m = re.match(r"\A\s*#{1,2}\s+(.+)$", text, flags=re.M)     # only a title at the very top
    if m:
        return m.group(1).strip()[:80]
    q = re.sub(r"^\W*(hey|ok|okay)?\W*martin\b\W*", "", question.strip(), flags=re.I)
    q = re.sub(r"\s+", " ", q).strip(" ?.!")
    q = q[:1].upper() + q[1:]
    return (q[:77] + "…") if len(q) > 78 else (q or "Answer")


def _table(lines):
    rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in lines]
    rows = [r for r in rows if not all(re.fullmatch(r":?-{2,}:?", c) for c in r if c)]
    if len(rows) < 2:
        return None
    return {"type": "table", "columns": rows[0], "rows": rows[1:]}


def md_to_blocks(text: str) -> list[dict]:
    text = strip_topic(text)
    # drop a leading H1/H2 that became the title
    text = re.sub(r"^\s*#{1,2}\s+.+\n", "", text, count=1)
    blocks, parts = [], re.split(r"(```[\w+-]*\n?)", text)
    in_code, lang, buf = False, "", ""
    for part in parts:
        if part.startswith("```"):
            if in_code:
                blocks.append({"type": "code", "lang": lang, "code": buf.rstrip("\n")})
                in_code, buf = False, ""
            else:
                blocks.extend(_prose(buf))
                in_code, lang, buf = True, part[3:].strip(), ""
        else:
            buf += part
    if in_code:
        blocks.append({"type": "code", "lang": lang, "code": buf.rstrip("\n")})
    else:
        blocks.extend(_prose(buf))
    return [b for b in blocks if b]


def _prose(text: str) -> list[dict]:
    out, para, table = [], [], []

    def flush_para():
        t = "\n".join(para).strip()
        if t:
            out.append({"type": "text", "text": t})
        para.clear()

    def flush_table():
        if table:
            tb = _table(table)
            if tb:
                out.append(tb)
            else:
                para.extend(table)
            table.clear()

    for line in text.split("\n"):
        if line.strip().startswith("|"):
            flush_para()
            table.append(line)
            continue
        flush_table()
        if re.match(r"^\s*#{1,4}\s", line):          # a heading starts a new section
            flush_para()
            para.append("**" + re.sub(r"^\s*#{1,4}\s+", "", line).strip() + "**")
            continue
        para.append(line)
    flush_table()
    flush_para()
    return out
