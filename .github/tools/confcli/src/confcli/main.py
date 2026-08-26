#!/usr/bin/env python3
"""confcli - A lightweight CLI for Confluence Server REST API.

Replaces MCP Atlassian Confluence tools with zero-context-cost CLI commands.
Designed for self-hosted Confluence Server (not Atlassian Cloud).

Usage:
    confcli get <page_id> [--raw] [--expand FIELDS]
    confcli search "<CQL>" [--space SPACE] [--limit N] [--raw]
    confcli create --space KEY --title TITLE [--parent ID] [--file BODY.md | --body TEXT]
    confcli update <page_id> [--file BODY.md | --body TEXT] [--comment MSG]
    confcli children <page_id> [--raw]
    confcli attach <page_id> FILE [FILE ...] [--raw]
    confcli attachments <page_id> [--raw]

Environment:
    CONFLUENCE_URL              Base URL (e.g., https://confluence.example.com)
    CONFLUENCE_PERSONAL_TOKEN   Bearer token for authentication
"""

import argparse
import json
import os
import re
import sys
from html import unescape
from pathlib import Path


def _configure_stdio() -> None:
    """Use UTF-8 output with replacement to avoid Windows codec crashes."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            # Some stream wrappers do not support reconfigure; ignore safely.
            pass


def _find_env_file() -> "Path | None":
    """Find .env by walking up from this file's directory."""
    current = Path(__file__).resolve().parent
    for _ in range(6):
        candidate = current / ".env"
        if candidate.exists():
            return candidate
        current = current.parent
    return None


def _load_env():
    """Load .env file from repo root if python-dotenv is available."""
    env_file = _find_env_file()
    if env_file is None:
        return
    try:
        from dotenv import load_dotenv

        load_dotenv(env_file)
    except ImportError:
        # Manual .env parsing as fallback, including simple ${VAR} expansion.
        pending: dict[str, str] = {}

        def _read_env_lines(path: Path) -> list[str]:
            """Read .env with pragmatic encoding fallbacks for Windows."""
            raw = path.read_bytes()
            for enc in ("utf-8-sig", "utf-16", "utf-16-le", "utf-16-be", "cp1252"):
                try:
                    return raw.decode(enc).splitlines()
                except UnicodeDecodeError:
                    continue
            return raw.decode("latin-1", errors="replace").splitlines()

        for line in _read_env_lines(env_file):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                pending[key.strip()] = value.strip()

        pattern = re.compile(r"\$\{([^}]+)\}")

        def resolve(raw_value: str) -> str:
            def replace(match):
                var_name = match.group(1)
                if var_name in os.environ:
                    return os.environ[var_name]
                if var_name in pending and pending[var_name] != raw_value:
                    return resolve(pending[var_name])
                return match.group(0)

            previous = raw_value
            current = pattern.sub(replace, raw_value)
            while current != previous:
                previous = current
                current = pattern.sub(replace, current)
            return current

        for key, raw_value in pending.items():
            os.environ.setdefault(key, resolve(raw_value))


def _get_config():
    """Get Confluence URL and token from environment."""
    url = os.environ.get("CONFLUENCE_URL", "").rstrip("/")
    token = os.environ.get("CONFLUENCE_PERSONAL_TOKEN", "")
    if not url:
        print("Error: CONFLUENCE_URL not set", file=sys.stderr)
        sys.exit(1)
    if not token:
        print("Error: CONFLUENCE_PERSONAL_TOKEN not set", file=sys.stderr)
        sys.exit(1)
    return url, token


def _request(method, url, token, json_data=None, params=None):
    """Make an HTTP request to Confluence REST API."""
    import requests

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    try:
        resp = requests.request(
            method, url, headers=headers, json=json_data, params=params, timeout=30
        )
        resp.raise_for_status()
        return resp.json() if resp.text else {}
    except requests.exceptions.HTTPError as e:
        status = e.response.status_code if e.response is not None else "unknown"
        body = ""
        if e.response is not None:
            try:
                body = json.dumps(e.response.json(), indent=2)
            except Exception:
                body = e.response.text[:500]
        print(f"Error: HTTP {status}\n{body}", file=sys.stderr)
        sys.exit(1)
    except requests.exceptions.RequestException as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


def _storage_to_text(html):
    """Convert Confluence storage format (XHTML) to readable plain text.

    This is a lightweight converter -- not a full HTML parser. Handles the
    most common Confluence elements: paragraphs, headings, lists, tables,
    links, code blocks, and macros.
    """
    if not html:
        return ""

    text = html

    # Structured macros: extract body content, label with macro name
    text = re.sub(
        r'<ac:structured-macro[^>]*ac:name="([^"]*)"[^>]*>.*?'
        r"<ac:rich-text-body>(.*?)</ac:rich-text-body>.*?</ac:structured-macro>",
        r"[\1]\n\2\n[/\1]",
        text,
        flags=re.DOTALL,
    )
    # Remove remaining macros without body
    text = re.sub(
        r"<ac:structured-macro[^>]*>.*?</ac:structured-macro>",
        "",
        text,
        flags=re.DOTALL,
    )
    text = re.sub(r"<ac:[^>]*/>", "", text)
    text = re.sub(r"<ac:[^>]*>.*?</ac:[^>]*>", "", text, flags=re.DOTALL)
    text = re.sub(r"<ri:[^>]*/>", "", text)
    text = re.sub(r"<ri:[^>]*>.*?</ri:[^>]*>", "", text, flags=re.DOTALL)

    # Headings
    for i in range(1, 7):
        prefix = "#" * i
        text = re.sub(
            rf"<h{i}[^>]*>(.*?)</h{i}>", rf"\n{prefix} \1\n", text, flags=re.DOTALL
        )

    # Line breaks
    text = re.sub(r"<br\s*/?>", "\n", text)

    # Paragraphs
    text = re.sub(r"<p[^>]*>(.*?)</p>", r"\1\n", text, flags=re.DOTALL)

    # List items
    text = re.sub(r"<li[^>]*>(.*?)</li>", r"  - \1\n", text, flags=re.DOTALL)
    text = re.sub(r"</?[uo]l[^>]*>", "\n", text)

    # Tables: basic row/cell handling
    text = re.sub(r"<th[^>]*>(.*?)</th>", r"| \1 ", text, flags=re.DOTALL)
    text = re.sub(r"<td[^>]*>(.*?)</td>", r"| \1 ", text, flags=re.DOTALL)
    text = re.sub(r"<tr[^>]*>", "", text)
    text = re.sub(r"</tr>", "|\n", text)
    text = re.sub(r"</?table[^>]*>", "\n", text)
    text = re.sub(r"</?thead[^>]*>", "", text)
    text = re.sub(r"</?tbody[^>]*>", "", text)

    # Links
    text = re.sub(
        r'<a[^>]*href="([^"]*)"[^>]*>(.*?)</a>', r"\2 (\1)", text, flags=re.DOTALL
    )

    # Bold/italic/code
    text = re.sub(r"<strong[^>]*>(.*?)</strong>", r"**\1**", text, flags=re.DOTALL)
    text = re.sub(r"<em[^>]*>(.*?)</em>", r"*\1*", text, flags=re.DOTALL)
    text = re.sub(r"<code[^>]*>(.*?)</code>", r"`\1`", text, flags=re.DOTALL)
    text = re.sub(r"<pre[^>]*>(.*?)</pre>", r"\n```\n\1\n```\n", text, flags=re.DOTALL)

    # Strip remaining HTML tags
    text = re.sub(r"<[^>]+>", "", text)

    # Unescape HTML entities
    text = unescape(text)

    # Clean up excessive whitespace
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = text.strip()

    return text


def _format_page_summary(page):
    """Format a page object into a readable summary line."""
    page_id = page.get("id", "?")
    title = page.get("title", "Untitled")
    space = page.get("space", {}).get("key", "?")
    version = page.get("version", {}).get("number", "?")
    links = page.get("_links", {})
    base = links.get("base", "")
    webui = links.get("webui", "")
    url = f"{base}{webui}" if base and webui else ""
    return page_id, title, space, version, url


def cmd_get(args):
    """Get a Confluence page by ID."""
    base_url, token = _get_config()
    expand = args.expand or "body.storage,version,space,ancestors,_links"
    url = f"{base_url}/rest/api/content/{args.page_id}?expand={expand}"
    data = _request("GET", url, token)

    if args.raw:
        print(json.dumps(data, indent=2))
        return

    page_id, title, space, version, page_url = _format_page_summary(data)
    print(f"Page:    {title}")
    print(f"ID:      {page_id}")
    print(f"Space:   {space}")
    print(f"Version: {version}")
    if page_url:
        print(f"URL:     {page_url}")

    # Ancestors
    ancestors = data.get("ancestors", [])
    if ancestors:
        path = " > ".join(a.get("title", "?") for a in ancestors)
        print(f"Path:    {path}")

    # Body
    body_storage = data.get("body", {}).get("storage", {}).get("value", "")
    if body_storage:
        print(f"\n--- Content ({len(body_storage)} chars) ---\n")
        print(_storage_to_text(body_storage))


def cmd_search(args):
    """Search Confluence pages using CQL."""
    base_url, token = _get_config()
    cql = args.cql
    if args.space and "space" not in cql.lower():
        cql = f'space = "{args.space}" AND ({cql})'

    params = {
        "cql": cql,
        "limit": args.limit,
        "expand": "version,space,_links",
    }
    url = f"{base_url}/rest/api/content/search"
    data = _request("GET", url, token, params=params)

    if args.raw:
        print(json.dumps(data, indent=2))
        return

    results = data.get("results", [])
    total = data.get("totalSize", data.get("size", len(results)))
    print(f"Found {total} result(s) (showing {len(results)}):\n")

    for page in results:
        page_id, title, space, version, page_url = _format_page_summary(page)
        print(f"  {page_id:>12}  [{space}]  {title}")
        if page_url:
            print(f"               {page_url}")


def _read_body(args):
    """Read body content from --file or --body flag."""
    if args.file:
        path = Path(args.file)
        if not path.exists():
            print(f"Error: File not found: {args.file}", file=sys.stderr)
            sys.exit(1)
        return path.read_text(encoding="utf-8")
    elif args.body:
        return args.body
    else:
        # Read from stdin if available
        if not sys.stdin.isatty():
            return sys.stdin.read()
        print("Error: Provide content via --file, --body, or stdin", file=sys.stderr)
        sys.exit(1)


def _heading_slug(text):
    """Generate a URL-friendly slug from heading text.

    Mirrors GitHub-flavoured markdown anchor generation: lowercase, strip
    inline markdown/HTML, collapse non-alphanumeric runs to hyphens.
    """
    # Strip inline markdown markers (bold, italic, code, links)
    slug = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    slug = re.sub(r"__(.+?)__", r"\1", slug)
    slug = re.sub(r"\*(.+?)\*", r"\1", slug)
    slug = re.sub(r"_(.+?)_", r"\1", slug)
    slug = re.sub(r"`([^`]+)`", r"\1", slug)
    slug = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", slug)
    # Lowercase and replace non-alphanum (except hyphens) with hyphens
    slug = slug.lower()
    slug = re.sub(r"[^\w-]+", "-", slug)
    slug = slug.strip("-")
    return slug


def _markdown_to_storage(md_text):
    """Convert markdown to Confluence storage format (XHTML).

    Handles the subset of markdown commonly used in skills:
    headings, paragraphs, bold, italic, code, lists, links, tables, and
    horizontal rules. Falls back to wrapping plain text in <p> tags for
    anything unrecognised.
    """
    lines = md_text.split("\n")
    out = []
    in_code_block = False
    in_list = False
    in_table = False
    table_has_header = False

    for line in lines:
        # Code blocks
        if line.strip().startswith("```"):
            if in_code_block:
                out.append("</ac:plain-text-body></ac:structured-macro>")
                in_code_block = False
            else:
                lang = line.strip()[3:].strip() or "plain"
                out.append(
                    f'<ac:structured-macro ac:name="code">'
                    f'<ac:parameter ac:name="language">{lang}</ac:parameter>'
                    f"<ac:plain-text-body><![CDATA["
                )
                in_code_block = True
            continue

        if in_code_block:
            out.append(line)
            continue

        stripped = line.strip()

        # Empty line: close list if open
        if not stripped:
            if in_list:
                out.append("</ul>")
                in_list = False
            if in_table:
                out.append("</tbody></table>")
                in_table = False
                table_has_header = False
            continue

        # Horizontal rule
        if re.match(r"^-{3,}$|^\*{3,}$|^_{3,}$", stripped):
            out.append("<hr/>")
            continue

        # Headings — emit a Confluence anchor macro before each heading
        # so that intra-page #fragment links resolve correctly.
        heading_match = re.match(r"^(#{1,6})\s+(.*)", stripped)
        if heading_match:
            level = len(heading_match.group(1))
            raw_text = heading_match.group(2)
            text = _inline_md(raw_text)
            slug = _heading_slug(raw_text)
            anchor = (
                f'<ac:structured-macro ac:name="anchor">'
                f'<ac:parameter ac:name="">{slug}</ac:parameter>'
                f"</ac:structured-macro>"
            )
            out.append(f"{anchor}\n<h{level}>{text}</h{level}>")
            continue

        # Unordered list
        list_match = re.match(r"^[-*+]\s+(.*)", stripped)
        if list_match:
            if not in_list:
                out.append("<ul>")
                in_list = True
            text = _inline_md(list_match.group(1))
            out.append(f"<li>{text}</li>")
            continue

        # Table row
        if stripped.startswith("|") and stripped.endswith("|"):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            # Separator row (---|---)
            if all(re.match(r"^:?-+:?$", c) for c in cells):
                table_has_header = True
                continue
            tag = "th" if not in_table else "td"
            if not in_table:
                out.append("<table><tbody>")
                in_table = True
                tag = "th"
            row = "".join(f"<{tag}>{_inline_md(c)}</{tag}>" for c in cells)
            out.append(f"<tr>{row}</tr>")
            continue

        # Close list if we hit a non-list line
        if in_list:
            out.append("</ul>")
            in_list = False
        if in_table:
            out.append("</tbody></table>")
            in_table = False
            table_has_header = False

        # Regular paragraph
        out.append(f"<p>{_inline_md(stripped)}</p>")

    # Close any open blocks
    if in_list:
        out.append("</ul>")
    if in_table:
        out.append("</tbody></table>")
    if in_code_block:
        out.append("]]></ac:plain-text-body></ac:structured-macro>")

    return "\n".join(out)


def _inline_md(text):
    """Convert inline markdown (bold, italic, code, links) to HTML."""
    # Protect backslash-escaped underscores (\_) before any processing
    _UNDER_PH = "\x00UNDER\x00"
    text = text.replace(r"\_", _UNDER_PH)

    # Escape bare HTML entities BEFORE applying markdown transforms.
    # This prevents characters like < and > from being misinterpreted as
    # XHTML tags by Confluence (e.g. "<1%" would break the parser).
    # We use placeholders so the HTML tags we generate below stay intact.
    _AMP_PH = "\x00AMP\x00"
    _LT_PH = "\x00LT\x00"
    _GT_PH = "\x00GT\x00"
    text = text.replace("&", _AMP_PH)
    text = text.replace("<", _LT_PH)
    text = text.replace(">", _GT_PH)

    # Code (must be first to avoid interfering with other patterns)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    # Bold
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"__(.+?)__", r"<strong>\1</strong>", text)
    # Italic
    text = re.sub(r"\*(.+?)\*", r"<em>\1</em>", text)
    # Italic underscore: only match at word boundaries so identifiers
    # identifiers with underscores are NOT converted to italic
    text = re.sub(r"(?<!\w)_(.+?)_(?!\w)", r"<em>\1</em>", text)

    # Links — convert anchor (#fragment) links to Confluence ac:link macro;
    # external links stay as plain <a href="...">.
    def _replace_link(m):
        link_text = m.group(1)
        url = m.group(2)
        if url.startswith("#"):
            anchor_name = url[1:]
            return (
                f'<ac:link ac:anchor="{anchor_name}">'
                f"<ac:plain-text-link-body><![CDATA[{link_text}]]>"
                f"</ac:plain-text-link-body></ac:link>"
            )
        return f'<a href="{url}">{link_text}</a>'

    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", _replace_link, text)
    # Restore escaped underscores
    text = text.replace(_UNDER_PH, "_")

    # Now replace placeholders with proper HTML entities
    text = text.replace(_AMP_PH, "&amp;")
    text = text.replace(_LT_PH, "&lt;")
    text = text.replace(_GT_PH, "&gt;")
    return text


def cmd_create(args):
    """Create a new Confluence page."""
    base_url, token = _get_config()
    body_text = _read_body(args)
    storage_body = _markdown_to_storage(body_text)

    payload = {
        "type": "page",
        "title": args.title,
        "space": {"key": args.space},
        "body": {
            "storage": {
                "value": storage_body,
                "representation": "storage",
            }
        },
    }

    if args.parent:
        payload["ancestors"] = [{"id": str(args.parent)}]

    url = f"{base_url}/rest/api/content"
    data = _request("POST", url, token, json_data=payload)

    if args.raw:
        print(json.dumps(data, indent=2))
        return

    page_id = data.get("id", "?")
    title = data.get("title", "?")
    links = data.get("_links", {})
    base = links.get("base", base_url)
    webui = links.get("webui", "")
    page_url = f"{base}{webui}"

    print(f"Created: {title}")
    print(f"ID:      {page_id}")
    print(f"URL:     {page_url}")


def cmd_update(args):
    """Update an existing Confluence page."""
    base_url, token = _get_config()

    # First, get current version
    current_url = f"{base_url}/rest/api/content/{args.page_id}?expand=version,space"
    current = _request("GET", current_url, token)

    current_version = current.get("version", {}).get("number", 0)
    current_title = current.get("title", "Untitled")
    title = args.title or current_title

    body_text = _read_body(args)
    storage_body = _markdown_to_storage(body_text)

    payload = {
        "type": "page",
        "title": title,
        "version": {
            "number": current_version + 1,
        },
        "body": {
            "storage": {
                "value": storage_body,
                "representation": "storage",
            }
        },
    }

    if args.comment:
        payload["version"]["message"] = args.comment

    url = f"{base_url}/rest/api/content/{args.page_id}"
    data = _request("PUT", url, token, json_data=payload)

    if args.raw:
        print(json.dumps(data, indent=2))
        return

    page_id = data.get("id", "?")
    new_version = data.get("version", {}).get("number", "?")
    links = data.get("_links", {})
    base = links.get("base", base_url)
    webui = links.get("webui", "")
    page_url = f"{base}{webui}"

    print(f"Updated: {title}")
    print(f"ID:      {page_id}")
    print(f"Version: {current_version} -> {new_version}")
    print(f"URL:     {page_url}")


def cmd_children(args):
    """List child pages of a given page."""
    base_url, token = _get_config()
    url = f"{base_url}/rest/api/content/{args.page_id}/child/page"
    params = {"expand": "version,space,_links", "limit": 50}
    data = _request("GET", url, token, params=params)

    if args.raw:
        print(json.dumps(data, indent=2))
        return

    results = data.get("results", [])
    print(f"Children of page {args.page_id} ({len(results)} pages):\n")

    for page in results:
        page_id, title, space, version, page_url = _format_page_summary(page)
        print(f"  {page_id:>12}  {title}")


def cmd_attach(args):
    """Add one or more file attachments to a page."""
    import requests

    base_url, token = _get_config()
    url = f"{base_url}/rest/api/content/{args.page_id}/child/attachment"
    headers = {
        "Authorization": f"Bearer {token}",
        "X-Atlassian-Token": "nocheck",
    }

    results = []
    for filepath in args.files:
        p = Path(filepath)
        if not p.exists():
            print(f"Error: file not found: {filepath}", file=sys.stderr)
            sys.exit(1)
        with open(p, "rb") as f:
            try:
                resp = requests.post(
                    url,
                    headers=headers,
                    files={"file": (p.name, f)},
                    timeout=60,
                )
                resp.raise_for_status()
                data = resp.json()
                att = data.get("results", [data])[0] if "results" in data else data
                att_id = att.get("id", "?")
                att_title = att.get("title", p.name)
                results.append({"id": att_id, "title": att_title})
                if not args.raw:
                    print(f"Attached: {att_title} (id: {att_id})")
            except requests.exceptions.HTTPError as e:
                status = e.response.status_code if e.response is not None else "unknown"
                body = ""
                if e.response is not None:
                    try:
                        body = json.dumps(e.response.json(), indent=2)
                    except Exception:
                        body = e.response.text[:500]
                print(
                    f"Error attaching {p.name}: HTTP {status}\n{body}", file=sys.stderr
                )
                sys.exit(1)
            except requests.exceptions.RequestException as e:
                print(f"Error attaching {p.name}: {e}", file=sys.stderr)
                sys.exit(1)

    if args.raw:
        print(json.dumps(results, indent=2))


def cmd_attachments(args):
    """List attachments on a page."""
    base_url, token = _get_config()
    url = f"{base_url}/rest/api/content/{args.page_id}/child/attachment"
    params = {"limit": 50}
    data = _request("GET", url, token, params=params)

    if args.raw:
        print(json.dumps(data, indent=2))
        return

    results = data.get("results", [])
    print(f"Attachments on page {args.page_id} ({len(results)} files):\n")
    for att in results:
        att_id = att.get("id", "?")
        title = att.get("title", "?")
        size = att.get("extensions", {}).get("fileSize", 0)
        media = att.get("metadata", {}).get("mediaType", "?")
        print(f"  {att_id:>12}  {title}  ({size} bytes, {media})")


def main():
    _configure_stdio()

    parser = argparse.ArgumentParser(
        prog="confcli",
        description="Lightweight CLI for Confluence Server REST API",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # get
    get_parser = subparsers.add_parser("get", help="Get a page by ID")
    get_parser.add_argument("page_id", help="Confluence page ID")
    get_parser.add_argument("--raw", action="store_true", help="Output raw JSON")
    get_parser.add_argument(
        "--expand",
        help="Comma-separated expand fields (default: body.storage,version,space,ancestors,_links)",
    )

    # search
    search_parser = subparsers.add_parser("search", help="Search pages via CQL")
    search_parser.add_argument("cql", help="CQL query string")
    search_parser.add_argument("--space", help="Limit search to space key")
    search_parser.add_argument(
        "--limit", type=int, default=25, help="Max results (default: 25)"
    )
    search_parser.add_argument("--raw", action="store_true", help="Output raw JSON")

    # create
    create_parser = subparsers.add_parser("create", help="Create a new page")
    create_parser.add_argument("--space", required=True, help="Space key")
    create_parser.add_argument("--title", required=True, help="Page title")
    create_parser.add_argument("--parent", help="Parent page ID")
    create_parser.add_argument("--file", help="Read body from markdown file")
    create_parser.add_argument("--body", help="Body content as string")
    create_parser.add_argument("--raw", action="store_true", help="Output raw JSON")

    # update
    update_parser = subparsers.add_parser("update", help="Update an existing page")
    update_parser.add_argument("page_id", help="Page ID to update")
    update_parser.add_argument("--title", help="New title (default: keep current)")
    update_parser.add_argument("--file", help="Read body from markdown file")
    update_parser.add_argument("--body", help="Body content as string")
    update_parser.add_argument("--comment", help="Version comment")
    update_parser.add_argument("--raw", action="store_true", help="Output raw JSON")

    # children
    children_parser = subparsers.add_parser("children", help="List child pages")
    children_parser.add_argument("page_id", help="Parent page ID")
    children_parser.add_argument("--raw", action="store_true", help="Output raw JSON")

    # attach
    attach_parser = subparsers.add_parser(
        "attach", help="Add file attachments to a page"
    )
    attach_parser.add_argument("page_id", help="Page ID to attach files to")
    attach_parser.add_argument("files", nargs="+", help="File path(s) to upload")
    attach_parser.add_argument("--raw", action="store_true", help="Output raw JSON")

    # attachments (list)
    attachments_parser = subparsers.add_parser(
        "attachments", help="List attachments on a page"
    )
    attachments_parser.add_argument("page_id", help="Page ID")
    attachments_parser.add_argument(
        "--raw", action="store_true", help="Output raw JSON"
    )

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    _load_env()

    commands = {
        "get": cmd_get,
        "search": cmd_search,
        "create": cmd_create,
        "update": cmd_update,
        "children": cmd_children,
        "attach": cmd_attach,
        "attachments": cmd_attachments,
    }
    commands[args.command](args)


if __name__ == "__main__":
    main()
