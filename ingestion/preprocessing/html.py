from bs4 import BeautifulSoup
import unicodedata

def clean(text):
    return " ".join(unicodedata.normalize("NFC", text).split())


def table_lines(table):
    rows = [[clean(cell.get_text(" ", strip=True)) for cell in tr.find_all(["td", "th"])]
            for tr in table.find_all("tr")]
    if not rows:
        return []
    headers = rows[0]
    return [" · ".join(f"{k}: {v}" for k, v in zip(headers, row, strict=True)) for row in rows[1:]]


def parse_html(html):
    soup = BeautifulSoup(html or "", "html.parser")
    for tag in soup.select("nav, footer, script, style, [hidden]"):
        tag.decompose()
    sections = []
    for block in soup.select("section[id]"):
        heading = clean(block.h2.get_text(" ", strip=True))
        parts = []
        for node in block.find_all(["p", "li", "aside", "table"]):
            if node.find_parent(["table", "li", "aside"]):
                continue
            if node.name == "table":
                parts.extend(table_lines(node))
            else:
                text = clean(node.get_text(" ", strip=True))
                if text:
                    parts.append(text)
        if parts:
            sections.append((block["id"], heading, "\n".join(parts)))
    return sections
