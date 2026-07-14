"""
Report Agent

Assembles the final research document including Executive Summary,
Detailed Research, Academic Papers, GitHub Repos, Citations, and Run Notes.
Exports the report in Markdown (.md), PDF (.pdf), and Microsoft Word (.docx) formats.
"""

import os
import re
from datetime import datetime, timezone
from graph.state import ResearchState

# Document libraries
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from docx import Document

REPORTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reports")

def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:60] or "report"

def generate_pdf_report(path: str, query: str, content: str):
    """Generate a clean, professional PDF file from Markdown content using reportlab."""
    try:
        doc = SimpleDocTemplate(path, pagesize=letter, rightMargin=54, leftMargin=54, topMargin=54, bottomMargin=54)
        story = []
        styles = getSampleStyleSheet()
        
        # Styles customization
        title_style = ParagraphStyle(
            'ReportTitle',
            parent=styles['Heading1'],
            fontSize=22,
            leading=26,
            spaceAfter=20,
            alignment=TA_CENTER
        )
        h2_style = ParagraphStyle(
            'ReportH2',
            parent=styles['Heading2'],
            fontSize=13,
            leading=17,
            spaceBefore=14,
            spaceAfter=6
        )
        body_style = ParagraphStyle(
            'ReportBody',
            parent=styles['BodyText'],
            fontSize=9.5,
            leading=13.5,
            spaceAfter=6
        )
        
        story.append(Paragraph(f"Research Report: {query}", title_style))
        story.append(Spacer(1, 10))
        
        for line in content.split('\n'):
            line = line.strip()
            if not line:
                story.append(Spacer(1, 4))
                continue
            if line.startswith('# '):
                # Title already added
                continue
            elif line.startswith('## '):
                story.append(Paragraph(line[3:], h2_style))
            elif line.startswith('### '):
                story.append(Paragraph(line[4:], h2_style))
            elif line.startswith('- ') or line.startswith('* '):
                # bullet list item
                text = line[2:]
                text = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2" color="#1a56db"><u>\1</u></a>', text)
                text = re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', text)
                text = re.sub(r'\*([^*]+)\*', r'<i>\1</i>', text)
                story.append(Paragraph(f"• {text}", body_style))
            elif re.match(r'^\d+\.\s', line):
                # numbered list item
                text = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2" color="#1a56db"><u>\1</u></a>', line)
                text = re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', text)
                text = re.sub(r'\*([^*]+)\*', r'<i>\1</i>', text)
                story.append(Paragraph(text, body_style))
            else:
                text = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2" color="#1a56db"><u>\1</u></a>', line)
                text = re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', text)
                text = re.sub(r'\*([^*]+)\*', r'<i>\1</i>', text)
                story.append(Paragraph(text, body_style))
                
        doc.build(story)
    except Exception as e:
        print(f"Error compiling PDF: {e}")

def generate_docx_report(path: str, query: str, content: str):
    """Generate a clean Microsoft Word document from Markdown content."""
    try:
        doc = Document()
        doc.add_heading(f"Research Report: {query}", level=0)
        
        for line in content.split('\n'):
            line = line.strip()
            if not line:
                continue
            if line.startswith('# '):
                continue
            elif line.startswith('## '):
                doc.add_heading(line[3:], level=1)
            elif line.startswith('### '):
                doc.add_heading(line[4:], level=2)
            elif line.startswith('- ') or line.startswith('* '):
                text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', line[2:])
                text = text.replace('**', '').replace('*', '')
                doc.add_paragraph(text, style='List Bullet')
            elif re.match(r'^\d+\.\s', line):
                text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', line)
                text = text.replace('**', '').replace('*', '')
                doc.add_paragraph(text, style='List Number')
            else:
                text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', line)
                text = text.replace('**', '').replace('*', '')
                doc.add_paragraph(text)
                
        doc.save(path)
    except Exception as e:
        print(f"Error compiling DOCX: {e}")

def write_report(state: ResearchState) -> dict:
    query = state["query"]
    tasks = state.get("tasks", [])
    web_results = state.get("web_results", []) or []
    papers = state.get("papers", []) or []
    github_repos = state.get("github_repos", []) or []
    summary = state.get("summary", "")
    citations = state.get("citations", []) or []
    errors = state.get("errors", []) or []
    confidence = state.get("confidence", 100.0)

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    tasks_md = "\n".join(f"- {t['description']}" for t in tasks) or "- (none)"
    
    # Format papers
    papers_md = ""
    if papers:
        for i, p in enumerate(papers):
            authors = ", ".join(p.get("authors", [])) or "Unknown Authors"
            year = p.get("year") or "n.d."
            doi_str = f" | DOI: {p.get('doi')}" if p.get('doi') else ""
            papers_md += f"{i+1}. **{p['title']}** ({year})\n   *Authors*: {authors}{doi_str}\n   *URL*: [{p['url']}]({p['url']})\n   *Abstract*: {p['snippet']}\n\n"
    else:
        papers_md = "No academic papers were retrieved.\n"

    # Format github repos
    github_md = ""
    if github_repos:
        for i, r in enumerate(github_repos):
            github_md += f"{i+1}. **[{r['title']}]({r['url']})**\n   {r['snippet']}\n\n"
    else:
        github_md = "No GitHub repositories were retrieved.\n"

    # Format citations
    citations_md = ""
    if citations:
        for i, c in enumerate(citations):
            citations_md += (
                f"### Reference {i+1}: {c['title']}\n"
                f"- **APA**: {c['apa']}\n"
                f"- **IEEE**: {c['ieee']}\n"
                f"- **MLA**: {c['mla']}\n\n"
            )
    else:
        # Fallback if citation agent didn't run
        citations_md = "No citation formatting generated.\n"

    errors_md = "\n".join(f"- {e}" for e in errors) if errors else "None."

    report_md = f"""# Research Report: {query}

*Generated {generated_at}*

## Executive Summary
{summary if summary else "Not enough information found."}

## Research Quality & Verification
- **Overall Confidence Score**: **{confidence:.1f}%**
- **Verification Details**: Refer to the Run Notes in Appendix.

## Detailed Academic Papers
{papers_md}

## Relevant GitHub Codebases
{github_md}

## Citation References
{citations_md}

## Research Tasks Executed
{tasks_md}

## Appendix: Run Notes & Logs
{errors_md}
"""

    os.makedirs(REPORTS_DIR, exist_ok=True)
    slug = _slugify(query)
    
    # Save files
    md_path = os.path.join(REPORTS_DIR, f"{slug}.md")
    pdf_path = os.path.join(REPORTS_DIR, f"{slug}.pdf")
    docx_path = os.path.join(REPORTS_DIR, f"{slug}.docx")

    with open(md_path, "w", encoding="utf-8") as f:
        f.write(report_md)

    generate_pdf_report(pdf_path, query, report_md)
    generate_docx_report(docx_path, query, report_md)

    return {
        "report_markdown": report_md,
        "report_path": md_path,
        "report_pdf_path": pdf_path,
        "report_docx_path": docx_path
    }
