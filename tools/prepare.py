"""Collect OCR output (and .docx transcripts) into data/transcripts_*.json.

usage: python tools/prepare.py <source_root>
  source_root  the folder holding 傅佩荣讲《道德经》/ and 傅佩荣讲易经/
OCR results are read from data/ocr/ (<folder>__<pdf stem>.json, produced by tools/ocr.py).
Text is converted from Simplified to Traditional (Taiwan) with OpenCC.
"""
import json, re, sys, zipfile, pathlib
import opencc

cc = opencc.OpenCC('s2tw')
T = cc.convert
REPO = pathlib.Path(__file__).resolve().parent.parent
DDJ_DIR = '傅佩荣讲《道德经》'
YJ_DIR = '傅佩荣讲易经'

CN = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9}


def cn_num(s):
    """十一=11, 二一=21, 三十=30, 八一=81, 第十=10"""
    s = s.replace('第', '')
    if s == '十':
        return 10
    if s.startswith('十'):
        return 10 + CN[s[1]]
    if len(s) == 1:
        return CN[s]
    tens = CN[s[0]]
    unit = 0 if s[-1] == '十' else CN[s[-1]]
    return tens * 10 + unit


YJ_NAMES = ('乾 坤 屯 蒙 需 讼 师 比 小畜 履 泰 否 同人 大有 谦 豫 随 蛊 临 观 噬嗑 贲 剥 复 无妄 大畜 颐 大过 坎 离 '
            '咸 恒 遁 大壮 晋 明夷 家人 睽 蹇 解 损 益 夬 姤 萃 升 困 井 革 鼎 震 艮 渐 归妹 丰 旅 巽 兑 涣 节 中孚 小过 既济 未济').split()


def docx_paras(path):
    with zipfile.ZipFile(path) as z:
        xml = z.read('word/document.xml').decode('utf-8')
    out = []
    for p in re.findall(r'<w:p[ >].*?</w:p>', xml, flags=re.S):
        t = ''.join(re.findall(r'<w:t(?: [^>]*)?>([^<]*)</w:t>', p)).strip()
        if t:
            out.append(t)
    return out


AD = re.compile(r'微信|加星哥|APP下载|专辑/声音|^\d\d:\d\d:\d\d/|喜马拉雅FM|有限公司版|想听啥都有|下载喜马拉雅')
# watermark fragments OCR'd into the middle of sentences
WATERMARK = re.compile(r'断更微信[:：]?\s*699250|[:：]?\s*699250|得?到?喜?马拉雅知识?其?|得到喜马拉雅')
GREETING = re.compile(r'喜马拉雅的(朋友|听友)|^我是傅佩荣')
SENTENCE_END = tuple('。！？!?”」）)…')
GREETING_TEXT = re.compile(r'^\s*喜马拉雅的(朋友|听友)[，,。\s]*(你们?好|您好)?[，,。！!\s]*(我是傅佩荣[。，,！!\s]*)?')
SIGNOFF_TEXT = re.compile(r'(我是)?傅[佩偏]?荣?[，,\s]*(谢谢|感谢|谢)(你|您)?的?(收听|聆听)?[。！!.]?\s*$'
                          r'|(谢谢|感谢)(你|您)的?(收听|聆听)[。！!.]?\s*$'
                          r'|我是傅[佩偏]?荣[，,]?(我们再会)?[。！!，,]?\s*$'
                          r'|(?<=[。！!])谢谢[。！!]?\s*$|(?<=谢谢。)避[！!]?$')
COMMENTS = re.compile(r'^(请?收起|避免断更收起)$|^用户评论|展示条数|发表评论|\d+天前回')


def strip_page_chrome(paras):
    """Drop Ximalaya page chrome around the lecture body: title bar, date/plays, 声音简介,
    今日题解 blurb, watermark ads, and the comment section + garbled lines at the end."""
    paras = [WATERMARK.sub('', p).strip() for p in paras]
    paras = [p for p in paras if p and not (len(p) < 60 and AD.search(p))]
    # head: start at the greeting if present, else skip the header block
    head = next((i for i, p in enumerate(paras[:30]) if GREETING.search(p)), None)
    if head is not None:
        paras = paras[head:]
    else:
        mark = next((i for i, p in enumerate(paras[:15]) if p.startswith(('今日题解', '声音简介'))), None)
        if mark is not None:
            i = mark + 1
            while i < len(paras) and (len(paras[i]) <= 14 or '一起收听' in paras[i]):
                i += 1
            paras = paras[i:]
    # tail: the comment section starts at 收起 / 用户评论 / 展示条数 / "N天前回复"
    cut = next((i for i, p in enumerate(paras) if i >= 5 and COMMENTS.search(p)), None)
    if cut is not None:
        paras = paras[:cut]
    while paras and len(paras[-1]) < 50 and not paras[-1].endswith(SENTENCE_END):
        paras = paras[:-1]
    # watermark fragments glued onto the sign-off line: "…谢谢。请加微信12" / "…谢谢。避免断更"
    paras = [re.sub(r'(?<=[谢。])(请加微?信?\d*|避免断?更?|雪)$', '', p) for p in paras]
    # opening greeting "喜马拉雅的朋友，你好，我是傅佩荣。" is dropped; the rest of that paragraph stays
    paras = [GREETING_TEXT.sub('', p) for p in paras]
    # closing sign-off "我是傅佩荣，谢谢你的收听。" likewise (often glued after the last sentence)
    out = []
    for p in paras:
        q = p
        while True:  # "我是傅佩荣。谢谢你的收听。" needs two passes
            r = SIGNOFF_TEXT.sub('', q).rstrip('，, ')
            if r == q:
                break
            q = r
        if q != p and q and not q.endswith(SENTENCE_END):
            q += '。'
        out.append(q)
    return [p for p in out if p.strip()]


def clean_paras(paras):
    out = []
    for p in strip_page_chrome(paras):
        p = p.strip()
        if not p:
            continue
        # OpenCC renders 欲 (desire) as 慾; keep 欲 to match the classical text
        out.append(T(p).replace('慾', '欲'))
    return out


def ddj(ocr, src):
    d = src / DDJ_DIR
    mp3_title = {}
    for f in d.glob('*.mp3'):
        m = re.match(r'(\d{3})\.?(.*)', f.stem)
        mp3_title.setdefault(m.group(1), m.group(2))
    lectures = {}
    for f in sorted(d.iterdir()):
        if f.suffix not in ('.pdf', '.docx') or '收听目录' in f.name:
            continue
        m = re.match(r'(\d{3})\.?(.*)', f.stem)
        num, title = m.group(1), m.group(2)
        if f.suffix == '.docx':
            if num in lectures:
                continue
            title = re.sub(r'\d{14}$', '', title)
            paras = docx_paras(f)
        else:
            j = ocr / f'{DDJ_DIR}__{f.stem}.json'
            if not j.exists():
                print('missing OCR', f.name); continue
            paras = json.loads(j.read_text('utf-8'))['paras']
        if not title:
            title = mp3_title.get(num, '')
        lectures[num] = (title, paras, f.name)
    items = []
    for num, (title, paras, fname) in sorted(lectures.items()):
        kind, chapter = 'intro', None
        m = re.search(r'【(第?[一二三四五六七八九十]+)章】', title)
        if m:
            kind, chapter = 'chapter', cn_num(m.group(1))
        elif '答疑' in title:
            kind = 'qa'
        elif '总结' in title:
            kind = 'summary'
        elif '直播' in title:
            kind = 'qa'
        label = re.sub(r'^【[^】]*】', '', title).strip()
        tag = (re.match(r'^【([^】]*)】', title) or [None, ''])[1]
        items.append({'id': num, 'kind': kind, 'chapter': chapter, 'tag': T(tag),
                      'title': T(label), 'source': fname, 'paras': clean_paras(paras)})
    return items


def yj(ocr, src):
    d = src / YJ_DIR
    items = []
    for folder in sorted(d.iterdir()):
        if not folder.is_dir():
            continue
        fnum = int(re.match(r'\d+', folder.name).group())
        if fnum == 1:
            kind, hexn = 'intro', None
        elif fnum == 2:
            kind, hexn = 'keyword', None
        else:
            kind, hexn = 'hexagram', fnum - 2
            name = re.sub(r'^\d+\s*', '', folder.name).replace('卦', '').replace('习', '')
            assert YJ_NAMES[hexn - 1] == name, (folder.name, YJ_NAMES[hexn - 1])
        for f in sorted(folder.glob('*.pdf')):
            m = re.match(r'^(\D*?)(\d+)[\s_]*(.*)$', f.stem)  # 遁卦01 _ 标题 / 关键词03  标题
            ep = int(m.group(2)) if m else 0
            title = m.group(3).strip(' _') if m else f.stem
            if title.startswith('发刊词'):
                title = title.split('：', 1)[-1]
            j = ocr / f'{folder.name}__{f.stem}.json'
            if not j.exists():
                print('missing OCR', f.name); continue
            paras = json.loads(j.read_text('utf-8'))['paras']
            items.append({'id': f'{fnum:02d}-{ep:02d}', 'kind': kind, 'hexagram': hexn, 'ep': ep,
                          'title': T(title), 'source': f'{folder.name}/{f.name}', 'paras': clean_paras(paras)})
    items.sort(key=lambda x: x['id'])
    return items


def main():
    src = pathlib.Path(sys.argv[1])
    data = REPO / 'data'
    ocr = data / 'ocr'
    data.mkdir(exist_ok=True)
    for name, fn in (('ddj', ddj), ('yj', yj)):
        items = fn(ocr, src)
        (data / f'transcripts_{name}.json').write_text(
            json.dumps(items, ensure_ascii=False, indent=1), encoding='utf-8')
        print(name, len(items), 'lectures')


if __name__ == '__main__':
    main()
