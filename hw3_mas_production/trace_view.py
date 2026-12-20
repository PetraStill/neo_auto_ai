"""Generate a local timeline from the SDK export."""
import json
from pathlib import Path
from html import escape
root=Path(__file__).parent/"runs"
data=json.loads((root/"langsmith_traces.json").read_text())
total=data["seconds"]
out=f"""<!doctype html><meta charset="utf-8"><style>
body{{background:#f4f6fb;color:#142942;font:17px system-ui;margin:45px}}
main{{background:white;border-radius:20px;padding:32px}}
section{{display:grid;grid-template-columns:230px 1fr 120px 110px;align-items:center;height:42px;border-bottom:1px solid #e8ebee}}
i{{display:block;background:#007965;min-width:2px;height:16px;border-radius:3px}}
b{{color:#007965}}small{{color:#53637a}}a{{color:#265aa0}}
</style><main><b>TRAVEL MAS　 /　 Локальний перегляд експорту LangSmith</b>
<h2>ETIAS → бюджет Парижа　 ·　 {total:.3f} с　 ·　 {data['tokens']} токенів</h2>
<a href="{escape(data['url'])}">{escape(data['id'])}</a>
<section><strong>LangGraph</strong><small>Порядок виконання · тривалість без пауз між вузлами</small><small>Секунди</small><small>Токени</small></section>"""
start=0
for n in data["nodes"]:
    sec=n["seconds"]
    out+=f"""<section><span>　↳ {escape(n['name'])}</span><div><i style="margin-left:{100*start/total}%;width:{100*sec/total}%"></i></div><span>{sec:.4f}</span><span>{n['tokens']}</span></section>"""
    start+=sec
(root/"trace.html").write_text(out+"</main>")
