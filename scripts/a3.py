#!/usr/bin/env python3
"""Local A3 compositor for page-aligned Japanese reading notes."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import sys
import unicodedata
from tempfile import TemporaryDirectory

import pymupdf as pdf


W, H = 420 * 72 / 25.4, 297 * 72 / 25.4
MID, TOP, END = W / 2, 65, H - 40
RAIL, LEFT, RIGHT = MID - 15, MID + 44, W - 26
WIDTH, GAP = RIGHT - LEFT, 16
INK = (.08, .15, .21)
GRAY = (.28, .37, .44)
ACCENT = (.02, .39, .37)
RULE = (.80, .85, .86)
WHITE = (1, 1, 1)
LATIN, BOLD = pdf.Font("helv"), pdf.Font("hebo")
HEADING = re.compile(
    r"^(?:Theorem|Lemma|Proposition|Corollary|Definition|Assumption|Conjecture|"
    r"Claim|Remark|Example|Algorithm|Figure|Fig\.?|Table|Equation|Box|Scheme)"
    r"\s+(?:[A-Z]?[.]?\d+(?:\.\d+)*[a-z]?|[A-Z]|[IVXLCDM]+)\b", re.I)
# A script check, not a language detector. Kanji-only headings are valid.
JA = re.compile(r"[\u3041-\u3096\u309d-\u309f\u30a1-\u30fa\u30fd-\u30ff"
                r"\u3400-\u9fff\uf900-\ufaff\uff66-\uff9d々〇]")
TOKEN = re.compile(r"\$[^$\n]+\$|[a-zA-Z0-9]+(?:[-.'][a-zA-Z0-9]+)*|[ \t]+|.")
CLOSING = "、。，．・：；？！゛゜々ー〜…」』】）》〉〕］｝”’ぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮヵヶ,.;:!?)]}"
OPENING = "「『【（《〈〔［｛“‘([{"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        h = sha256()
        for buf in iter(lambda: stream.read(1 << 20), b""):
            h.update(buf)
        return h.hexdigest()


def read_source(path):
    doc = pdf.open(path)
    require(doc.is_pdf and not doc.needs_pass and len(doc), "パスワードなしで開ける、1 ページ以上の PDF を指定してください。")
    for page in doc:
        if page.rotation:
            page.remove_rotation()
    return doc


def initialize(src, folder, fingerprint):
    folder.mkdir(parents=True, exist_ok=False)
    pages = []
    flags = pdf.TEXTFLAGS_DICT & ~pdf.TEXT_PRESERVE_IMAGES
    with (folder / "anchors.txt").open("w", encoding="utf-8") as out:
        for p in src:
            n = p.number + 1
            print(f"\n===== {n}   x   y   text =====", file=out)
            found = []
            for block in p.get_text("dict", flags=flags)["blocks"]:
                for line in block.get("lines", []):
                    text = "".join(s["text"] for s in line["spans"]).strip()
                    if not text:
                        continue
                    box = pdf.Rect(line["bbox"])
                    x = box.x0 / p.rect.width
                    y = (box.y0 + box.y1) / (2 * p.rect.height)
                    print(f"{x:.4f} {y:.4f} {text}", file=out)
                    m = HEADING.match(text)
                    if m:
                        found.append(m.group())
            pages.append(dict(page=n, title="", objects=list(dict.fromkeys(found)), notes=[]))
    data = {"sha256": fingerprint, "pages": pages}
    (folder / "notes.json").write_text(json.dumps(data, ensure_ascii=False, indent=2)
                                       + "\n", encoding="utf-8")
    print(f"{len(src)} ページ。原文と照合して notes.json の objects を修正し、見出しと訳注を記入してください。")


def has_japanese(s):
    return isinstance(s, str) and JA.search(s)


def validate(data, fingerprint, count):
    require(isinstance(data, dict) and data.get("sha256") == fingerprint,
            "元の PDF と一致しません。対象の PDF で init を実行し、訳注の対応を確認してください。")
    pages = data.get("pages")
    require(isinstance(pages, list) and len(pages) == count, "PDF と notes.json のページ数が一致しません。")
    for i, p in enumerate(pages, 1):
        tag = f"原文 p. {i}"
        require(isinstance(p, dict) and type(p.get("page")) is int and p["page"] == i,
                f"{tag} が見つからないか、順序が違います。")
        title = p.get("title")
        require(has_japanese(title) and len(title.splitlines()) == 1 and "$" not in title,
                f"{tag} の見出しは数式を含まない日本語の 1 行にしてください。")
        objects = p.get("objects")
        require(isinstance(objects, list) and all(isinstance(s, str) and s.strip()
                                                 for s in objects), f"{tag} の objects は空でない文字列の配列にしてください。")
        require(len(objects) == len(set(objects)), f"{tag} の objects に同名の項目があります。")
        notes = p.get("notes")
        require(isinstance(notes, list) and notes, f"{tag} に訳注がありません。")
        labels = []
        for j, note in enumerate(notes, 1):
            loc = f"{tag} 訳注 {j}"
            require(isinstance(note, dict), f"{loc} の形式が正しくありません。")
            y = note.get("y")
            require(type(y) in (int, float) and 0 <= y <= 1, f"{loc} の y は 0 以上 1 以下の数値にしてください。")
            require(has_japanese(note.get("title")) and has_japanese(note.get("body")),
                    f"{loc} に日本語の小見出しと本文を記入してください。")
            label = note.get("label", "")
            require(isinstance(label, str), f"{loc} の label は文字列にしてください。")
            if label:
                labels.append(label)
            if "to" in note:
                require(type(note["to"]) is int and 1 <= note["to"] <= count,
                        f"{loc} のリンク先が範囲外です。")
        missing = Counter(objects) - Counter(labels)
        extra = Counter(labels) - Counter(objects)
        require(not missing and not extra,
                f"{tag} の未記入項目 {list(missing)}、重複または未登録の項目 {list(extra)}")
    return pages


@lru_cache(maxsize=128)
def formula(text, size):
    require(not JA.search(text), "日本語の説明は MathText の数式の外に書いてください。")
    import matplotlib as mpl
    from matplotlib.mathtext import math_to_image
    from matplotlib.font_manager import FontProperties

    buf = io.BytesIO()
    with mpl.rc_context({"text.usetex": False, "pdf.fonttype": 42,
                         "mathtext.fontset": "stix"}):
        depth = math_to_image(text, buf, format="pdf", prop=FontProperties(size=size))
    return buf.getvalue(), depth


@dataclass
class Piece:
    text: str
    width: float
    up: float
    down: float
    font: pdf.Font | None
    math: bytes | None = None


@lru_cache(maxsize=1)
def japanese_font():
    path = os.environ.get("PAPER_A3_JA_FONT")
    return pdf.Font(fontfile=path) if path else pdf.Font("japan")


def piece(t, size, bold=False):
    if t.startswith("$"):
        require(len(t) > 2 and t.endswith("$"), "数式の前後を $ で囲んでください。")
        blob, depth = formula(t, size + 1)
        with pdf.open(stream=blob, filetype="pdf") as f:
            r = f[0].rect
        return Piece(t, r.width + 4, r.height - depth, depth, None, blob)
    font = (BOLD if bold else LATIN) if t.isascii() else japanese_font()
    require(all(font.has_glyph(ord(c)) for c in t), f"文字 {t!r} を表示できません。フォントまたは表記を変更してください。")
    return Piece(t, font.text_length(t, fontsize=size), size, .30 * size, font)


@dataclass
class Line:
    parts: list[Piece]
    size: float
    color: tuple
    height: float
    baseline: float


def lines(text, size, color, width, bold=False):
    result = []

    def flush(row):
        while row and row[-1].text == " ":
            row.pop()
        if row:
            base = max(size, max(t.up for t in row))
            depth = max(size * .30, max(t.down for t in row))
            result.append(Line(row, size, color, base + depth + 5, base + 1))

    for para in unicodedata.normalize("NFC", text).splitlines():
        row = []
        for token in TOKEN.findall(para.strip()):
            item = piece(" " if token.isspace() else token, size, bold)
            require(item.width <= width, f"行幅を超えています。分割してください {token[:40]}")
            if sum(t.width for t in row) + item.width > width:
                # Keep punctuation clusters together, including combinations like 。」
                cut = len(row)
                while cut and (row[cut - 1].text in OPENING or
                               (row[cut].text if cut < len(row) else token) in CLOSING):
                    cut -= 1
                if not cut or sum(t.width for t in row[cut:]) + item.width > width:
                    cut = len(row)
                flush(row[:cut])
                row = row[cut:]
                while row and row[0].text == " ":
                    row.pop(0)
            if row or item.text != " ":
                row.append(item)
        flush(row)
    return result


@dataclass
class Block:
    index: int
    y: float
    rows: list[Line]
    height: float
    target: int | None


def plan(p):
    sheets = [[]]
    used = 0
    for j, note in enumerate(p["notes"], 1):
        try:
            label = note.get("label")
            head = (label + "   " if label else "") + note["title"]
            rows = lines(head, 14, ACCENT, WIDTH, True)
            rows.extend(lines(note["body"], 12.5, INK, WIDTH))
            if "to" in note:
                rows.extend(lines("参照先　原文 p. " + str(note["to"]), 10, ACCENT, WIDTH))
            height = sum(line.height for line in rows)
            require(height <= END - TOP, "訳注が長すぎます。論理の区切りで分割してください。")
            if used + height > END - TOP:
                sheets.append([])
                used = 0
            sheets[-1].append(Block(j, note["y"], rows, height, note.get("to")))
            used += height + GAP
        except Exception as err:
            raise ValueError(f"原文 p. {p['page']} 訳注 {j} の組版に失敗しました。{err}") from err
    return sheets


class Canvas:
    def __init__(self, page):
        self.page = page
        self.writers = {}

    def draw(self, x, y, line):
        base = y + line.baseline
        if line.color not in self.writers:
            self.writers[line.color] = pdf.TextWriter(self.page.rect)
        writer = self.writers[line.color]
        pending = []
        font = None
        start = x
        for part in line.parts:
            if pending and part.font is not font:
                writer.append((start, base), "".join(pending), font=font, fontsize=line.size)
                pending.clear()
            if part.math:
                r = pdf.Rect(x + 2, base - part.up, x + part.width - 2, base + part.down)
                with pdf.open(stream=part.math, filetype="pdf") as math_doc:
                    self.page.show_pdf_page(r, math_doc, 0)
            else:
                if not pending:
                    start, font = x, part.font
                pending.append(part.text)
            x += part.width
        if pending:
            writer.append((start, base), "".join(pending), font=font, fontsize=line.size)
        return y + line.height

    def label(self, x, y, text, size, color, width, center=False):
        rows = lines(text, size, color, width, bold=True)
        require(len(rows) == 1, f"見出しを短くしてください {text}")
        if center:
            x -= sum(t.width for t in rows[0].parts) / 2
        self.draw(x, y, rows[0])

    def badge(self, x, y, number):
        self.page.draw_circle((x, y), 9, color=None, fill=ACCENT)
        self.label(x, y - 5.7, str(number), 9 if number < 100 else 7, WHITE, 16, True)

    def finish(self):
        for color, writer in self.writers.items():
            writer.write_text(self.page, color=color)


def fit(rect):
    scale = min((RAIL - 24) / rect.width, (H - 16) / rect.height)
    w, h = rect.width * scale, rect.height * scale
    x, y = (RAIL - 6 - w) / 2, (H - h) / 2
    return pdf.Rect(x, y, x + w, y + h)


def draw_sheet(src, page, p, blocks, part, parts, first):
    i = p["page"] - 1
    original = src[i]
    box = fit(original.rect)
    if original.get_contents():
        page.show_pdf_page(box, src, i)
    page.draw_line((MID, 14), (MID, H - 14), color=RULE, width=.8)
    page.draw_line((MID + 20, 49), (RIGHT, 49), color=RULE, width=.8)
    page.draw_line((MID + 20, END + 8), (RIGHT, END + 8), color=RULE, width=.6)
    canvas = Canvas(page)
    canvas.label(MID + 20, 15, f"原文 p. {i + 1}", 12, ACCENT, 98)
    canvas.label(MID + 118, 12, p["title"], 17, INK, RIGHT - MID - 118)
    footer = f"日本語訳・解説    /    {part} 枚目（全 {parts} 枚）" if parts > 1 else "日本語訳・解説"
    canvas.label(MID + 20, END + 14, footer, 10, GRAY, 250)
    canvas.label(RIGHT - 70, END + 14, f"{page.number + 1:03d}", 10, GRAY, 70)
    # Sort only the gutter markers. Notes follow the supplied reading order.
    low = 16
    for k, block in enumerate(sorted(blocks, key=lambda b: b.y)):
        high = H - 16 - 22 * (len(blocks) - k - 1)
        pos = max(low, min(high, box.y0 + block.y * box.height))
        canvas.badge(RAIL, pos, block.index)
        low = pos + 22
    y = TOP
    remain = sum(b.height for b in blocks) + GAP * (len(blocks) - 1)
    for b in blocks:
        y = max(y, min(END - remain, box.y0 + b.y * box.height - 9))
        canvas.badge(MID + 24, y + 9, b.index)
        for line in b.rows:
            y = canvas.draw(LEFT, y, line)
        if b.target:
            page.insert_link(dict(kind=pdf.LINK_GOTO, page=first[b.target - 1],
                                  **{"from": pdf.Rect(LEFT, y - b.rows[-1].height, LEFT + 120, y)}))
        remain -= b.height + GAP
        y += GAP
    canvas.finish()
    # Transfer only internal jumps. Do not import interactive actions.
    transform = original.rect.torect(box)
    for link in original.get_links():
        dest = link.get("page", -1)
        if link["kind"] == pdf.LINK_GOTO and 0 <= dest < len(src):
            area = (link["from"] & original.rect) * transform
            if not area.is_empty:
                jump = {"kind": pdf.LINK_GOTO, "from": area, "page": first[dest]}
                point = link.get("to")
                target = src[dest].rect
                if isinstance(point, pdf.Point) and point in target:
                    jump["to"] = point * target.torect(fit(target))
                page.insert_link(jump)


def markdown(pages):
    for p in pages:
        yield f"## 原文 p. {p['page']}　{p['title']}\n"
        for j, n in enumerate(p["notes"], 1):
            head = "　".join(t for t in (n.get("label"), n["title"]) if t)
            yield f"### {j}　{head}\n"
            yield n["body"] + "\n"
            if "to" in n:
                yield f"参照先　原文 p. {n['to']}\n"


def verify(path, total, pages):
    with pdf.open(path) as checked:
        require(len(checked) == total and len(checked.get_toc()) == len(pages), "ページ数またはしおりの数が一致しません。")
        for p in checked:
            require(abs(p.rect.width - W) < .1 and abs(p.rect.height - H) < .1, "用紙サイズが A3 横ではありません。")
            text = p.get_text(clip=pdf.Rect(MID, TOP - 8, W, END + 8))
            require(has_japanese(text), f"出力ページ {p.number + 1} の右欄から日本語を抽出できません。")
            for link in p.get_links():
                require(link["kind"] == pdf.LINK_GOTO and 0 <= link.get("page", -1) < total,
                        f"出力ページ {p.number + 1} に無効なリンクがあります。")


def render(src, folder, fingerprint, output):
    require(not output.exists(), "出力先にはまだ存在しないディレクトリを指定してください。")
    data = json.loads((folder / "notes.json").read_text(encoding="utf-8-sig"))
    pages = validate(data, fingerprint, len(src))
    plans = [plan(p) for p in pages]
    first, total = [], 0
    for sheets in plans:
        first.append(total)
        total += len(sheets)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        path = Path(tmp) / "reading-a3-ja.pdf"
        with pdf.open() as doc:
            for _ in range(total):
                doc.new_page(width=W, height=H)
            toc = []
            for i, (p, sheets) in enumerate(zip(pages, plans)):
                toc.append([1, f"{i + 1}   {p['title']}", first[i] + 1])
                for j, blocks in enumerate(sheets):
                    draw_sheet(src, doc[first[i] + j], p, blocks, j + 1, len(sheets), first)
            doc.set_toc(toc)
            doc.subset_fonts()
            doc.save(path, garbage=3, deflate=True)
        verify(path, total, pages)
        output.mkdir()
        path.replace(output / path.name)
    (output / "notes.md").write_text("\n".join(markdown(pages)), encoding="utf-8")
    notes = sum(len(p["notes"]) for p in pages)
    objects = sum(len(p["objects"]) for p in pages)
    print(f"原文 {len(src)} ページ、訳注 {notes} 件、登録項目 {objects} 件、A3 横 {total} 枚。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("init", "render"):
        sub = commands.add_parser(command)
        sub.add_argument("pdf", type=Path)
        sub.add_argument("work", type=Path)
        if command == "render":
            sub.add_argument("output", type=Path)
    args = parser.parse_args()
    fingerprint = digest(args.pdf)
    with read_source(args.pdf) as src:
        if args.command == "init":
            initialize(src, args.work, fingerprint)
        else:
            render(src, args.work, fingerprint, args.output)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, RuntimeError, ImportError) as error:
        sys.exit(str(error))
