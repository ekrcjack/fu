"""Collect OCR output (and .docx transcripts) into data/transcripts_*.json.

usage: python tools/prepare.py <ocr_out_dir> <source_root>
  ocr_out_dir  directory with <folder>__<pdf stem>.json produced by tools/ocr.py
  source_root  the folder holding 傅佩荣讲《道德经》/ and 傅佩荣讲易经/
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


def clean_paras(paras):
    out = []
    for p in paras:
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
            m = re.match(r'^(\D*?)(\d+)?[\s_]*(.*)$', f.stem)
            ep = int(m.group(2)) if m.group(2) else 0
            title = m.group(3).strip(' _') if m.group(2) else f.stem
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
    ocr, src = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    data = REPO / 'data'
    data.mkdir(exist_ok=True)
    for name, fn in (('ddj', ddj), ('yj', yj)):
        items = fn(ocr, src)
        (data / f'transcripts_{name}.json').write_text(
            json.dumps(items, ensure_ascii=False, indent=1), encoding='utf-8')
        print(name, len(items), 'lectures')


if __name__ == '__main__':
    main()
