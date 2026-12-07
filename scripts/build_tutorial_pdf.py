#!/usr/bin/env python3
"""
Convert DATABASE_TYPES_SELECTION_AND_SCALING_TUTORIAL.md into an executive,
publication-quality university textbook / technical report PDF using
headless Chrome, KaTeX, Mermaid.js, and CSS Paged Media.
"""

import os
import re
import subprocess
import sys
import markdown

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MD_FILE = os.path.join(WORKSPACE_DIR, "DATABASE_TYPES_SELECTION_AND_SCALING_TUTORIAL.md")
HTML_FILE = os.path.join(WORKSPACE_DIR, "DATABASE_TYPES_SELECTION_AND_SCALING_TUTORIAL.html")
PDF_FILE = os.path.join(WORKSPACE_DIR, "DATABASE_TYPES_SELECTION_AND_SCALING_TUTORIAL.pdf")

def preprocess_markdown(text):
    # 1. Extract and convert GitHub alerts: > [!NOTE], > [!TIP], > [!IMPORTANT], > [!WARNING]
    def replace_alert(match):
        alert_type = match.group(1).upper()
        content = match.group(2).strip()
        # Remove leading '> ' from content lines
        content_lines = [re.sub(r"^>\s?", "", line) for line in content.split("\n")]
        body_md = "\n".join(content_lines).strip()
        body_html = markdown.markdown(body_md, extensions=['tables', 'fenced_code'])
        
        return f'<div class="callout callout-{alert_type.lower()}"><div class="callout-header"><span class="callout-badge">{alert_type}</span></div><div class="callout-body">{body_html}</div></div>\n'

    # Match blockquotes starting with [!TYPE]
    alert_pattern = re.compile(r"^>\s*\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*\n((?:>.*(?:\n|$))+)", re.MULTILINE)
    text = alert_pattern.sub(replace_alert, text)

    # 2. Extract mermaid code fences before markdown parsing so they don't get escaped
    mermaid_blocks = []
    def save_mermaid(match):
        idx = len(mermaid_blocks)
        raw_mermaid = match.group(1).strip()
        mermaid_blocks.append(raw_mermaid)
        return f"<!--MERMAID_BLOCK_{idx}-->"

    text = re.sub(r"```mermaid\n(.*?)```", save_mermaid, text, flags=re.DOTALL)

    return text, mermaid_blocks

def build_html(md_content, mermaid_blocks):
    # Parse markdown into HTML
    md = markdown.Markdown(extensions=['tables', 'fenced_code', 'toc', 'attr_list'])
    html_body = md.convert(md_content)

    # Restore mermaid blocks
    for idx, block in enumerate(mermaid_blocks):
        clean_code = block.replace("<", "&lt;").replace(">", "&gt;")
        mermaid_div = f'<div class="mermaid-container"><pre class="mermaid">\n{clean_code}\n</pre></div>'
        html_body = html_body.replace(f"<!--MERMAID_BLOCK_{idx}-->", mermaid_div)

    # Build full standalone HTML
    full_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>A Beginner's Guide to Database Systems: Types, Choosing One, and Scaling</title>
  
  <!-- KaTeX for crisp mathematical formulas -->
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.9/dist/katex.min.css">
  <script src="https://cdn.jsdelivr.net/npm/katex@0.16.9/dist/katex.min.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/katex@0.16.9/dist/contrib/auto-render.min.js"></script>

  <!-- Mermaid.js for architectural diagrams -->
  <script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>

  <!-- Google Fonts: Inter & JetBrains Mono -->
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Fira+Code:wght@400;500;600&family=Inter:wght@300;400;500;600;700;800&display=swap" rel="stylesheet">

  <style>
    /* CSS Paged Media Configuration for Chromium */
    @page {{
      size: A4;
      margin: 22mm 16mm 22mm 16mm;
      @top-left {{
        content: "Designing Data-Intensive Applications Series";
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 7.5pt;
        font-weight: 500;
        color: #94a3b8;
        border-bottom: 0.5pt solid #e2e8f0;
        padding-bottom: 4px;
        width: 100%;
      }}
      @top-right {{
        content: "Database Guide for First-Semester Students";
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 7.5pt;
        font-weight: 600;
        color: #64748b;
        border-bottom: 0.5pt solid #e2e8f0;
        padding-bottom: 4px;
      }}
      @bottom-left {{
        content: "CS 101 — Introduction to Database Systems";
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 7.5pt;
        color: #94a3b8;
        border-top: 0.5pt solid #e2e8f0;
        padding-top: 4px;
      }}
      @bottom-right {{
        content: "Page " counter(page);
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 8pt;
        font-weight: 600;
        color: #334155;
        border-top: 0.5pt solid #e2e8f0;
        padding-top: 4px;
      }}
    }}

    @page:first {{
      @top-left {{ content: none; }}
      @top-right {{ content: none; }}
      @bottom-left {{ content: none; }}
      @bottom-right {{ content: none; }}
      margin: 0;
    }}

    /* Global Typography & Layout */
    * {{
      box-sizing: border-box;
    }}

    body {{
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      font-size: 9pt;
      line-height: 1.55;
      color: #1e293b;
      background: #ffffff;
      margin: 0;
      padding: 0;
      -webkit-print-color-adjust: exact !important;
      print-color-adjust: exact !important;
    }}

    /* Cover Page (Clean Academic Lecture Notes Style) */
    .cover-page {{
      page-break-after: always;
      break-after: page;
      min-height: 100vh;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      padding: 48mm 25mm 28mm 25mm;
      background: #ffffff;
      color: #0f172a;
      position: relative;
      box-sizing: border-box;
    }}

    .cover-kicker {{
      font-size: 9pt;
      font-weight: 600;
      letter-spacing: 0.06em;
      text-transform: uppercase;
      color: #475569;
      margin-bottom: 14px;
    }}

    .cover-title {{
      font-size: 28pt;
      font-weight: 800;
      line-height: 1.15;
      letter-spacing: -0.03em;
      color: #0f172a;
      margin: 0 0 14px 0;
    }}

    .cover-subtitle {{
      font-size: 12.5pt;
      font-weight: 400;
      line-height: 1.5;
      color: #475569;
      margin: 0 0 28px 0;
      max-width: 560px;
    }}

    .cover-rule {{
      border: none;
      border-top: 2px solid #0f172a;
      margin: 0 0 28px 0;
      width: 100%;
    }}

    .cover-abstract {{
      font-size: 9.5pt;
      line-height: 1.65;
      color: #334155;
      max-width: 560px;
      margin: 0 0 28px 0;
    }}

    .cover-meta {{
      font-size: 8.5pt;
      line-height: 1.7;
      color: #475569;
      border-left: 2px solid #cbd5e1;
      padding-left: 14px;
    }}

    .cover-footer {{
      border-top: 1px solid #e2e8f0;
      padding-top: 16px;
      display: flex;
      justify-content: space-between;
      font-size: 8pt;
      color: #64748b;
    }}

    /* Main Content Styling */
    .content-wrapper {{
      padding-top: 10px;
    }}

    h1 {{
      font-size: 16pt;
      font-weight: 800;
      color: #0f172a;
      letter-spacing: -0.025em;
      margin-top: 32px;
      margin-bottom: 14px;
      padding-bottom: 6px;
      border-bottom: 2px solid #0f172a;
      break-after: avoid;
      page-break-after: avoid;
    }}

    h1:first-of-type {{
      margin-top: 0;
    }}

    h2 {{
      font-size: 12.5pt;
      font-weight: 750;
      color: #1e293b;
      letter-spacing: -0.02em;
      margin-top: 24px;
      margin-bottom: 10px;
      padding-bottom: 4px;
      border-bottom: 1px solid #e2e8f0;
      break-after: avoid;
      page-break-after: avoid;
    }}

    h3 {{
      font-size: 10.5pt;
      font-weight: 700;
      color: #334155;
      margin-top: 18px;
      margin-bottom: 8px;
      break-after: avoid;
      page-break-after: avoid;
    }}

    h4 {{
      font-size: 9.5pt;
      font-weight: 650;
      color: #475569;
      margin-top: 14px;
      margin-bottom: 6px;
      break-after: avoid;
    }}

    p {{
      margin: 0 0 10px 0;
      color: #334155;
    }}

    strong {{
      font-weight: 650;
      color: #0f172a;
    }}

    /* Major chapters start on fresh pages */
    .content-wrapper > h1:not(:first-of-type) {{
      break-before: page;
      page-break-before: always;
      margin-top: 0;
      padding-top: 8px;
    }}

    /* Decision tree section gets its own dedicated visual page */
    #34-simple-decision-flowchart {{
      break-before: page;
      page-break-before: always;
      margin-top: 0;
      padding-top: 8px;
    }}

    /* Links */
    a {{
      color: #2563eb;
      text-decoration: none;
      font-weight: 500;
    }}

    /* Tables */
    table {{
      width: 100%;
      border-collapse: collapse;
      margin: 14px 0 18px 0;
      font-size: 7.8pt;
      line-height: 1.4;
      break-inside: avoid;
      page-break-inside: avoid;
      box-shadow: 0 1px 3px rgba(0,0,0,0.02);
    }}

    th, td {{
      border: 0.5pt solid #cbd5e1;
      padding: 6px 8px;
      text-align: left;
      vertical-align: top;
    }}

    th {{
      background-color: #f1f5f9;
      color: #0f172a;
      font-weight: 700;
      border-bottom: 1.5pt solid #334155;
    }}

    tr:nth-child(even) {{
      background-color: #f8fafc;
    }}

    tr:hover {{
      background-color: #f1f5f9;
    }}

    /* Code Blocks (Clean Light Theme) */
    pre {{
      background: #f8fafc;
      border: 1px solid #cbd5e1;
      border-radius: 6px;
      padding: 10px 14px;
      margin: 12px 0 16px 0;
      overflow-x: auto;
      break-inside: avoid;
      page-break-inside: avoid;
    }}

    code {{
      font-family: 'Fira Code', 'JetBrains Mono', Consolas, Monaco, monospace;
      font-size: 8pt;
      line-height: 1.45;
    }}

    pre code {{
      color: #0f172a;
      background: transparent;
      padding: 0;
      border: none;
      display: block;
    }}

    /* Inline Code */
    p code, li code, td code {{
      background-color: #f1f5f9;
      color: #0f172a;
      border: 1px solid #e2e8f0;
      border-radius: 3px;
      padding: 1.5px 4.5px;
      font-size: 8pt;
      font-weight: 500;
    }}

    /* Lists */
    ul, ol {{
      margin: 0 0 12px 0;
      padding-left: 20px;
    }}

    li {{
      margin-bottom: 4px;
      color: #334155;
    }}

    li::marker {{
      color: #6366f1;
    }}

    /* Callouts / GitHub Alerts */
    .callout {{
      border-radius: 6px;
      border-left: 4px solid;
      padding: 10px 14px;
      margin: 14px 0 16px 0;
      break-inside: avoid;
      page-break-inside: avoid;
      font-size: 8.5pt;
    }}

    .callout-header {{
      display: flex;
      align-items: center;
      gap: 6px;
      font-weight: 700;
      font-size: 8pt;
      letter-spacing: 0.05em;
      margin-bottom: 6px;
      text-transform: uppercase;
    }}

    .callout-body p:last-child {{
      margin-bottom: 0;
    }}

    .callout-note {{
      background-color: #f0f9ff;
      border-left-color: #0284c7;
      color: #0369a1;
    }}
    .callout-note .callout-header {{ color: #0284c7; }}

    .callout-tip {{
      background-color: #f0fdf4;
      border-left-color: #16a34a;
      color: #15803d;
    }}
    .callout-tip .callout-header {{ color: #16a34a; }}

    .callout-important {{
      background-color: #faf5ff;
      border-left-color: #7c3aed;
      color: #6d28d9;
    }}
    .callout-important .callout-header {{ color: #7c3aed; }}

    .callout-warning {{
      background-color: #fffbeb;
      border-left-color: #d97706;
      color: #b45309;
    }}
    .callout-warning .callout-header {{ color: #d97706; }}

    /* Mermaid Container */
    .mermaid-container {{
      background: #ffffff;
      border: 1px solid #e2e8f0;
      border-radius: 8px;
      padding: 10px 8px;
      margin: 10px auto;
      display: flex;
      justify-content: center;
      align-items: center;
      break-inside: avoid;
      page-break-inside: avoid;
      box-shadow: 0 1px 3px rgba(0,0,0,0.03);
    }}

    .mermaid {{
      width: 100%;
      text-align: center;
      background: transparent !important;
    }}

    .mermaid svg {{
      max-width: 100% !important;
      max-height: 460px !important;
      height: auto !important;
      width: auto !important;
    }}

    /* Table of contents formatting */
    .toc {{
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      border-radius: 8px;
      padding: 16px 20px;
      margin: 18px 0 24px 0;
      break-inside: avoid;
    }}

    .toc ul {{
      list-style-type: none;
      padding-left: 14px;
      margin-bottom: 0;
    }}

    .toc li {{
      margin-bottom: 3px;
      font-size: 8.5pt;
    }}

    .toc > ul {{
      padding-left: 0;
    }}

    hr {{
      border: none;
      border-top: 1px solid #e2e8f0;
      margin: 22px 0;
    }}
  </style>
</head>
<body>

  <!-- Cover Page -->
  <div class="cover-page">
    <div>
      <div class="cover-kicker">CS 101 &middot; Lecture Notes</div>
      <h1 class="cover-title">How Apps Remember Things:<br>A First Look at Databases</h1>
      <p class="cover-subtitle">
        From saving data in a text file to handling a million users: database types, how to pick one, and how they grow.
      </p>
      <hr class="cover-rule">
      <p class="cover-abstract">
        Every app you use needs a way to remember things after you close it. In this lecture, we follow a single campus app from its first night in a dorm room to a million active users, discovering along the way why engineers invented seven different kinds of databases and how to choose the right one without overthinking it.
      </p>
      <div class="cover-meta">
        <strong>Level:</strong> First-Semester Computer Science (No prior database experience needed)<br>
        <strong>Reading Time:</strong> ~20 minutes
      </div>
    </div>

    <div class="cover-footer">
      <div>Department of Computer Science</div>
      <div>CS 101 Lecture Handout</div>
    </div>
  </div>

  <!-- Body Content -->
  <div class="content-wrapper">
    {html_body}
  </div>

  <!-- Scripts: Mermaid & KaTeX Initialization -->
  <script>
    document.addEventListener("DOMContentLoaded", function() {{
      // Initialize Mermaid
      mermaid.initialize({{
        startOnLoad: true,
        theme: 'default',
        securityLevel: 'loose',
        fontFamily: 'Inter, sans-serif',
        themeVariables: {{
          fontSize: '11px',
          primaryColor: '#e0e7ff',
          primaryTextColor: '#1e1b4b',
          primaryBorderColor: '#6366f1',
          lineColor: '#64748b',
          secondaryColor: '#f1f5f9',
          tertiaryColor: '#ffffff'
        }}
      }});

      // Auto-render KaTeX math
      if (typeof renderMathInElement === 'function') {{
        renderMathInElement(document.body, {{
          delimiters: [
            {{left: "$$", right: "$$", display: true}},
            {{left: "\\\\(", right: "\\\\)", display: false}},
            {{left: "\\\\[", right: "\\\\]", display: true}}
          ],
          ignoredTags: ["script", "noscript", "style", "textarea", "pre", "code"],
          throwOnError: false
        }});
      }}
    }});
  </script>
</body>
</html>
"""
    return full_html

def generate_pdf():
    print(f"[1/4] Reading Markdown: {MD_FILE}")
    with open(MD_FILE, "r", encoding="utf-8") as f:
        raw_md = f.read()

    print("[2/4] Preprocessing Markdown and alerts...")
    preprocessed_md, mermaid_blocks = preprocess_markdown(raw_md)

    print("[3/4] Generating standalone HTML with KaTeX, Mermaid & Paged Media CSS...")
    html_output = build_html(preprocessed_md, mermaid_blocks)
    with open(HTML_FILE, "w", encoding="utf-8") as f:
        f.write(html_output)
    print(f"      HTML created: {HTML_FILE} ({len(html_output):,} bytes)")

    print(f"[4/4] Rendering publication PDF via Headless Chrome: {PDF_FILE}...")
    chrome_cmd = [
        "google-chrome",
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        "--run-all-compositor-stages-before-draw",
        "--virtual-time-budget=9000",
        f"--print-to-pdf={PDF_FILE}",
        HTML_FILE
    ]

    res = subprocess.run(chrome_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if res.returncode != 0:
        print("Error during Chrome PDF execution:", res.stderr)
        sys.exit(1)

    if os.path.exists(PDF_FILE):
        size_kb = os.path.getsize(PDF_FILE) / 1024
        print(f"SUCCESS: Generated PDF at {PDF_FILE} ({size_kb:.1f} KB)")
    else:
        print("ERROR: PDF was not generated.")
        sys.exit(1)

if __name__ == "__main__":
    generate_pdf()
