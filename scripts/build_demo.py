"""Rebuild the standalone classroom walkthrough from the submitted queries and exports."""
import csv
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
from presentation_content import INTRO, SAMPLE, STEPS

escape = html.escape



def output_table(rows):
    def display(key, value):
        if key == "top_suppliers" and value != "[]":
            return "<br>".join(f"{escape(p['name'])} ({p['passes']})" for p in json.loads(value))
        return escape(value)

    headers = "".join(f"<th scope='col'>{escape(k.replace('_', ' '))}</th>" for k in rows[0])
    body = "".join("<tr>" + "".join(f"<td>{display(k, v)}</td>" for k, v in row.items()) + "</tr>" for row in rows)
    return f"<div class='table-scroll' tabindex='0'><table><thead><tr>{headers}</tr></thead><tbody>{body}</tbody></table></div>"


def model_pages(event):
    fields = {key: event[key] for key in ("index", "minute", "second", "type", "player", "location")}
    fields["pass"] = {key: event["pass"][key] for key in ("recipient", "end_location")}
    raw = "{\n" + ",\n".join(f'  "{key}": {json.dumps(value, ensure_ascii=False)}' for key, value in fields.items()) + "\n}"
    before = page("Before import · StatsBomb JSON", "One entry in the match log",
                  "<p>At 45:46, Nashville’s Jacob Shaffelburg played the ball to Hany Mukhtar.</p>"
                  f"<pre><code>{escape(raw)}</code></pre><p class='note'>Selected fields from event 1886. "
                  "The outer player field names the passer. The pass object identifies the recipient and endpoint.</p>")
    after = page("After import · Neo4j", "The same pass connects two players",
                 "<div class='model-flow'><strong><small>Player</small>Jacob Shaffelburg</strong>"
                 "<b>PASSED_TO →</b><strong><small>Player</small>Hany Mukhtar</strong></div>"
                 "<p>One completed pass creates one arrow. This arrow stores event index <b>1886</b>, "
                 "match <b>3877072</b>, time <b>45:46</b>, possession <b>82</b>, and the start and end coordinates.</p>"
                 "<h2>How players and teams connect to the match</h2>"
                 "<pre>(Player) ──APPEARED_IN──→ (Match)\n(Team)   ──PLAYED_IN────→ (Match)</pre>"
                 "<p>Both players appeared in the Miami–Nashville match. To find everyone who supplied Mukhtar, "
                 "follow the incoming PASSED_TO arrows for that match.</p>")
    return [before, after]


def pitch_map(rows, events):
    options, paths = [], []
    for i, row in enumerate(rows):
        event = events[int(row["event_index"])]
        x, y = event["location"]
        ex, ey = json.loads(row["end_location"])
        options.append(f"<option value='{i}'>{row['minute']}:{int(row['second']):02d} · {escape(row['supplier'])}</option>")
        paths.append(f"<g class='pass' data-pass='{i}'><line x1='{x}' y1='{y}' x2='{ex}' y2='{ey}' marker-end='url(#tip)'/><circle cx='{x}' cy='{y}' r='0.9'/></g>")
    return f"""<figure><label>Pass to Mukhtar <select id='pass'><option value='all'>All six passes</option>{''.join(options)}</select></label>
    <svg viewBox='-2 -2 124 84' role='img' aria-label='Passes to Mukhtar on a pitch, attacking left to right'>
    <defs><marker id='tip' viewBox='0 0 5 5' refX='4' refY='2.5' markerWidth='4' markerHeight='4' orient='auto'><path fill='#ffe383' d='M0 0L5 2.5L0 5Z'/></marker></defs>
    <rect width='120' height='80' fill='#175541'/><rect x='80' width='40' height='80' fill='#36664c'/>
    <g stroke='#d3eadc' stroke-width='.55' fill='none'><rect width='120' height='80'/><path d='M60 0v80 M0 18h18v44H0 M120 18h-18v44h18'/><circle cx='60' cy='40' r='10'/></g>
    {''.join(paths)}</svg><figcaption>Arrows end at Mukhtar’s receiving location. Nashville attacks to the right.</figcaption></figure>"""


def page(label, title, content):
    return f"<section hidden><p class='eyebrow'>{label}</p><h1>{escape(title)}</h1>{content}</section>"


def build():
    pages = [page("DS 5760 · Cheng Ding", "Neo4j with soccer",
                  f"<p class='lead'>{escape(INTRO)}</p>"
                  f"<div class='note'>{escape(SAMPLE)}</div>"
                  "<h2>Why Neo4j?</h2><p>A directed edge records who passed to whom. Following two edges lets us trace a possession through the teammate in the middle.</p>"
                  "<pre>(passer)-[:PASSED_TO]→(recipient)</pre>")]
    events = {e["index"]: e for e in json.loads((ROOT / "data/raw/events/3877072.json").read_text())}
    pages.extend(model_pages(events[1886]))
    for n, (kind, title, guide, name, finding) in enumerate(STEPS, 1):
        source, = (ROOT / "cypher").glob(f"{n:02}_*.cypher")
        with (ROOT / "results" / f"{name}.csv").open(newline="") as f:
            rows = list(csv.DictReader(f))
        label = f"{'Nashville' if n <= 4 else 'Inter Miami'} · Question {n} of 7 · {kind}"
        pages.append(page(label, title, f"<p>{escape(guide)}</p><h2>Cypher</h2><pre><code>{escape(source.read_text().strip())}</code></pre>"))
        table = output_table(rows)
        if n == 3:
            table = "<div class='split'>" + table + pitch_map(rows, events) + "</div>"
        pages.append(page(label, title, f"<p class='lead'>{escape(finding)}</p><h2>Neo4j output <small>{len(rows)} rows · saved result</small></h2>{table}"))
    pages.append(page("Wrap-up", "What counts as a passing connection?",
                      "<h2>Event order matters</h2><p>Two players can exchange passes several times in one possession. Matching the next attempt identifies the actual two-pass move.</p>"
                      "<h2>Lineups change the comparison</h2><p>A pair gets a zero if both players appeared and never connected. If either player sat out, that game drops out of the pair’s average. Only one sample match features Nashville.</p>"
                      "<a href='http://localhost:8501/explorer' target='_blank' rel='noopener'>Explore the live match, team and half filters ↗</a>"))
    template = (ROOT / "scripts/demo_template.html").read_text()
    (ROOT / "in-class-demo.html").write_text(template.replace("<!--PAGES-->", "\n".join(pages)))


if __name__ == "__main__":
    build()
