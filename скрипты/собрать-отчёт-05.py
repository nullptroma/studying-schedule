#!/usr/bin/env python3
"""Собирает отчёт 5 из заметки постановки и глав в методика/, выгружает PlantUML."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRIEF = ROOT / "отчёт-5.md"
CHAPTERS = ROOT / "методика"
OUT = ROOT / "Report" / "reports" / "05-методика"
PUML = ROOT / "Report" / "puml"
REPORT = OUT / "report.typ"

SPECIAL = set("\\#$*_`<>@~[]")
FIGURE_MAX_H = "9.5cm"
PAGE_MARGIN = "margin: (left: 30mm, right: 15mm, top: 20mm, bottom: 20mm), footer: pz_page_footer"
DIRECTIVES = ("Подпись:", "Колонки:", "Шрифт:", "Страница:", "Рисунок:")


def escape(text: str) -> str:
    text = text.replace("—", "–")
    text = "".join("\\" + ch if ch in SPECIAL else ch for ch in text)
    return text.replace("\\_", "\\_\u200b")


def break_urls(text: str) -> str:
    def repl(match: re.Match[str]) -> str:
        return "/\u200b".join(match.group(0).split("/"))

    return re.sub(r"https?://\S+", repl, text)


def inline(text: str) -> str:
    text = break_urls(text)
    parts: list[str] = []
    pattern = re.compile(
        r"\[([^\[\]]+)\]\((?:<[^>]+>|[^)]+)\)|\*\*([^*]+)\*\*|\{рис:([\w-]+)\}"
    )
    pos = 0
    for match in pattern.finditer(text):
        parts.append(escape(text[pos : match.start()]))
        if match.group(1) is not None:
            parts.append(escape(match.group(1)))
        elif match.group(2) is not None:
            parts.append("#strong[" + escape(match.group(2)) + "]")
        else:
            parts.append(f"#ref(<{match.group(3)}>, supplement: [рисунке])")
        pos = match.end()
    parts.append(escape(text[pos:]))
    return "".join(parts)


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    meta: dict[str, str] = {}
    for line in text[4:end].splitlines():
        if not line.strip() or line[:1] in " \t-" or ":" not in line:
            continue
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip().strip('"').strip("'")
    return meta, text[end + 4 :].lstrip("\n")


def split_heading(body: str, level: int) -> tuple[str, list[tuple[str, str]]]:
    marker = "#" * level + " "
    parts = re.split(rf"\n(?={marker})", "\n" + body.strip())
    preamble = ""
    sections: list[tuple[str, str]] = []
    for part in parts:
        part = part.strip("\n")
        if part.startswith(marker):
            title, _, rest = part.partition("\n")
            sections.append((title[len(marker) :].strip(), rest.strip()))
        else:
            preamble = part.strip()
    return preamble, sections


def load(path: Path) -> tuple[dict[str, str], str, str, list[tuple[str, str]]]:
    if not path.is_file():
        raise SystemExit(f"нет заметки: {path.relative_to(ROOT)}")
    meta, body = parse_frontmatter(path.read_text(encoding="utf-8"))
    match = re.match(r"#\s+(.+)\n+", body)
    if not match:
        raise SystemExit(f"{path.name}: нет заголовка первого уровня")
    preamble, sections = split_heading(body[match.end() :], 2)
    return meta, match.group(1).strip(), preamble, sections


# --- блоки markdown ---------------------------------------------------------


class Figures:
    def __init__(self) -> None:
        self.items: list[tuple[str, str, str, str]] = []

    def add(self, spec: str, code: str, where: str) -> str:
        fields = [field.strip() for field in spec.split("|")]
        if len(fields) != 3 or not all(fields):
            raise SystemExit(f"{where}: директива «Рисунок:» ждёт «файл | метка | подпись»")
        name, label, caption = fields
        if not code.startswith("@startuml") or "@enduml" not in code:
            raise SystemExit(f"{where}: блок plantuml без @startuml/@enduml")
        self.items.append((name, label, caption, code))
        return "\n".join([
            "#figure(",
            "  placement: auto,",
            f'  pz-fit-image("../../images/{name}.png", {FIGURE_MAX_H}),',
            f"  caption: [{inline(caption)}],",
            f") <{label}>",
        ])


def render_table(caption: str, raw_rows: list[str], columns: str | None, size: str | None) -> str:
    rows: list[list[str]] = []
    for raw in raw_rows:
        cells = [cell.strip() for cell in raw.strip().strip("|").split("|")]
        if cells and all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
            continue
        rows.append(cells)
    if len(rows) < 2:
        raise SystemExit(f"пустая таблица «{caption}»")
    header, body = rows[0], rows[1:]
    width = len(header)
    lines = [
        "#pz-table(",
        f"  [{inline(caption)}],",
        f"  {columns.strip() if columns else width},",
        "  table.header(" + ", ".join(f"[{inline(cell)}]" for cell in header) + "),",
    ]
    for row in body:
        if len(row) > width:
            raise SystemExit(f"в таблице «{caption}» лишние ячейки: {row}")
        padded = row + [""] * (width - len(row))
        total = any(cell.startswith("Итого") for cell in padded)
        cells = [f"[#strong[{inline(c)}]]" if total and c else f"[{inline(c)}]" for c in padded]
        lines.append("  " + ", ".join(cells) + ",")
    lines.append(")")
    table = "\n".join(lines)
    if size or width >= 3:
        table = f"#text(size: {size or '11pt'})[\n" + table + "\n]"
    return table


def md_blocks(markdown: str, where: str, figures: Figures) -> str:
    lines = markdown.splitlines()
    out: list[str] = []
    index = 0
    caption: str | None = None
    columns: str | None = None
    size: str | None = None
    landscape = False
    while index < len(lines):
        stripped = lines[index].strip()
        if not stripped:
            index += 1
            continue
        key, _, value = stripped.partition(":")
        if stripped.startswith(DIRECTIVES[:4]):
            value = value.strip()
            if key == "Подпись":
                caption = value
            elif key == "Колонки":
                columns = value
            elif key == "Шрифт":
                size = value
            else:
                landscape = value == "альбомная"
            index += 1
            continue
        if stripped.startswith("Рисунок:"):
            index += 1
            if index >= len(lines) or lines[index].strip() != "```plantuml":
                raise SystemExit(f"{where}: после «Рисунок:» нет блока plantuml")
            index += 1
            code: list[str] = []
            while index < len(lines) and lines[index].strip() != "```":
                code.append(lines[index])
                index += 1
            index += 1
            out.extend([figures.add(value, "\n".join(code).strip() + "\n", where), ""])
            continue
        if stripped.startswith("|"):
            rows: list[str] = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                rows.append(lines[index].strip())
                index += 1
            table = render_table(caption or where, rows, columns, size)
            if landscape:
                table = "\n".join([
                    f"#set page(flipped: true, {PAGE_MARGIN})",
                    table,
                    f"#set page(flipped: false, {PAGE_MARGIN})",
                ])
            out.extend([table, ""])
            caption, columns, size, landscape = None, None, None, False
            continue
        if stripped.startswith("- "):
            while index < len(lines) and lines[index].strip().startswith("- "):
                out.append("- " + inline(lines[index].strip()[2:].strip()))
                index += 1
            out.append("")
            continue
        if re.match(r"\d+\.\s", stripped):
            while index < len(lines) and re.match(r"\d+\.\s", lines[index].strip()):
                out.append("+ " + inline(re.sub(r"^\d+\.\s+", "", lines[index].strip())))
                index += 1
            out.append("")
            continue
        paragraph = [stripped]
        index += 1
        while index < len(lines):
            nxt = lines[index].strip()
            if not nxt or nxt.startswith(("- ", "|", "```") + DIRECTIVES) or re.match(r"\d+\.\s", nxt):
                break
            paragraph.append(nxt)
            index += 1
        out.extend([inline(" ".join(paragraph)), ""])
    return "\n".join(out).rstrip()


FIT_IMAGE = """#let pz-fit-image(path, max-height) = layout(size => {
  let wide = image(path, width: size.width)
  if measure(wide).height > max-height { image(path, height: max-height) } else { wide }
})"""


def wrap(body: str) -> str:
    header = ["// Собран скриптом скрипты/собрать-отчёт-05.py."]
    if "pz-table" in body:
        header.append('#import "../../includes/common.typ": pz-table')
    if "pz_page_footer" in body:
        header.append('#import "../../includes/pz-pagination.typ": pz_page_footer')
    if "pz-fit-image" in body:
        header.extend(["", FIT_IMAGE])
    if "pz-table" in body:
        header.extend([
            "",
            "#show table: set par(justify: false)",
            "#show table: set enum(indent: 0pt, body-indent: 0.4em)",
            "#show figure.caption.where(kind: table): it => block(sticky: true, it)",
        ])
    return "\n".join(header) + "\n\n" + body.rstrip() + "\n"


def write(name: str, text: str) -> None:
    path = OUT / name
    path.write_text(text, encoding="utf-8")
    print(path.relative_to(ROOT))


def require(sections: dict[str, str], names: tuple[str, ...], where: str) -> None:
    for name in names:
        if name not in sections:
            raise SystemExit(f"{where}: нет секции «{name}»")


def prepare_puml(code: str) -> str:
    header = "@startuml\n!include _gost-theme.inc.puml\nskinparam dpi 144\nskinparam monochrome false\n"
    return header + code[len("@startuml\n") :]


# --- главы -----------------------------------------------------------------


def section_body(body: str, where: str, figures: Figures, level: int) -> list[str]:
    preamble, subsections = split_heading(body, level + 1)
    parts: list[str] = []
    if preamble:
        parts.extend([md_blocks(preamble, where, figures), ""])
    for title, text in subsections:
        parts.extend(["=" * level + "= " + inline(title), ""])
        parts.extend(section_body(text, title, figures, level + 1))
    return parts


def chapter(
    title: str,
    preamble: str,
    sections: list[tuple[str, str]],
    figures: Figures,
    landscape: bool = False,
) -> str:
    parts = [f"#set page(flipped: true, {PAGE_MARGIN})", ""] if landscape else []
    parts.extend(["= " + inline(title), ""])
    if preamble:
        parts.extend([md_blocks(preamble, title, figures), ""])
    for name, body in sections:
        parts.extend(["== " + inline(name), ""])
        parts.extend(section_body(body, name, figures, 2))
    if landscape:
        parts.append(f"#set page(flipped: false, {PAGE_MARGIN})")
    return wrap("\n".join(parts))


def intro(brief: dict[str, str], figures: Figures) -> str:
    return wrap("\n".join([
        "#heading(numbering: none, outlined: true)[Введение]",
        "",
        md_blocks(brief["Цель"], "Цель", figures),
        "",
        "Для достижения цели выполнены следующие задачи:",
        "",
        md_blocks(brief["Этапы"], "Этапы", figures),
        "",
        "Работа выполняется после UML-моделирования и предшествует реализации: модель работы № 4 "
        "отвечает, что строится, эта работа – как организовать его создание. Формы приложений А–Е "
        "методических указаний заполнены в разделах 2–7, рекомендательный документ – раздел 8, "
        "контрольный лист по приложению Ж приведён в приложении А отчёта.",
    ]))


def appendix(brief: dict[str, str], figures: Figures) -> str:
    return wrap("\n".join([
        '#import "../../includes/common.typ": pz-appendix-title',
        "",
        "#pz-appendix-title[Контрольный лист отчёта]",
        "",
        md_blocks(brief["Контрольный лист"], "Контрольный лист", figures),
    ]))


def splice_includes(names: list[str]) -> None:
    text = REPORT.read_text(encoding="utf-8")
    block = "// body:begin\n" + "".join(f'#include "{name}"\n' for name in names) + "// body:end"
    new, count = re.subn(r"// body:begin\n.*?// body:end", block, text, count=1, flags=re.S)
    if count != 1:
        raise SystemExit("в report.typ нет маркеров body:begin / body:end")
    if new != text:
        REPORT.write_text(new, encoding="utf-8")


def main() -> None:
    _meta, _title, _pre, brief_list = load(BRIEF)
    brief = dict(brief_list)
    require(brief, ("Цель", "Этапы", "Проект", "Вывод", "Источники", "Контрольный лист"), BRIEF.name)

    chapters = []
    for path in sorted(CHAPTERS.glob("*.md")):
        meta, title, preamble, sections = load(path)
        if meta.get("тип") != "глава":
            continue
        if not meta.get("порядок"):
            raise SystemExit(f"{path.name}: нет поля «порядок»")
        landscape = meta.get("ориентация", "книжная") == "альбомная"
        chapters.append((int(meta["порядок"]), landscape, title, preamble, sections))
    chapters.sort()
    if not chapters:
        raise SystemExit("нет глав в методика/")

    OUT.mkdir(parents=True, exist_ok=True)
    figures = Figures()
    names = ["проект.typ"]

    write("введение.typ", intro(brief, figures))
    project_pre, project = split_heading(brief["Проект"], 3)
    write("проект.typ", chapter(
        "Описание проекта и исходные артефакты",
        project_pre,
        project,
        figures,
    ))
    for order, landscape, title, preamble, sections in chapters:
        name = f"глава-{order}.typ"
        write(name, chapter(title, preamble, sections, figures, landscape))
        names.append(name)
    write("заключение.typ", wrap("\n".join([
        "#heading(numbering: none, outlined: true)[Заключение]",
        "",
        md_blocks(brief["Вывод"], "Вывод", figures),
    ])))
    write("источники.typ", wrap("\n".join([
        "#heading(numbering: none, outlined: true)[Список использованных источников]",
        "",
        md_blocks(brief["Источники"], "Источники", figures),
    ])))
    write("приложение-а.typ", appendix(brief, figures))

    PUML.mkdir(parents=True, exist_ok=True)
    for name, _label, _caption, code in figures.items:
        puml = PUML / f"{name}.puml"
        puml.write_text(prepare_puml(code), encoding="utf-8")
        print(puml.relative_to(ROOT))

    splice_includes(names)
    print(f"глав: {len(chapters) + 1}, рисунков: {len(figures.items)}")


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        raise SystemExit(0)
