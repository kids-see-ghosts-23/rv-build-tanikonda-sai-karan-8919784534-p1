"""P1 Failed delivery triage — one-page web app (Python standard library only).

Run:  python3 app.py
Open: http://localhost:8000

Reads p1_delivery_attempts.csv from this repo folder (see triage.CSV_PATH),
decides the next action per ASSUMPTIONS.md, and shows only shipments that
are not delivered yet, with a filter by hub (latest attempt's hub).
"""
import html
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from triage import ESCALATE, RETRY, RETURN, triage_all


def _history_text(decision):
    parts = []
    for a in decision["history"]:
        parts.append(
            f"{a['attempted_at']} {a['outcome']}@{a['hub'] or '?'}"
        )
    return " · ".join(parts)


def render_page(hub_filter=""):
    decisions, summary = triage_all()
    rows = [d for d in decisions if d["decision"] != "Delivered — no action"]
    if hub_filter:
        rows = [d for d in rows if d["hub"] == hub_filter]

    hub_options = ['<option value="">All hubs</option>']
    for hub in summary["hubs"]:
        selected = " selected" if hub == hub_filter else ""
        hub_options.append(
            f'<option value="{html.escape(hub, quote=True)}"{selected}>{html.escape(hub)}</option>'
        )

    body_rows = []
    for d in rows:
        flags = "<br>".join(html.escape(f) for f in d["flags"]) or "—"
        body_rows.append(
            "<tr>"
            f"<td><strong>{html.escape(d['shipment_id'])}</strong><br>"
            f'<span class="hist">{html.escape(_history_text(d))}</span></td>'
            f"<td>{html.escape(d['hub'])}</td>"
            f"<td>{d['attempts']}</td>"
            f"<td>{html.escape(d['latest_outcome'])}<br>"
            f'<span class="hist">{html.escape(d["latest_attempted_at"])}</span></td>'
            f"<td>{html.escape(d['payment_mode'])} / {html.escape(str(d['cod_amount']))}</td>"
            f'<td><span class="decision">{html.escape(d["decision"])}</span></td>'
            f"<td>{html.escape(d['reason'])}</td>"
            f'<td class="flags">{flags}</td>'
            "</tr>"
        )
    if not body_rows:
        body_rows.append('<tr><td colspan="8">No shipments for this hub filter.</td></tr>')

    counts = (
        f"{summary['shipments']} shipments in file · "
        f"{summary['triage']} need a next action · "
        f"{summary['delivered']} already delivered (excluded) · "
        f"{RETRY}: {summary[RETRY]} · {RETURN}: {summary[RETURN]} · {ESCALATE}: {summary[ESCALATE]}"
    )
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>P1 Failed delivery triage</title>
<style>
  body {{ font-family: system-ui, sans-serif; margin: 2rem; color: #1a1a1a; }}
  table {{ border-collapse: collapse; width: 100%; font-size: 0.9rem; }}
  th, td {{ border: 1px solid #ccc; padding: 0.45rem 0.6rem; text-align: left; vertical-align: top; }}
  th {{ background: #f0f0f0; }}
  .decision {{ font-weight: 700; }}
  .hist {{ color: #555; font-size: 0.78rem; }}
  .flags {{ color: #8a5a00; font-size: 0.82rem; }}
  form {{ margin: 1rem 0; }}
</style></head><body>
<h1>Failed delivery triage</h1>
<p>{html.escape(counts)}</p>
<form method="get" action="/">
  <label>Hub: <select name="hub" onchange="this.form.submit()">{"".join(hub_options)}</select></label>
  <button type="submit">Filter</button>
</form>
<p>Showing {len(rows)} shipment(s) that are not delivered yet.
Decisions follow <code>ASSUMPTIONS.md</code>; hub = latest attempt's hub.</p>
<table>
<tr><th>Shipment</th><th>Hub (latest)</th><th>Attempts</th><th>Latest outcome</th>
<th>Payment / COD</th><th>Next action</th><th>Reason</th><th>Flags</th></tr>
{"".join(body_rows)}
</table>
</body></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path not in ("/", ""):
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"Not found")
            return
        hub = parse_qs(parsed.query).get("hub", [""])[0]
        page = render_page(hub).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(page)))
        self.end_headers()
        self.wfile.write(page)

    def log_message(self, *args):
        pass


def main():
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Serving P1 triage at http://localhost:{port}  (Ctrl+C to stop)")
    server.serve_forever()


if __name__ == "__main__":
    main()
