import argparse
import json
import os
import re
import subprocess
import urllib.parse
from pathlib import Path


def is_relative_to(path: Path, parent: Path) -> bool:
  try:
    path.relative_to(parent)
    return True
  except ValueError:
    return False


def find_wkhtmltopdf(explicit_path: str | None) -> str:
    if explicit_path:
        path = Path(explicit_path)
        if path.exists():
            return str(path)
        raise FileNotFoundError(f"wkhtmltopdf not found: {explicit_path}")

    from shutil import which

    found = which("wkhtmltopdf")
    if found:
        return found

    raise FileNotFoundError(
        "wkhtmltopdf not found in PATH. Install it or pass --wkhtmltopdf-path."
    )


def parse_mcp_json(mcp_json_path: Path) -> dict:
    raw = mcp_json_path.read_text(encoding="utf-8-sig")
    data = json.loads(raw)

    if "result" in data and isinstance(data["result"], str):
        payload = json.loads(data["result"])
    else:
        payload = data

    metadata = payload.get("metadata", {})
    content = metadata.get("content", {})
    value = content.get("value", "")

    if not value:
        raise ValueError("MCP JSON has no metadata.content.value")

    return {
      "page_id": str(metadata.get("id", "")),
        "title": metadata.get("title", "Confluence Export"),
        "page_url": metadata.get("url", ""),
        "content_html": value,
        "content_format": content.get("format", ""),
    }


def load_confluence_env_from_mcp_config(mcp_config_path: Path) -> tuple[str, str]:
    raw = mcp_config_path.read_text(encoding="utf-8-sig")
    data = json.loads(raw)

    servers = data.get("servers", {})
    confluence_server = servers.get("atlassian-confluence", {})
    env = confluence_server.get("env", {})

    confluence_url = (env.get("CONFLUENCE_URL") or "").strip()
    confluence_token = (env.get("CONFLUENCE_PERSONAL_TOKEN") or "").strip()

    if not confluence_url or not confluence_token:
      raise ValueError(
        "Missing CONFLUENCE_URL or CONFLUENCE_PERSONAL_TOKEN in mcp config."
      )

    return confluence_url.rstrip("/"), confluence_token


def resolve_default_mcp_config_path() -> Path:
    env_path = (os.environ.get("MCP_CONFIG") or "").strip()
    if env_path:
      return Path(env_path).expanduser()

    home = Path.home()
    candidates = [
      home / "Library" / "Application Support" / "Code" / "User" / "mcp.json",
      home / "AppData" / "Roaming" / "Code" / "User" / "mcp.json",
      home / ".config" / "Code" / "User" / "mcp.json",
    ]
    for candidate in candidates:
      if candidate.exists():
        return candidate

    return Path("mcp.json")


def infer_confluence_url_from_page_url(page_url: str) -> str:
    if not page_url:
      return ""
    parsed = urllib.parse.urlparse(page_url)
    if not parsed.scheme or not parsed.netloc:
      return ""
    return f"{parsed.scheme}://{parsed.netloc}"


def convert_storage_images_to_img_tags(
    body_html: str,
    confluence_url: str,
    page_id: str,
  ) -> tuple[str, int]:
    if not body_html or not confluence_url or not page_id:
      return body_html, 0

    replaced_count = 0

    def replace_image(match: re.Match[str]) -> str:
      nonlocal replaced_count
      full = match.group(0)
      inner = match.group(1)

      filename_match = re.search(r'ri:attachment[^>]*ri:filename="([^"]+)"', inner, flags=re.I)
      url_match = re.search(r'ri:url[^>]*ri:value="([^"]+)"', inner, flags=re.I)

      src = ""
      if filename_match:
        filename = filename_match.group(1)
        encoded_filename = urllib.parse.quote(filename)
        src = f"{confluence_url.rstrip('/')}/download/attachments/{page_id}/{encoded_filename}?api=v2"
      elif url_match:
        src = url_match.group(1)

      if not src:
        return full

      height_match = re.search(r'ac:height="([^"]+)"', full, flags=re.I)
      width_match = re.search(r'ac:width="([^"]+)"', full, flags=re.I)

      attrs = [f'src="{src}"']
      if height_match:
        attrs.append(f'height="{height_match.group(1)}"')
      if width_match:
        attrs.append(f'width="{width_match.group(1)}"')

      replaced_count += 1
      return f"<img {' '.join(attrs)} />"

    converted = re.sub(
      r"<ac:image\b[^>]*>(.*?)</ac:image>",
      replace_image,
      body_html,
      flags=re.I | re.S,
    )
    return converted, replaced_count


def normalize_css_for_wkhtml(css_text: str) -> str:
    return re.sub(
        r"var\(\s*--[^,\)]+\s*,\s*([^\)]+)\)",
        lambda m: m.group(1).strip(),
        css_text,
    )


def slugify(text: str) -> str:
    safe = re.sub(r"[^a-zA-Z0-9._-]+", "_", text.strip())
    return safe.strip("_") or "confluence_page"


def build_output_html(title: str, body_html: str, css_chunks: list[str]) -> str:
    body_html = normalize_css_for_wkhtml(body_html)
    combined_css = "\n\n".join(css_chunks)

    return f'''<!doctype html>
<html>
<head>
  <meta charset="utf-8" />
  <meta http-equiv="Content-Type" content="text/html; charset=utf-8" />
  <title>{title}</title>
  <style>{combined_css}</style>
  <style>
    @page {{ size: A4; margin: 10mm; }}
    html, body {{
      font-family: Arial, Helvetica, sans-serif !important;
      color: #172B4D !important;
      -webkit-print-color-adjust: exact !important;
      print-color-adjust: exact !important;
      font-size: 14px;
    }}
    body {{ margin: 0 !important; line-height: 1.45 !important; }}
    .wiki-content {{ max-width: 1040px; margin: 0 auto; }}
    h1, h2, h3, h4 {{ color: #172B4D !important; font-weight: 700 !important; margin-top: 20px !important; margin-bottom: 8px !important; line-height: 1.25; }}
    h1 {{ font-size: 36px; }}
    h2 {{ font-size: 28px; }}
    h3 {{ font-size: 22px; }}
    h4 {{ font-size: 18px; }}
    p {{ margin: 6px 0 !important; }}
    img {{ max-width: 100% !important; }}
    ul, ol {{ margin: 8px 0 8px 22px; }}
    table {{ border-collapse: collapse !important; margin: 8px 0 14px; width: auto; max-width: 100%; }}
    td, th {{ border: 1px solid #C1C7D0 !important; padding: 6px 8px !important; vertical-align: top; text-align: left; }}
    .confluenceTable td, .confluenceTable th {{ border: 1px solid #C1C7D0 !important; padding: 6px 8px !important; }}
    .highlight-grey {{ background: #F4F5F7 !important; }}
    a {{ color: #0052CC !important; text-decoration: underline !important; }}

    ac\\:structured-macro,
    ac\\:parameter,
    ac\\:rich-text-body,
    ac\\:link,
    ac\\:plain-text-link-body,
    ri\\:user,
    ri\\:page,
    ri\\:attachment,
    ri\\:url {{
      display: none !important;
      visibility: hidden !important;
    }}

    .confluence-embedded-manual-size img[height] {{
      width: auto !important;
      max-width: none !important;
      object-fit: contain !important;
    }}
    .confluence-embedded-manual-size img[width] {{
      height: auto !important;
      object-fit: contain !important;
    }}
  </style>
  <script>
  (function() {{
    function fixImageSize() {{
      var imgs = document.querySelectorAll('.confluence-embedded-manual-size img');
      for (var i = 0; i < imgs.length; i++) {{
        var img = imgs[i];
        var h = img.getAttribute('height');
        var w = img.getAttribute('width');
        if (h && !w) {{
          img.style.setProperty('height', h + 'px', 'important');
          img.style.setProperty('width', 'auto', 'important');
          img.style.setProperty('max-width', 'none', 'important');
        }} else if (w && !h) {{
          img.style.setProperty('width', w + 'px', 'important');
          img.style.setProperty('height', 'auto', 'important');
        }} else if (w && h) {{
          img.style.setProperty('width', w + 'px', 'important');
          img.style.setProperty('height', h + 'px', 'important');
        }}
      }}
    }}
    if (document.readyState === 'loading') {{
      document.addEventListener('DOMContentLoaded', fixImageSize);
    }} else {{
      fixImageSize();
    }}
  }})();
  </script>
</head>
<body>
  <div class="wiki-content">{body_html}</div>
</body>
</html>
'''


def render_pdf(
  wkhtmltopdf: str,
  html_path: Path,
  pdf_path: Path,
  custom_headers: dict[str, str] | None = None,
) -> None:
  command = [
    wkhtmltopdf,
    "--encoding",
    "utf-8",
    "--print-media-type",
    "--dpi",
    "144",
    "--zoom",
    "1.05",
    "--page-size",
    "A4",
    "--margin-top",
    "10mm",
    "--margin-bottom",
    "10mm",
    "--margin-left",
    "10mm",
    "--margin-right",
    "10mm",
    "--javascript-delay",
    "2500",
    "--enable-local-file-access",
  ]

  if custom_headers:
    command.append("--custom-header-propagation")
    for header_name, header_value in custom_headers.items():
      command.extend(["--custom-header", header_name, header_value])

  command.extend([str(html_path), str(pdf_path)])
  subprocess.run(command, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Convert Confluence MCP page JSON to styled HTML and PDF."
    )
    parser.add_argument("--mcp-json", required=True, help="Path to JSON result from Confluence MCP get_page.")
    parser.add_argument("--title", default="", help="Override output title/filename prefix.")
    parser.add_argument("--output-dir", required=True, help="User-specified output directory for HTML/PDF.")
    parser.add_argument("--html-only", action="store_true", help="Generate HTML only, skip PDF rendering.")
    parser.add_argument("--wkhtmltopdf-path", default="", help="Custom wkhtmltopdf executable path.")
    parser.add_argument(
        "--mcp-config",
        default="",
        help="Optional path to VS Code mcp.json for resolving Confluence auth headers.",
    )

    args = parser.parse_args()
    output_dir = Path(args.output_dir).expanduser().resolve()
    skill_root = Path(__file__).resolve().parent.parent
    if is_relative_to(output_dir, skill_root):
      raise ValueError(
        "output-dir cannot be inside current skill folder. Please provide a user-specified external directory."
      )
    output_dir.mkdir(parents=True, exist_ok=True)

    confluence_url = ""
    confluence_token = ""

    page = parse_mcp_json(Path(args.mcp_json))

    inferred_url = infer_confluence_url_from_page_url(page.get("page_url", ""))
    if inferred_url:
      confluence_url = inferred_url

    mcp_config_path = Path(args.mcp_config).expanduser() if args.mcp_config else resolve_default_mcp_config_path()
    try:
      cfg_url, cfg_token = load_confluence_env_from_mcp_config(mcp_config_path)
      if not confluence_url or confluence_url.rstrip("/") == cfg_url.rstrip("/"):
        confluence_url = cfg_url
        confluence_token = cfg_token
    except Exception:
      pass

    title = args.title.strip() or page["title"]
    body_html = page["content_html"]
    page_id = str(page.get("page_id", "")).strip()

    converted_html, converted_storage_image_count = convert_storage_images_to_img_tags(
      body_html,
      confluence_url,
      page_id,
    )
    body_html = converted_html

    if page["content_format"] and page["content_format"].lower() != "storage":
        print(
            "Warning: MCP content format is not 'storage'. "
            "Use convert_to_markdown=false in MCP get_page for best HTML fidelity."
        )

    css_chunks: list[str] = []
    image_count = len(re.findall(r"<img[^>]+src=[\"']([^\"']+)[\"']", body_html, flags=re.I))

    final_html = build_output_html(title, body_html, css_chunks)

    stem = slugify(title)
    html_path = output_dir / f"{stem}.html"
    pdf_path = output_dir / f"{stem}.pdf"

    html_path.write_text(final_html, encoding="utf-8", newline="\n")

    if not args.html_only:
        wkhtmltopdf = find_wkhtmltopdf(args.wkhtmltopdf_path or None)
        custom_headers = None
        if confluence_token:
            custom_headers = {"Authorization": f"Bearer {confluence_token}"}
        render_pdf(wkhtmltopdf, html_path, pdf_path, custom_headers=custom_headers)

    print(f"HTML: {html_path}")
    if not args.html_only:
        print(f"PDF:  {pdf_path}")
    print("Confluence source: MCP JSON input")
    print(f"Inlined CSS files: {len(css_chunks)}")
    print(f"Converted storage images: {converted_storage_image_count}")
    print(f"Images referenced in content: {image_count}")


if __name__ == "__main__":
    main()
