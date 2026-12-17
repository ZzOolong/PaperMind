from fastapi import Response

from app.db.models import Paper

from .schemas import DIMENSIONS, ComparisonRecord, NoteResponse


def attachment(content: str, filename: str, media_type: str = "text/markdown") -> Response:
    return Response(
        content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


def one_line(value: str) -> str:
    return " ".join(value.split())


def table_cell(value: str) -> str:
    return one_line(value).replace("\\", "\\\\").replace("|", r"\|")


def notes_markdown(notes: list[NoteResponse]) -> str:
    lines = ["# 阅读笔记", ""]
    for note in notes:
        lines.extend(
            [
                f"## {one_line(note.title)}",
                "",
                f"- 论文：{one_line(note.paper_title)}",
                f"- 页码：{note.page_number if note.page_number is not None else '未指定'}",
                f"- 收藏：{'是' if note.favorite else '否'}",
                "- 标签：" + ("、".join(tag.name for tag in note.tags) or "无"),
                "",
                note.content,
                "",
            ]
        )
    return "\n".join(lines) + "\n"


def comparison_markdown(record: ComparisonRecord) -> str:
    papers, facts = record.result.papers, record.result.facts
    model = "Mock 演示" if record.provider == "mock" else (record.model or record.provider)
    lines = [
        "# 多论文对比",
        "",
        f"生成方式：{one_line(model)}",
        "",
        "## 原文事实",
        "",
        "| 维度 | " + " | ".join(table_cell(paper.title) for paper in papers) + " |",
        "| --- | " + " | ".join("---" for _ in papers) + " |",
    ]
    for dimension, label in DIMENSIONS.items():
        cells = [
            "；".join(
                f"第 {fact.page} 页 {table_cell(fact.quote)}"
                for fact in facts
                if fact.paper_id == paper.id and fact.dimension == dimension
            )
            or "未找到证据"
            for paper in papers
        ]
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    lines.extend(["", "## 综合总结与归纳", ""])
    if not record.result.observations:
        lines.append("缺少可支持跨论文归纳的证据。")
    lookup = {fact.id: fact for fact in facts}
    titles = {paper.id: paper.title for paper in papers}
    for observation in record.result.observations:
        relation = "共同关注" if observation.relation == "shared_focus" else "侧重点差异"
        if record.provider == "mock" and observation.relation == "different_focus":
            relation = "引文表述不同"
        lines.append(f"- {DIMENSIONS[observation.dimension]} · {relation}")
        for key in observation.fact_ids:
            fact = lookup[key]
            lines.append(
                f"  - {one_line(titles[fact.paper_id])}，第 {fact.page} 页：{one_line(fact.quote)}"
            )
    return "\n".join(lines) + "\n"


_BIBTEX_ESCAPE = str.maketrans(
    {
        "\\": r"\textbackslash{}",
        "{": r"\{",
        "}": r"\}",
        "%": r"\%",
        "#": r"\#",
        "&": r"\&",
        "$": r"\$",
        "_": r"\_",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
)


def bibtex(papers: list[Paper]) -> str:
    entries = []
    for paper in papers:
        fields = {
            "title": paper.title,
            "author": paper.authors,
            "year": paper.publication_year,
            "doi": paper.doi,
        }
        values = [
            f"  {name} = {{{one_line(str(value)).translate(_BIBTEX_ESCAPE)}}}"
            for name, value in fields.items()
            if value is not None and str(value).strip()
        ]
        entries.append(f"@misc{{papermind{paper.id},\n" + ",\n".join(values) + "\n}")
    return "\n\n".join(entries) + "\n"
