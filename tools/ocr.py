"""OCR long-screenshot PDFs into paragraph text (one JSON per PDF in data/ocr/).

usage:
  python tools/ocr.py <pdf> [<pdf> ...]        OCR the given files
  python tools/ocr.py --all <source_root> [N]  OCR every PDF under source_root with N workers (default 2)

Resumable: PDFs whose JSON already exists are skipped, and each JSON is written
atomically (temp file + rename), so a crash never leaves a half-written result.
"""
import os, sys, json, pathlib, subprocess

sys.stdout.reconfigure(encoding='utf-8')
OUT = pathlib.Path(__file__).resolve().parent.parent / 'data' / 'ocr'
OUT.mkdir(parents=True, exist_ok=True)
engine = None


def out_path(pdf):
    return OUT / (pdf.parent.name + '__' + pdf.stem + '.json')


def load_page_image(pdf):
    doc = pymupdf.open(pdf)
    imgs = []
    for page in doc:
        # render at roughly the embedded screenshot's native resolution (no upscaling)
        imgs_on_page = page.get_images()
        native = max((i[2] for i in imgs_on_page), default=800)
        scale = min(max(native, 640), 900) / page.rect.width
        pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csRGB)
        a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)
        imgs.append(a)
    return imgs


def cut_points(img, target=1200):
    gray = img.mean(axis=2)
    blank = (gray > 235).mean(axis=1) > 0.995  # nearly white row
    h = img.shape[0]
    cuts = [0]
    while h - cuts[-1] > target:
        start = cuts[-1] + target
        # search for blank row near start (backwards, then forwards)
        c = None
        for y in range(start, max(cuts[-1] + 200, start - 600), -1):
            if blank[y]:
                c = y
                break
        if c is None:
            for y in range(start, min(h, start + 600)):
                if blank[y]:
                    c = y
                    break
        if c is None:
            c = start
        cuts.append(c)
    cuts.append(h)
    return cuts


def ocr_image(img):
    lines = []  # (y_top, y_bot, x_left, x_right, text)
    cuts = cut_points(img)
    for a, b in zip(cuts, cuts[1:]):
        strip = np.ascontiguousarray(img[a:b])
        res = engine(strip)
        if res.boxes is None:
            continue
        for box, txt in zip(res.boxes, res.txts):
            ys = [p[1] for p in box]; xs = [p[0] for p in box]
            lines.append([min(ys) + a, max(ys) + a, min(xs), max(xs), txt])
    # merge boxes on the same visual row
    lines.sort(key=lambda l: (round((l[0] + l[1]) / 2), l[2]))
    rows = []
    for l in lines:
        mid = (l[0] + l[1]) / 2
        if rows and abs(mid - (rows[-1][0] + rows[-1][1]) / 2) < (l[1] - l[0]) * 0.5:
            r = rows[-1]
            r[0] = min(r[0], l[0]); r[1] = max(r[1], l[1]); r[3] = max(r[3], l[3])
            r[4] = r[4] + l[4] if l[2] >= r[2] else l[4] + r[4]
            r[2] = min(r[2], l[2])
        else:
            rows.append(list(l))
    return rows, img.shape[1]


def to_paragraphs(rows, width):
    if not rows:
        return []
    heights = sorted(r[1] - r[0] for r in rows)
    lh = heights[len(heights) // 2]
    gaps = sorted(rows[i + 1][0] - rows[i][1] for i in range(len(rows) - 1)) or [0]
    line_gap = gaps[len(gaps) // 3]
    right = sorted(r[3] for r in rows)[int(len(rows) * 0.8)]
    paras = []
    cur = rows[0][4]
    for prev, r in zip(rows, rows[1:]):
        gap = r[0] - prev[1]
        short = prev[3] < right - lh * 1.5
        indent_change = abs(r[2] - prev[2]) > lh
        if gap > line_gap + lh * 0.45 or short or indent_change:
            paras.append(cur)
            cur = r[4]
        else:
            cur += r[4]
    paras.append(cur)
    return paras


def ocr_files(paths):
    global engine, np, pymupdf
    import numpy as np
    import pymupdf
    from rapidocr import RapidOCR
    globals().update(np=np, pymupdf=pymupdf)
    engine = RapidOCR(params={
        'Global.use_cls': False,  # screenshots are always upright
        'EngineConfig.onnxruntime.intra_op_num_threads': 2,
    })
    for p in paths:
        pdf = pathlib.Path(p)
        out = out_path(pdf)
        if out.exists():
            continue
        paras = []
        for img in load_page_image(pdf):
            rows, w = ocr_image(img)
            paras += to_paragraphs(rows, w)
        tmp = out.with_suffix('.tmp')
        tmp.write_text(json.dumps({'src': pdf.name, 'paras': paras}, ensure_ascii=False, indent=1), encoding='utf-8')
        os.replace(tmp, out)
        print('done', pdf.name, len(paras), flush=True)


def run_all(root, n):
    todo = [str(p) for p in sorted(pathlib.Path(root).rglob('*.pdf')) if not out_path(p).exists()]
    print(len(todo), 'PDFs to OCR', flush=True)
    chunks = [todo[i::n] for i in range(n)]
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    procs = [subprocess.Popen([sys.executable, __file__, *c], env=env) for c in chunks if c]
    for p in procs:
        p.wait()
    print('all done', len(list(OUT.glob('*.json'))), flush=True)


def main():
    if sys.argv[1:2] == ['--all']:
        run_all(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 2)
    else:
        ocr_files(sys.argv[1:])


if __name__ == '__main__':
    main()
