"""Build a self-contained HTML demo that works from a file:// URL."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
data = {
    "results": json.loads((ROOT / "output" / "results.json").read_text(encoding="utf-8")),
    "inbox": json.loads((ROOT / "client-inbox.json").read_text(encoding="utf-8")),
}
embedded = "<script>window.INBOX_DATA=" + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + ";</script>"
page = page.replace("</head>", embedded + "\n</head>")
(ROOT / "web" / "demo.html").write_text(page, encoding="utf-8")
print("Built web/demo.html — open it directly in a browser.")
