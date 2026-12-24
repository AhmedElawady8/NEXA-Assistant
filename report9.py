"""Build the standalone, offline comparison from the archived test runs."""
import json
from pathlib import Path
from html import escape


def read(name):
    return json.loads(Path("v9-" + name + ".json").read_text("utf8"))


def cards(groups, labels):
    out = []
    for rows in zip(*groups, strict=True):
        q = rows[0].get("question") or rows[0]["q"]
        assert all((r.get("question") or r.get("q")) == q for r in rows)
        cells = []
        for label, row in zip(labels, rows, strict=True):
            ok = row.get("passed")
            route = row.get("route") or row.get("copy_source") or (
                "clarify" if row.get("status") == "clarify" else "model")
            tag = {"clarify":"طلب توضيح","model":"مباشر","edited":"تحرير","editorial":"احتياطي"}.get(route, route)
            verdict = "" if ok is None else ("✓" if ok else "✗")
            seconds = row.get("elapsed", row.get("seconds"))
            fail = " · ".join(k for k,v in row.get("checks",{}).items() if not v)
            cells.append(f'<section><b>{label} {verdict}</b><p dir="auto">{escape(row["answer"] or "لم تكتمل الإجابة")}</p><small>{tag} · {seconds} ث {escape(fail)}</small></section>')
        out.append(f'<article><h3 dir="auto">{escape(q)}</h3><div>{"".join(cells)}</div></article>')
    return "".join(out)


labels = ["Qwen3 1.7B", "Qwen3 4B Instruct", "Qwen3.5 4B"]
raw = [read(k)["rows"] for k in ("small9","instruct9","q359")]
app = [read("context-"+k)+read("extra-"+k) for k in ("small9","instruct9","final9")]
html = """<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>NEXA · تجربة النماذج المحلية</title>
<style>
*{box-sizing:border-box}body{background:#f4f5fc;color:#171b40;font:17px/1.7 'Segoe UI',sans-serif;margin:auto;max-width:1160px;padding:4%}
header{background:#121633;color:white;padding:5%;border-radius:22px}strong{color:#56e7ca}h1{line-height:1.3;margin:12px 0}div{display:flex;gap:12px}section,article{padding:16px;border-radius:15px;overflow-wrap:anywhere}article{background:white;margin:14px 0}section{flex:1;min-width:0;background:#f1f3fb}section:last-child{background:#ddfaf3}small{color:#414d71}input,select{font:inherit;padding:9px;border:1px solid #adb7d5;border-radius:10px;max-width:100%;margin:4px 0}h3{margin:0 0 14px}table{width:100%;text-align:right;border-collapse:collapse}td,th{padding:10px;border-bottom:1px solid #bdc6df}aside{overflow:auto}nav{position:sticky;top:0;background:#f4f5fc;padding:6px 0}
@media(max-width:720px){div{display:block}section{margin-top:8px}h1{font-size:26px}nav{position:static}td,th{padding:5px;font-size:14px}}
</style><header><strong>NEXA &nbsp; / &nbsp; 09 &nbsp; · &nbsp; GTX 1650 4 GB</strong>
<h1>إيه اللي اتغيّر لما بدّلنا النموذج؟</h1>
نجح Qwen3.5 في ٢٩ من ٢٩ فحص داخل التطبيق بفارق حالة واحدة عن النموذج الخفيف. من الـ٢٩، سبع إجابات مباشرة وسبع محررة و١٥ بصياغة احتياطية. دي نتيجة فحص شروط محددة، مش تقييم لجودة المصري.</header>
<aside><table><tr><th>النموذج</th><th>خام</th><th>بالمراجعة</th><th>احتياطي</th><th>وسيط التطبيق بالثواني</th><th>ذروة البطاقة MiB</th></tr>
<tr><td>Qwen3 1.7B</td><td>4/14</td><td>28/29</td><td>18</td><td>0.98</td><td>1443</td></tr>
<tr><td>Qwen3 4B Instruct 2507</td><td>2/14</td><td>28/29</td><td>13</td><td>2.33</td><td>2897</td></tr>
<tr><td>Qwen3.5 4B</td><td>4/14</td><td>29/29</td><td>15</td><td>2.49</td><td>3044</td></tr></table></aside>
<p>من غير الصياغة الاحتياطية، وصلنا لـ٤ مسودات و٦ طلبات توضيح من ١٠. راجع المعنى بنفسك، خصوصًا مين بيكلم مين وأي ادعاءات. علامة ✓ تخص الشروط الآلية فقط. الحالات متداخلة بين المجموعات.</p>
<nav><select aria-label="مجموعة التجربة"><option>داخل التطبيق · ٢٩</option><option>أول محاولة خام · ١٤</option><option>بدون احتياطي · ١٠</option></select>
<input type="search" placeholder="ابحث في الأسئلة والردود" aria-label="بحث"> <output></output></nav>"""
for group, names in [(app,labels),(raw,labels),([read("strict9")],labels[-1:])]:
    html += "<main>" + cards(group,names) + "</main>"
html += """<script>
const sel=document.querySelector('select'), q=document.querySelector('input');
function render(){let n=0;document.querySelectorAll('main').forEach((m,i)=>{
m.hidden=i!==sel.selectedIndex;if(m.hidden)return;
m.querySelectorAll('article').forEach(a=>{a.hidden=!a.textContent.toLowerCase().includes(q.value.trim().toLowerCase());if(!a.hidden)n++})});
document.querySelector('output').textContent='عدد النتائج '+n}
q.oninput=sel.onchange=render;render()</script></html>"""
Path("Report-09.html").write_text(html,"utf8")
