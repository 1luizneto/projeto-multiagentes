"""Converte docs/relatorio-final.md em docs/relatorio-final.html (para PDF).

Conversor mínimo, só com o Markdown que o relatório usa: títulos, parágrafos,
listas, tabelas, bloco de código, negrito, código inline e links.
Uso: python3 docs/gerar_relatorio_pdf.py  (depois imprimir o HTML em PDF)
"""

import html
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parent
SRC = DOCS / "relatorio-final.md"
OUT = DOCS / "relatorio-final.html"

CSS = """
@page { size: A4; margin: 16mm 16mm 16mm 16mm; }
body { font-family: Helvetica, Arial, sans-serif; font-size: 9.6pt;
       line-height: 1.38; color: #1a1a1a; }
h1 { font-size: 16pt; margin: 0 0 4pt; line-height: 1.2; }
h2 { font-size: 12.5pt; margin: 13pt 0 4pt; color: #1f4e9c;
     border-bottom: 1px solid #d0d7e2; padding-bottom: 2pt; }
h3 { font-size: 10.5pt; margin: 9pt 0 3pt; }
p { margin: 4pt 0; }
ul, ol { margin: 3pt 0; padding-left: 16pt; }
li { margin: 1.5pt 0; }
table { border-collapse: collapse; width: 100%; margin: 5pt 0 7pt;
        font-size: 8.4pt; line-height: 1.3; page-break-inside: avoid; }
th, td { border: 1px solid #c9d0db; padding: 2.5pt 4pt; text-align: left;
         vertical-align: top; }
th { background: #eef2f8; }
code { font-family: Menlo, monospace; font-size: 8.4pt; background: #f2f4f7;
       padding: 0 2px; border-radius: 2px; }
pre { background: #f2f4f7; padding: 6pt 8pt; border-radius: 3px;
      font-size: 7.8pt; line-height: 1.35; white-space: pre-wrap;
      page-break-inside: avoid; }
pre code { background: none; padding: 0; font-size: inherit; }
hr { border: 0; border-top: 1px solid #d0d7e2; margin: 12pt 0 6pt; }
a { color: #1f4e9c; text-decoration: none; }
h2, h3 { page-break-after: avoid; }
"""


def inline(text: str) -> str:
    parts = re.split(r"(`[^`]+`)", text)
    out = []
    for part in parts:
        if part.startswith("`") and part.endswith("`") and len(part) > 1:
            out.append(f"<code>{html.escape(part[1:-1])}</code>")
            continue
        s = html.escape(part, quote=False)
        s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
        s = re.sub(r"(https?://[^\s<)]+)", r'<a href="\1">\1</a>', s)
        out.append(s)
    return "".join(out)


def convert(md: str) -> str:
    lines = md.splitlines()
    out: list[str] = []
    para: list[str] = []
    i = 0

    def flush_para():
        if para:
            out.append(f"<p>{inline(' '.join(para))}</p>")
            para.clear()

    def is_list_item(line: str):
        return re.match(r"^(\s*)(- |\d+\. )", line)

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            flush_para()
            i += 1
        elif stripped.startswith("```"):
            flush_para()
            i += 1
            code = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1
            out.append(f"<pre><code>{html.escape(chr(10).join(code))}</code></pre>")
        elif re.match(r"^#{1,3} ", line):
            flush_para()
            level = len(line.split(" ")[0])
            out.append(f"<h{level}>{inline(line[level + 1:])}</h{level}>")
            i += 1
        elif stripped == "---":
            flush_para()
            out.append("<hr>")
            i += 1
        elif stripped.startswith("|"):
            flush_para()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-+:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            head, *body = rows
            t = ["<table><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr>"]
            for r in body:
                t.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>")
            out.append("".join(t) + "</table>")
        elif is_list_item(line):
            flush_para()
            ordered = bool(re.match(r"^\s*\d+\. ", line))
            tag = "ol" if ordered else "ul"
            items: list[list[str]] = []
            while i < len(lines) and lines[i].strip():
                m = is_list_item(lines[i])
                if m:
                    items.append([lines[i][m.end():].strip()])
                elif lines[i].startswith(" "):
                    items[-1].append(lines[i].strip())
                else:
                    break
                i += 1
            lis = "".join(f"<li>{inline(' '.join(it))}</li>" for it in items)
            out.append(f"<{tag}>{lis}</{tag}>")
        else:
            para.append(stripped)
            i += 1
    flush_para()
    return "\n".join(out)


def main():
    body = convert(SRC.read_text(encoding="utf-8"))
    OUT.write_text(
        "<!DOCTYPE html><html lang='pt-BR'><head><meta charset='utf-8'>"
        f"<title>Relatório final</title><style>{CSS}</style></head>"
        f"<body>{body}</body></html>",
        encoding="utf-8",
    )
    print(OUT)


if __name__ == "__main__":
    main()
