#!/usr/bin/env python3
"""Build the single course page (index.html) from every module README.

Usage:  python3 build_course_page.py <repo_root> [output.html]

Needs one package: markdown-it-py (pip install markdown-it-py).
Every module-*/README.md is parsed with a real Markdown parser and written into
its own <div id="module-N">; capstone/README.md, if present, follows as
<div id="capstone">. Nothing is summarised or typed by hand: change a
README, run this again, and the page matches it.
"""
import html
import re
import sys
from pathlib import Path

from markdown_it import MarkdownIt
from markdown_it.token import Token

TITLE = "Multimodal Data Analysis with Claude — Complete Course"

CSS = """
        :root {
            --bg-primary: #ffffff;
            --bg-secondary: #f5f5f5;
            --text-primary: #1a1a1a;
            --text-secondary: #555555;
            --border-color: #ddd;
            --code-bg: #f8f8f8;
            --accent: #0066cc;
            --success: #28a745;
        }
        @media (prefers-color-scheme: dark) {
            :root {
                --bg-primary: #1a1a1a;
                --bg-secondary: #2d2d2d;
                --text-primary: #e0e0e0;
                --text-secondary: #a0a0a0;
                --border-color: #444;
                --code-bg: #1e1e1e;
                --accent: #4fa3ff;
            }
        }
        * {margin: 0; padding: 0; box-sizing: border-box;}
        body {font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.7; color: var(--text-primary); background: var(--bg-primary);}
        .container {display: flex; max-width: 1600px; margin: 0 auto; min-height: 100vh;}
        nav {width: 260px; background: var(--bg-secondary); padding: 30px 20px; position: sticky; top: 0; height: 100vh; overflow-y: auto; border-right: 1px solid var(--border-color);}
        nav h2 {font-size: 14px; font-weight: 600; margin-bottom: 20px; text-transform: uppercase;}
        nav ul {list-style: none;}
        nav li {margin-bottom: 6px;}
        nav a {color: var(--accent); text-decoration: none; font-size: 13px; padding: 6px 10px; display: block; border-radius: 3px; transition: all 0.2s;}
        nav a:hover {background: var(--border-color);}
        nav a.active {background: var(--accent); color: white;}
        main {flex: 1; padding: 40px 50px; max-width: 1200px;}
        h1 {font-size: 2.2em; margin: 40px 0 20px; color: var(--text-primary);}
        h1:first-child {margin-top: 0;}
        h2 {font-size: 1.6em; margin: 35px 0 15px; color: var(--text-primary); border-bottom: 1px solid var(--border-color); padding-bottom: 8px;}
        h3 {font-size: 1.2em; margin: 25px 0 12px; color: var(--text-primary);}
        p {margin-bottom: 12px; color: var(--text-secondary);}
        ul, ol {margin: 15px 0 15px 25px;}
        li {margin-bottom: 6px;}
        code {background: var(--code-bg); padding: 2px 5px; border-radius: 3px; font-family: 'Monaco', monospace; font-size: 0.9em;}
        .code-block-wrapper {margin: 18px 0; position: relative;}
        button {background: var(--accent); color: white; border: none; padding: 6px 14px; border-radius: 3px 3px 0 0; cursor: pointer; font-size: 11px; font-weight: 600;}
        button:hover {opacity: 0.9;}
        pre {background: var(--code-bg); border: 1px solid var(--border-color); border-radius: 0 0 3px 3px; padding: 15px; overflow-x: auto; margin-bottom: 18px; border-top: none;}
        pre code {background: none; padding: 0; color: var(--text-primary); font-size: 12px; line-height: 1.5;}
        .intro-box {background: var(--bg-secondary); padding: 25px; border-left: 4px solid var(--accent); margin: 20px 0; border-radius: 3px;}
        a {color: var(--accent);}
        a:hover {text-decoration: underline;}
        hr {border: none; border-top: 1px solid var(--border-color); margin: 35px 0;}
        h4 {font-size: 1.05em; margin: 20px 0 10px; color: var(--text-primary);}
        .module-links {font-size: 0.95em;}
        .table-wrap {overflow-x: auto; margin: 18px 0;}
        table {border-collapse: collapse; width: 100%; font-size: 0.95em;}
        th, td {border: 1px solid var(--border-color); padding: 8px 12px; text-align: left; vertical-align: top; color: var(--text-secondary);}
        th {background: var(--bg-secondary); color: var(--text-primary);}
        blockquote {border-left: 4px solid var(--accent); background: var(--bg-secondary); padding: 12px 18px; margin: 18px 0; border-radius: 3px;}
        blockquote p:last-child {margin-bottom: 0;}
        details {margin: 18px 0;}
        summary {cursor: pointer; color: var(--accent); font-weight: 600; margin-bottom: 8px;}
        li > .code-block-wrapper, li > p {margin-top: 10px;}
        li {color: var(--text-secondary);}
        .checkbox {cursor: pointer; user-select: none; padding: 2px 6px; border-radius: 3px; transition: background 0.2s; list-style: none;}
        .checkbox:hover {background: var(--code-bg);}
        .checkbox.checked {color: var(--success);}
        @media (max-width: 900px) {.container {display: block;} nav {width: auto; height: auto; position: static; border-right: none; border-bottom: 1px solid var(--border-color);} main {padding: 25px 18px;}}
"""

NAV_INTRO = """<div class="container">
    <nav>
        <h2>Course Modules</h2>
        <ul>
            <li><a href="#intro" class="nav-link active">Introduction</a></li>
            <li><a href="#module-0" class="nav-link">Module 0</a></li>
            <li><a href="#module-1" class="nav-link">Module 1</a></li>
            <li><a href="#module-2" class="nav-link">Module 2</a></li>
            <li><a href="#module-3" class="nav-link">Module 3</a></li>
            <li><a href="#module-4" class="nav-link">Module 4</a></li>
            <li><a href="#module-5" class="nav-link">Module 5</a></li>
            <li><a href="#module-6" class="nav-link">Module 6</a></li>
            <li><a href="#module-7" class="nav-link">Module 7</a></li>
            <li><a href="#module-8" class="nav-link">Module 8</a></li>
            <li><a href="#module-9" class="nav-link">Module 9</a></li>
            <li><a href="#module-10" class="nav-link">Module 10</a></li>
        </ul>
    </nav>
    
    <main>
        <div id="intro" class="module">
            <h1>Multimodal Data Analysis with Claude</h1>
            <div class="intro-box">
                <p><strong>An 11-module, self-paced course</strong> on analyzing text, images, PDFs, audio, tabular files and logs with Claude, using a local MongoDB as the workbench.</p>
                <p><strong>Duration:</strong> About 8 weeks at 1–2 hours a day, plus a capstone.</p>
            </div>
            <h2>Get Started</h2>
            <p>Start with <strong>Module 0</strong> below. Each module builds on the previous one. You'll need:</p>
            <ul>
                <li>Docker (all development in containers)</li>
                <li>GitHub account (to fork this repo)</li>
                <li>Anthropic API key with $10–20 credit</li>
                <li>Comfort with command line and Python basics</li>
            </ul>
        </div>

        <hr>
"""

TAIL = r"""</main>
</div>

<script>
function copyCode(btn) {
    const code = btn.nextElementSibling.textContent;
    navigator.clipboard.writeText(code).then(() => {
        const orig = btn.textContent;
        btn.textContent = 'Copied!';
        setTimeout(() => btn.textContent = orig, 2000);
    });
}

// Simple navigation
document.querySelectorAll('nav a').forEach(link => {
    link.addEventListener('click', (e) => {
        e.preventDefault();
        document.querySelectorAll('nav a').forEach(a => a.classList.remove('active'));
        link.classList.add('active');
        const id = link.getAttribute('href');
        window.location.hash = id;
    });
});

// Set active on load
const hash = window.location.hash || '#intro';
const activeLink = document.querySelector(`nav a[href="${hash}"]`);
if (activeLink) activeLink.classList.add('active');
</script>



<script>
// "Done when" items ([ ] ...) are clickable, and the ticks are remembered in this browser.
document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.module').forEach(function (mod) {
        var n = 0;
        mod.querySelectorAll('li').forEach(function (li) {
            var first = li.firstChild;
            if (!first || first.nodeType !== 3 || !/^\s*\[\s*\]/.test(first.nodeValue)) return;
            var key = 'course-check:' + mod.id + ':' + (n++);
            li.classList.add('checkbox');
            function show(on) {
                first.nodeValue = first.nodeValue.replace(/^\s*\[[^\]]*\]/, on ? '[✓]' : '[ ]');
                li.classList.toggle('checked', on);
            }
            var saved = false;
            try { saved = localStorage.getItem(key) === 'true'; } catch (e) {}
            show(saved);
            li.addEventListener('click', function (e) {
                if (e.target.closest('a')) return;
                var on = !li.classList.contains('checked');
                show(on);
                try { localStorage.setItem(key, on); } catch (e) {}
            });
        });
    });
});
</script>
</body>
</html>
"""


HAS_CAPSTONE = False


def slug(text):
    """GitHub-style heading anchor."""
    text = text.strip().lower().replace("`", "")
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def module_number(path):
    m = re.search(r"module-(\d+)", path)
    return int(m.group(1)) if m else None


def map_href(href, n):
    """Turn a README link into a link that works inside the page. Returns (href, kind)."""
    if href.startswith("#"):
        return f"#m{n}-{href[1:]}", "page"
    if re.match(r"https?://", href):
        if "github.com" in href and "githubusercontent" not in href:
            return href, "github"          # shown as text plus the address, not as a link
        return href, "external"
    target, _, anchor = href.partition("#")
    m = module_number(target)
    if m is not None and target.endswith("README.md"):
        return (f"#m{m}-{anchor}" if anchor else f"#module-{m}"), "page"
    if target.endswith("capstone/README.md") and HAS_CAPSTONE:
        return (f"#mc-{anchor}" if anchor else "#capstone"), "page"
    if target.endswith("README.md") and "capstone" not in target:
        return "#intro", "page"            # the syllabus link
    return href, "repo-file"               # a file in the repo that is not part of this page


def fix_links(tokens, n):
    for tok in tokens:
        if tok.type != "inline" or not tok.children:
            continue
        out, pending = [], None
        for child in tok.children:
            if child.type == "link_open":
                href, kind = map_href(child.attrGet("href") or "", n)
                if kind in ("github", "repo-file"):
                    pending = (href, kind)
                    out.append(Token("html_inline", "", 0, content="<span>"))
                    continue
                child.attrSet("href", href)
                if kind == "external":
                    child.attrSet("target", "_blank")
                    child.attrSet("rel", "noopener")
            elif child.type == "link_close" and pending:
                href, kind = pending
                pending = None
                shown = re.sub(r"^https?://", "", href) if kind == "github" else href.replace("../", "")
                out.append(Token("html_inline", "", 0, content=f"</span> (<code>{html.escape(shown)}</code>)"))
                continue
            out.append(child)
        tok.children = out


def add_heading_ids(tokens, n):
    seen = {}
    for i, tok in enumerate(tokens):
        if tok.type == "heading_open":
            base = f"m{n}-{slug(tokens[i + 1].content)}"
            seen[base] = seen.get(base, 0) + 1
            tok.attrSet("id", base if seen[base] == 1 else f"{base}-{seen[base] - 1}")
            tok.attrSet("data-md", tokens[i + 1].content)     # the heading exactly as written in the README


def render_code(tokens, idx, options, env):
    code = html.escape(tokens[idx].content.rstrip("\n"), quote=False)
    return ('<div class="code-block-wrapper">\n<button onclick="copyCode(this)">Copy</button>\n'
            f"<pre><code>{code}</code></pre>\n</div>\n")


def build_module(readme, n, md):
    """n is the module number, or "c" for the capstone page."""
    tokens = md.parse(readme.read_text(encoding="utf-8"))
    fix_links(tokens, n)
    add_heading_ids(tokens, n)
    body = md.renderer.render(tokens, md.options, {})
    body = body.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")
    div_id = "capstone" if n == "c" else f"module-{n}"
    return f'<div id="{div_id}" class="module">\n{body}</div>\n'


def main():
    root = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else root / "index.html"
    md = MarkdownIt("commonmark", {"html": True, "breaks": True}).enable("table")
    md.renderer.rules["fence"] = render_code
    md.renderer.rules["code_block"] = render_code
    readmes = sorted(root.glob("module-*/README.md"), key=lambda p: module_number(str(p)))
    capstone = root / "capstone" / "README.md"
    global HAS_CAPSTONE
    HAS_CAPSTONE = capstone.exists()
    nav_intro = NAV_INTRO
    if HAS_CAPSTONE:
        last = '<li><a href="#module-10" class="nav-link">Module 10</a></li>'
        assert last in nav_intro
        nav_intro = nav_intro.replace(last, last + '\n            <li><a href="#capstone" class="nav-link">Capstone</a></li>')
    parts = [f'<!DOCTYPE html>\n<html lang="en">\n<head>\n    <meta charset="UTF-8">\n'
             f'    <meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
             f"    <title>{TITLE}</title>\n    <style>{CSS}    </style>\n</head>\n<body>\n", nav_intro, "\n"]
    for readme in readmes:
        parts.append("\n<hr>\n")
        parts.append(build_module(readme, module_number(str(readme)), md))
    if HAS_CAPSTONE:
        parts.append("\n<hr>\n")
        parts.append(build_module(capstone, "c", md))
    parts.append("\n    " + TAIL)
    out.write_text("".join(parts), encoding="utf-8")
    print(f"wrote {out}: {len(readmes)} modules{' + capstone' if HAS_CAPSTONE else ''}, {out.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
