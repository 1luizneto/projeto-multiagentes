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
@page { size: A4; margin: 15mm 14mm 15mm 14mm; }
body { font-family: "Times New Roman", Times, serif; font-size: 9.6pt;
       line-height: 1.25; color: #000; text-align: justify;
       hyphens: auto; }
header { text-align: center; margin-bottom: 10pt; }
header h1 { font-size: 15pt; font-weight: bold; margin: 0 0 3pt;
            line-height: 1.2; }
header .sub { font-size: 10pt; font-style: italic; margin: 0 0 5pt; }
header .autores { font-size: 10.5pt; margin: 0; }
footer { margin-top: 8pt; padding-top: 4pt; border-top: 0.5pt solid #000; }
footer p { margin: 0 0 2.5pt; }
main { column-count: 2; column-gap: 7mm; column-rule: 0.5pt solid #000;
       column-fill: balance; }
h2 { font-size: 10.5pt; font-weight: bold; text-transform: uppercase;
     letter-spacing: 0.3pt; margin: 9pt 0 3pt; text-align: left; }
h2:first-child { margin-top: 0; }
h3 { font-size: 9.8pt; font-weight: bold; font-style: italic;
     margin: 7pt 0 2pt; text-align: left; }
p { margin: 0 0 3.5pt; }
ul, ol { margin: 2pt 0 4pt; padding-left: 12pt; }
li { margin: 1pt 0; break-inside: avoid; }
table { border-collapse: collapse; width: 100%; margin: 5pt 0 6pt;
        font-size: 8.2pt; line-height: 1.2; text-align: left;
        border-top: 1pt solid #000; border-bottom: 1pt solid #000;
        break-inside: avoid; }
table.wide { column-span: all; }
th { border-bottom: 0.6pt solid #000; font-weight: bold; }
th, td { padding: 1.8pt 3pt; vertical-align: top; }
code { font-family: Menlo, "Courier New", monospace; font-size: 7.8pt; }
pre { column-span: all; font-size: 7.4pt; line-height: 1.3;
      white-space: pre-wrap; margin: 3pt 0 4pt; padding: 3pt 0;
      border-top: 0.5pt solid #000; border-bottom: 0.5pt solid #000;
      break-inside: avoid; text-align: left; }
pre code { font-size: inherit; }
hr { display: none; }
a { color: #000; text-decoration: none; }
h2, h3 { break-after: avoid; }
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
            cls = ' class="wide"' if len(head) > 2 else ""
            t = [f"<table{cls}><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr>"]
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
    head, rest = body.split("<h2>", 1)
    m = re.search(r"<h1>(.*?)</h1>", head)
    titulo = m.group(1).split(" — ")[-1]
    autores = re.search(r"<b>Autores:</b>\s*(.*?)</p>", head).group(1)
    autores = autores.replace(" e ", " · ")
    corpo, rodape = rest.split("<p><b>Código:</b>", 1)
    rodape = "<p><b>Código:</b>" + rodape
    OUT.write_text(
        "<!DOCTYPE html><html lang='pt-BR'><head><meta charset='utf-8'>"
        f"<title>Relatório final</title><style>{CSS}</style></head><body>"
        f"<header><h1>{titulo}</h1>"
        "<p class='sub'>Relatório final — Projeto integrador, Sistemas Multiagentes</p>"
        f"<p class='autores'>{autores}</p></header>"
        f"<main><h2>{corpo}</main><footer>{rodape}</footer></body></html>",
        encoding="utf-8",
    )
    print(OUT)


if __name__ == "__main__":
    main()
