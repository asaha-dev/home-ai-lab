"""Local benchmark dashboard. Standard library only."""
import csv
import html
import statistics
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path.home() / "home-ai-data" / "benchmarks"


def page():
    groups = defaultdict(list)
    for path in sorted(ROOT.glob("routing-*.csv")):
        with path.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                groups[(path.name, row["model"])].append(row)
    rows = []
    for (run, model), data in reversed(list(groups.items())):
        accuracy = 100 * statistics.mean(r["correct"].lower() == "true" for r in data)
        warm = [r for r in data if r["cold"].lower() != "true"]
        latency = statistics.median(float(r["wall_ms"]) for r in warm) if warm else 0
        speed = statistics.median(float(r["tokens_per_second"]) for r in data)
        cold = next((float(r["wall_ms"]) for r in data if r["cold"].lower() == "true"), 0)
        memory = max((int(r["memory_bytes"] or 0) for r in data), default=0)
        vram = max((int(r["vram_bytes"] or 0) for r in data), default=0)
        gpu = f"{100*vram/memory:.0f}%" if memory else "Unknown"
        provider = "LM Studio" if model.startswith("LM Studio / ") else "Ollama"
        display_model = model.removeprefix("LM Studio / ")
        rows.append(f"<tr><td>{provider}</td><td>{html.escape(display_model)}<small>{html.escape(run)}</small></td>"
                    f"<td>{len(data)}</td><td><progress max='100' value='{accuracy}'></progress> {accuracy:.0f}%</td>"
                    f"<td>{latency:.0f}</td><td>{format(cold, '.0f') if cold else '—'}</td><td>{format(speed, '.1f') if speed else '—'}</td>"
                    f"<td>{format(memory/2**30, '.2f') if memory else '—'}</td><td>{gpu}</td></tr>")
        categories = defaultdict(list)
        for r in data:
            categories[r["expected"]].append(r["correct"].lower() == "true")
        detail = " · ".join(f"{html.escape(k)}: {sum(v)}/{len(v)}" for k,v in categories.items())
        rows.append(f"<tr class='detail'><td colspan='9'>{detail}</td></tr>")
    body = "".join(rows) or "<tr><td colspan='9'>No completed benchmark runs yet.</td></tr>"
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="15"><title>Home AI Lab</title>
<style>
*{{box-sizing:border-box}}body{{font:15px system-ui,sans-serif;background:#f4f6f8;color:#182638;margin:0}}
main{{max-width:1200px;margin:48px auto;padding:0 24px}}h1{{font-size:32px;font-weight:600;margin-bottom:4px}}
p,small{{color:#586779}}small{{display:block;font-size:11px;margin-top:6px}}
.panel{{background:white;border:1px solid #dce2e8;border-radius:12px;padding:20px;overflow:auto}}
table{{border-collapse:collapse;width:100%;white-space:nowrap}}th,td{{text-align:left;padding:14px;border-bottom:1px solid #e4e9ee}}
th{{font-size:12px;color:#586779}}progress{{width:70px;accent-color:#287d83}}.detail td{{font-size:12px;color:#586779;padding-top:4px}}
.badge{{font-size:12px;color:#287d83}}a{{color:#287d83}}
</style></head><body><main><div class="badge">LOCAL ONLY / BENCHMARKS</div><h1>Home AI Lab</h1>
<p>Model routing evaluation · Refreshes every 15 seconds · Completed CSV runs only</p>
<section class="panel"><h2>Routing performance</h2><table><thead><tr>
<th>Provider</th><th>Model / run</th><th>Tests</th><th>Accuracy</th><th>Warm median (ms)</th><th>Cold (ms)</th>
<th>Tokens/s</th><th>Memory (GiB)</th><th>GPU allocation</th></tr></thead><tbody>{body}</tbody></table></section>
<p>Cold means first request after unloading. Warm median excludes that request. GPU allocation is reported by Ollama, not measured utilization. Partial runs may cover fewer categories. No data leaves this server.</p>
</main></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return
        data = page().encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    print("Dashboard: http://127.0.0.1:8765", flush=True)
    HTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
