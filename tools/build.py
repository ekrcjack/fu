"""Render the static site from data/*.json.

usage: python tools/build.py
Outputs index.html, ddj/*.html, yj/*.html at the repo root (served by GitHub Pages).
"""
import json, html, pathlib

REPO = pathlib.Path(__file__).resolve().parent.parent
DATA = REPO / 'data'
NUM = '零一二三四五六七八九'
SITE = '傅佩榮講道德經・易經'


def cn(n):
    if n < 10:
        return NUM[n]
    if n < 20:
        return '十' + (NUM[n % 10] if n % 10 else '')
    return NUM[n // 10] + '十' + (NUM[n % 10] if n % 10 else '')


def esc(s):
    return html.escape(s or '')


def lines(text, cls=''):
    return ''.join(f'<p{cls}>{esc(l)}</p>' for l in (text or '').split('\n') if l.strip())


def load(prefix):
    items = []
    for f in sorted(DATA.glob(f'{prefix}_*.json')):
        items += json.loads(f.read_text('utf-8'))
    return items


def page(title, body, depth=0, crumbs=()):
    up = '../' * depth
    nav = ''.join(f'<a href="{up}{h}">{esc(t)}</a><span>›</span>' for t, h in crumbs)
    return f'''<!doctype html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Serif+TC:wght@400;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{up}assets/style.css">
<script>try{{var t=localStorage.getItem('theme');if(t)document.documentElement.dataset.theme=t}}catch(e){{}}</script>
</head><body>
<header class="top"><div class="wrap">
<a class="brand" href="{up}index.html">{SITE}</a>
<nav class="crumbs">{nav}</nav>
<button class="theme" type="button" aria-label="切換深淺色" onclick="toggleTheme()">◐</button>
</div></header>
<main class="wrap">{body}</main>
<footer class="wrap foot">原文為通行本；白話譯文為 AI 撰寫，僅供參考；講稿由 PDF 以 OCR 轉出並轉為正體，可能有少量錯字。講稿著作權屬原作者。</footer>
<script src="{up}assets/site.js"></script>
</body></html>'''


def lecture_block(lec, open_=False):
    tag = f'<span class="tag">{esc(lec["tag"])}</span>' if lec.get('tag') else ''
    paras = ''.join(f'<p>{esc(p)}</p>' for p in lec['paras'])
    return (f'<details class="lecture" id="l{esc(lec["id"])}"{" open" if open_ else ""}>'
            f'<summary>{tag}{esc(lec["title"])}</summary><div class="transcript">{paras}</div></details>')


def transcripts_section(lecs, heading='講稿（PDF 文字稿）'):
    if not lecs:
        return f'<section class="block"><h2>{heading}</h2><p class="muted">本章沒有對應的講稿。</p></section>'
    tools = '<div class="tools"><button type="button" onclick="toggleAll(this)">全部展開</button></div>' if len(lecs) > 1 else ''
    return (f'<section class="block"><h2>{heading}</h2>{tools}'
            + ''.join(lecture_block(l, open_=len(lecs) == 1) for l in lecs) + '</section>')


def pager(prev, nxt):
    a = f'<a href="{prev[1]}">← {esc(prev[0])}</a>' if prev else '<span></span>'
    b = f'<a href="{nxt[1]}">{esc(nxt[0])} →</a>' if nxt else '<span></span>'
    return f'<nav class="pager">{a}{b}</nav>'


def write(path, text):
    p = REPO / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding='utf-8')


def lecture_list_page(path, title, lecs, depth, crumbs, intro=''):
    body = f'<h1>{esc(title)}</h1>{intro}' + transcripts_section(lecs, '講稿')
    write(path, page(f'{title}｜{SITE}', body, depth, crumbs))


# ---------------- 道德經 ----------------
def build_ddj():
    chapters = {c['n']: c for c in load('ddj')}
    lecs = json.loads((DATA / 'transcripts_ddj.json').read_text('utf-8'))
    by_ch = {}
    for l in lecs:
        if l['kind'] == 'chapter':
            by_ch.setdefault(l['chapter'], []).append(l)
    crumbs = [('道德經', 'ddj/index.html')]
    for n in range(1, 82):
        c = chapters.get(n)
        if not c:
            continue
        body = (f'<h1>第{cn(n)}章</h1>'
                f'<section class="block"><h2>原文</h2><div class="original">{lines(c["original"])}</div></section>'
                f'<section class="block"><h2>白話譯文</h2><div class="translation">{lines(c["translation"])}</div></section>'
                + transcripts_section(by_ch.get(n, []))
                + pager((f'第{cn(n-1)}章', f'{n-1:02d}.html') if n > 1 else None,
                        (f'第{cn(n+1)}章', f'{n+1:02d}.html') if n < 81 else None))
        write(f'ddj/{n:02d}.html', page(f'道德經 第{cn(n)}章｜{SITE}', body, 1, crumbs))

    groups = [('intro', '導論與串講', 'intro.html'), ('qa', '每週答疑', 'qa.html'), ('summary', '總結', 'summary.html')]
    for kind, title, fn in groups:
        lecture_list_page(f'ddj/{fn}', f'道德經・{title}', [l for l in lecs if l['kind'] == kind], 1, crumbs)

    cards = ''.join(
        f'<a class="cell{" has" if by_ch.get(n) else ""}" href="{n:02d}.html"><b>{cn(n)}</b>'
        f'<small>{esc(chapters[n]["original"].split(chr(10))[0][:12]) if n in chapters else ""}</small></a>'
        for n in range(1, 82))
    extra = ''.join(f'<a class="pill" href="{fn}">{t}<span>{sum(l["kind"] == k for l in lecs)} 篇</span></a>'
                    for k, t, fn in groups)
    body = (f'<h1>道德經</h1><p class="lede">八十一章，每章依序為原文、白話譯文與傅佩榮講稿。'
            f'有講稿的章節以色塊標示。</p><div class="pills">{extra}</div>'
            f'<h2>道經（一至三十七章）・德經（三十八至八十一章）</h2><div class="grid">{cards}</div>')
    write('ddj/index.html', page(f'道德經｜{SITE}', body, 1, [('道德經', 'ddj/index.html')]))
    return len(lecs)


# ---------------- 易經 ----------------
TRIGRAM = {'乾': (1, 1, 1), '兌': (1, 1, 0), '離': (1, 0, 1), '震': (1, 0, 0),
           '巽': (0, 1, 1), '坎': (0, 1, 0), '艮': (0, 0, 1), '坤': (0, 0, 0)}  # bottom→top


def hex_svg(upper, lower, size=56):
    bits = TRIGRAM[lower] + TRIGRAM[upper]
    h = size; w = size; gap = h / 6
    out = [f'<svg class="hx" viewBox="0 0 {w} {h}" width="{w}" height="{h}" aria-hidden="true">']
    for i, b in enumerate(bits):
        y = h - (i + 1) * gap + gap * 0.25
        bh = gap * 0.5
        if b:
            out.append(f'<rect x="0" y="{y:.1f}" width="{w}" height="{bh:.1f}" rx="1"/>')
        else:
            out.append(f'<rect x="0" y="{y:.1f}" width="{w*0.42:.1f}" height="{bh:.1f}" rx="1"/>'
                       f'<rect x="{w*0.58:.1f}" y="{y:.1f}" width="{w*0.42:.1f}" height="{bh:.1f}" rx="1"/>')
    out.append('</svg>')
    return ''.join(out)


def build_yj():
    hexes = {h['n']: h for h in load('yj')}
    lecs = json.loads((DATA / 'transcripts_yj.json').read_text('utf-8'))
    by_hex = {}
    for l in lecs:
        if l['kind'] == 'hexagram':
            by_hex.setdefault(l['hexagram'], []).append(l)
    crumbs = [('易經', 'yj/index.html')]
    for n in range(1, 65):
        h = hexes.get(n)
        if not h:
            continue
        yao_o = ''.join(f'<div class="yao"><b>{esc(y["pos"])}</b>{lines(y["text"])}'
                        f'<div class="xiao">{lines(y.get("xiang", ""))}</div></div>' for y in h['yao'])
        yao_t = ''.join(f'<div class="yao"><b>{esc(y["pos"])}</b>{lines(y["tr"])}</div>' for y in h['yao'])
        title = f'第{cn(n)}卦　{h["name"]}卦'
        body = (f'<div class="hexhead">{hex_svg(h["upper"], h["lower"], 72)}<div><h1>{esc(title)}</h1>'
                f'<p class="muted">{esc(h["full"])}・上{esc(h["upper"])}下{esc(h["lower"])}</p></div></div>'
                f'<section class="block"><h2>原文</h2><div class="original">'
                f'<h3>卦辭</h3>{lines(h["guaci"])}<h3>彖傳</h3>{lines(h["tuan"])}<h3>大象傳</h3>{lines(h["xiang"])}'
                f'<h3>爻辭・小象</h3>{yao_o}</div></section>'
                f'<section class="block"><h2>白話譯文</h2><div class="translation">'
                f'<h3>卦辭</h3>{lines(h["guaci_tr"])}<h3>彖傳</h3>{lines(h["tuan_tr"])}<h3>大象傳</h3>{lines(h["xiang_tr"])}'
                f'<h3>爻辭</h3>{yao_t}</div></section>'
                + transcripts_section(by_hex.get(n, []))
                + pager((f'{hexes[n-1]["name"]}卦', f'{n-1:02d}.html') if n > 1 and n - 1 in hexes else None,
                        (f'{hexes[n+1]["name"]}卦', f'{n+1:02d}.html') if n < 64 and n + 1 in hexes else None))
        write(f'yj/{n:02d}.html', page(f'易經 {h["name"]}卦｜{SITE}', body, 1, crumbs))

    groups = [('intro', '導論', 'intro.html'), ('keyword', '關鍵詞', 'keywords.html')]
    for kind, title, fn in groups:
        lecture_list_page(f'yj/{fn}', f'易經・{title}', [l for l in lecs if l['kind'] == kind], 1, crumbs)
    cards = ''.join(
        f'<a class="cell hexcell{" has" if by_hex.get(n) else ""}" href="{n:02d}.html">'
        f'{hex_svg(hexes[n]["upper"], hexes[n]["lower"], 30) if n in hexes else ""}'
        f'<b>{esc(hexes[n]["name"]) if n in hexes else n}</b><small>{n}</small></a>'
        for n in range(1, 65))
    extra = ''.join(f'<a class="pill" href="{fn}">{t}<span>{sum(l["kind"] == k for l in lecs)} 篇</span></a>'
                    for k, t, fn in groups)
    body = (f'<h1>易經</h1><p class="lede">六十四卦，每卦依序為原文（卦辭、彖傳、大象傳、爻辭與小象）、白話譯文與傅佩榮講稿。'
            f'有講稿的卦以色塊標示。</p><div class="pills">{extra}</div>'
            f'<h2>上經（乾至離）・下經（咸至未濟）</h2><div class="grid">{cards}</div>')
    write('yj/index.html', page(f'易經｜{SITE}', body, 1, crumbs))
    return len(lecs)


def build_home(nd, ny):
    body = f'''<section class="hero"><h1>{SITE}</h1>
<p class="lede">經典原文、白話譯文，以及傅佩榮課程講稿的文字版。</p></section>
<div class="books">
<a class="book" href="ddj/index.html"><span class="glyph">道</span><h2>道德經</h2><p>八十一章 ・ {nd} 篇講稿</p></a>
<a class="book" href="yj/index.html"><span class="glyph">易</span><h2>易經</h2><p>六十四卦 ・ {ny} 篇講稿</p></a>
</div>'''
    write('index.html', page(SITE, body, 0))


if __name__ == '__main__':
    nd = build_ddj()
    ny = build_yj()
    build_home(nd, ny)
    print('built', nd, ny)
