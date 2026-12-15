"""rapor.txt + örnek şablon -> Word raporu.  python -I build.py <şablon.docx> <rapor.txt> <şekil klasörü> <çıktı.docx>"""

import html
import re
import shutil
import struct
import sys
import zipfile
from pathlib import Path

TEMPLATE, SRC, FIGDIR, OUT = sys.argv[1:5]
WORK = Path(OUT).with_suffix(".work")
shutil.rmtree(WORK, ignore_errors=True)
zipfile.ZipFile(TEMPLATE).extractall(WORK)
W = WORK / "word"
doc = (W / "document.xml").read_text(encoding="utf-8")

PAGE_W = 11906 - 2 * 1417  # yazı alanı (dxa)
esc = lambda t: html.escape(t, quote=False)  # noqa: E731


# ------------------------------------------------------------------ satır içi biçim
def runs(text, size=None, bold=False, italic=False):
    out = []
    for part in re.split(r"(\*\*[^*]+\*\*|`[^`]+`)", text):
        if not part:
            continue
        b, code, t = bold, False, part
        if part.startswith("**"):
            b, t = True, part[2:-2]
        elif part.startswith("`"):
            code, t = True, part[1:-1]
        rpr = ""
        if code:
            rpr += '<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/>'
        if b:
            rpr += "<w:b/><w:bCs/>"
        if italic:
            rpr += "<w:i/><w:iCs/>"
        sz = (size or 24) - (2 if code else 0)
        if code or size:
            rpr += f'<w:sz w:val="{sz}"/><w:szCs w:val="{sz}"/>'
        out.append(f'<w:r>{"<w:rPr>" + rpr + "</w:rPr>" if rpr else ""}<w:t xml:space="preserve">{esc(t)}</w:t></w:r>')
    return "".join(out)


BODY_PPR = '<w:spacing w:after="120" w:line="360" w:lineRule="auto"/><w:jc w:val="both"/>'
bm = [100]


def para(text, ppr=BODY_PPR, **kw):
    return f"<w:p><w:pPr>{ppr}</w:pPr>{runs(text, **kw)}</w:p>"


toc = []


def heading(level, text, page_break=False):
    bm[0] += 1
    name = f"_Toc9{bm[0]:05d}"
    toc.append((level, text, name))
    sp = '<w:spacing w:before="360" w:after="160"/>' if level == 1 else '<w:spacing w:before="240" w:after="120"/>'
    pb = '<w:pageBreakBefore/>' if page_break else ""
    return (f'<w:p><w:pPr><w:pStyle w:val="Balk{level}"/><w:keepNext/>{pb}{sp}</w:pPr><w:bookmarkStart w:id="{bm[0]}" w:name="{name}"/>'
            f'<w:r><w:t xml:space="preserve">{esc(text)}</w:t></w:r><w:bookmarkEnd w:id="{bm[0]}"/></w:p>')


BULLET_NUM = 90


def bullet(text, jc="both"):
    return (f'<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="{BULLET_NUM}"/></w:numPr>'
            f'<w:spacing w:after="80" w:line="360" w:lineRule="auto"/><w:ind w:left="567" w:hanging="283"/><w:jc w:val="{jc}"/></w:pPr>'
            f"{runs(text)}</w:p>")


def numbered(n, text):
    return (f'<w:p><w:pPr><w:spacing w:after="80" w:line="360" w:lineRule="auto"/><w:ind w:left="567" w:hanging="340"/><w:jc w:val="both"/></w:pPr>'
            f"{runs(f'{n}.')}<w:r><w:tab/></w:r>{runs(text)}</w:p>")


def caption(text):
    return para(text, '<w:keepNext/><w:spacing w:before="200" w:after="80"/><w:jc w:val="center"/>', size=22, bold=True)


def fig_caption(text):
    return para(text, '<w:spacing w:before="60" w:after="240"/><w:jc w:val="center"/>', size=22, italic=True)


def table(rows):
    ncol = len(rows[0])
    lens = [max(len(re.sub(r"[*`]", "", r[c])) for r in rows) for c in range(ncol)]
    lens = [min(max(l, 13), 60) for l in lens]
    widths = [int(PAGE_W * l / sum(lens)) for l in lens]
    widths[-1] = PAGE_W - sum(widths[:-1])
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
    out = [f'<w:tbl><w:tblPr><w:tblStyle w:val="TabloKlavuzu"/><w:tblW w:w="{PAGE_W}" w:type="dxa"/><w:jc w:val="center"/>'
           f'<w:tblLayout w:type="fixed"/><w:tblCellMar><w:top w:w="40" w:type="dxa"/><w:left w:w="90" w:type="dxa"/>'
           f'<w:bottom w:w="40" w:type="dxa"/><w:right w:w="90" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>{grid}</w:tblGrid>']
    import re as _re
    numcol = [c > 0 and all(len(r[c]) <= 26 and _re.search(r"[0-9✓✗]", r[c]) for r in rows[1:] if r[c]) for c in range(ncol)]
    for i, r in enumerate(rows):
        hdr = i == 0
        trpr = "<w:trPr><w:cantSplit/><w:tblHeader/></w:trPr>" if hdr else "<w:trPr><w:cantSplit/></w:trPr>"
        cells = []
        kn = "<w:keepNext/>" if len(rows) <= 10 and i < len(rows) - 1 else ""
        for c, (w, t) in enumerate(zip(widths, r)):
            shd = '<w:shd w:val="clear" w:color="auto" w:fill="D9E2F3"/>' if hdr else ""
            jc = "center" if numcol[c] else "left"
            cells.append(f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>{shd}<w:vAlign w:val="center"/></w:tcPr>'
                         f'<w:p><w:pPr>{kn}<w:spacing w:after="0" w:line="240" w:lineRule="auto"/><w:jc w:val="{jc}"/></w:pPr>'
                         f"{runs(t, size=20, bold=hdr)}</w:p></w:tc>")
        out.append(f"<w:tr>{trpr}{''.join(cells)}</w:tr>")
    out.append("</w:tbl>")
    return "".join(out) + '<w:p><w:pPr><w:spacing w:after="120"/></w:pPr></w:p>'


images = []


def figure(fname, pct=98):
    data = (Path(FIGDIR) / fname).read_bytes()
    wpx, hpx = struct.unpack(">II", data[16:24])
    cx = int(PAGE_W * 635 * pct / 100)  # dxa -> EMU; pct: sayfa genişliğinin yüzdesi
    cy = int(cx * hpx / wpx)
    n = len(images) + 1
    rid = f"rIdFig{n}"
    images.append((rid, f"rapor_sekil{n}.png", data))
    return (f'<w:p><w:pPr><w:keepNext/><w:spacing w:before="120" w:after="0"/><w:jc w:val="center"/></w:pPr><w:r><w:drawing>'
            f'<wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent l="0" t="0" r="0" b="0"/>'
            f'<wp:docPr id="{200 + n}" name="Şekil {n}"/><wp:cNvGraphicFramePr><a:graphicFrameLocks xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" noChangeAspect="1"/></wp:cNvGraphicFramePr>'
            f'<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            f'<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:nvPicPr><pic:cNvPr id="0" name="{fname}"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>'
            f"</a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>")


def code_line(text, first, last):
    sp = f'<w:spacing w:before="{120 if first else 0}" w:after="{160 if last else 0}" w:line="240" w:lineRule="auto"/>'
    return (f'<w:p><w:pPr>{"" if last else "<w:keepNext/>"}<w:keepLines/><w:shd w:val="clear" w:color="auto" w:fill="F2F2F2"/>{sp}'
            f'<w:ind w:left="113" w:right="113"/></w:pPr><w:r><w:rPr><w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/>'
            f'<w:sz w:val="17"/><w:szCs w:val="17"/></w:rPr><w:t xml:space="preserve">{esc(text) if text else " "}</w:t></w:r></w:p>')


def note(text):
    return (f'<w:p><w:pPr><w:pBdr><w:top w:val="dashed" w:sz="6" w:space="4" w:color="BF8F00"/><w:left w:val="dashed" w:sz="6" w:space="4" w:color="BF8F00"/>'
            f'<w:bottom w:val="dashed" w:sz="6" w:space="4" w:color="BF8F00"/><w:right w:val="dashed" w:sz="6" w:space="4" w:color="BF8F00"/></w:pBdr>'
            f'<w:shd w:val="clear" w:color="auto" w:fill="FFF2CC"/><w:spacing w:before="200" w:after="240"/><w:jc w:val="center"/></w:pPr>'
            f"{runs(text, size=22, italic=True)}</w:p>")


# ------------------------------------------------------------------ rapor.txt ayrıştırma
body, ntab, last_h = [], 0, ""
lines = Path(SRC).read_text(encoding="utf-8").splitlines()
i = 0
while i < len(lines):
    ln = lines[i]
    if not ln.strip():
        i += 1
        continue
    if ln.startswith("%%"):  # rapor.txt içi açıklama satırı
        i += 1
        continue
    if ln.startswith("```"):
        block = []
        i += 1
        while not lines[i].startswith("```"):
            block.append(lines[i]); i += 1
        for k, t in enumerate(block):
            body.append(code_line(t, k == 0, k == len(block) - 1))
        i += 1
        continue
    if ln.startswith("##! "):
        body.append(heading(2, ln[4:].strip(), page_break=True)); last_h = ln[4:].strip()
    elif ln.startswith("## "):
        body.append(heading(2, ln[3:].strip())); last_h = ln[3:].strip()
    elif ln.startswith("#! "):
        body.append(heading(1, ln[3:].strip(), page_break=True))
    elif ln.startswith("# "):
        body.append(heading(1, ln[2:].strip()))
    elif ln.startswith("TABLO: "):
        ntab += 1
        body.append(caption(f"Tablo {ntab}. {ln[7:].strip()}"))
        rows = []
        i += 1
        while i < len(lines) and lines[i].startswith("|"):
            rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
            i += 1
        body.append(table(rows))
        continue
    elif ln.startswith("[[FIG:"):
        fname, cap = ln[6:-2].split("|", 1)
        pct = 98  # [[FIG:dosya|başlık|genişlik yüzdesi]] — yüzde isteğe bağlı
        if "|" in cap and cap.rsplit("|", 1)[1].strip().isdigit():
            cap, pct = cap.rsplit("|", 1)[0], int(cap.rsplit("|", 1)[1])
        body.append(figure(fname, pct))
        body.append(fig_caption(cap))
    elif ln.startswith("[[NOT:"):
        body.append(note(ln[6:-2]))
    elif ln.startswith("- "):
        body.append(bullet(ln[2:], "left" if last_h == "Kaynaklar" else "both"))
    elif re.match(r"\d+\. ", ln):
        n, t = ln.split(". ", 1)
        body.append(numbered(n, t))
    else:
        body.append(para(ln))
    i += 1

# ------------------------------------------------------------------ kapak
b0 = doc.index("<w:body>") + len("<w:body>")
s0, s1 = doc.index("<w:sdt>"), doc.index("</w:sdt>") + len("</w:sdt>")
cover = doc[b0:s0]
cover = re.sub(r'<w:outlineLvl w:val="0"/>', "", cover)
cover = re.sub(r'<w:bookmark(Start|End) [^>]*/>', "", cover)
for a, b in [("Furkan SELÇUK", "Ekrem AĞZIGÜZEL"), ("200316007", "221450034"),
             ("COMPUTER ENGİNEERİNG", "COMPUTER ENGINEERING")]:
    assert cover.count(a) == 1, a
    cover = cover.replace(a, b)
# proje adı: "Gülümse" yerine uzun ad; ardından danışman satırı (aynı biçimde)
paras = re.findall(r"<w:p[ >].*?</w:p>", cover, re.S)
pi = next(p for p in paras if "Gülümse" in p)
ni = next(p for p in paras if "221450034" in p)
cover = cover.replace(">Gülümse<", ">Yapay Zekâ Destekli Kod İnceleme Asistanı: GitHub Pull Request Analizi için RAG Tabanlı Bir Yaklaşım<")
pi2 = next(p for p in re.findall(r"<w:p[ >].*?</w:p>", cover, re.S) if "Yapay Zekâ Destekli" in p)
first_r = re.search(r"<w:r[ >].*?</w:r>", ni, re.S).group()
rpr = (re.search(r"<w:rPr>.*?</w:rPr>", first_r, re.S) or [""])[0] if re.search(r"<w:rPr>.*?</w:rPr>", first_r, re.S) else ""
ppr = re.search(r"<w:pPr>.*?</w:pPr>", ni, re.S).group()


def cover_line(text):
    return f'<w:p>{ppr}<w:r>{rpr}<w:t xml:space="preserve">{esc(text)}</w:t></w:r></w:p>'


LBL = '<w:rPr><w:b/><w:lang w:val="en-US"/></w:rPr>'


def cover_field(label, value):
    return ('<w:p><w:pPr><w:tabs><w:tab w:val="left" w:pos="2832"/></w:tabs><w:spacing w:line="360" w:lineRule="auto"/>'
            '<w:ind w:left="3060" w:hanging="3060"/></w:pPr>'
            f'<w:r>{LBL}<w:t xml:space="preserve">{esc(label)}</w:t></w:r><w:r><w:tab/></w:r>'
            f'<w:r><w:t xml:space="preserve">: {esc(value)}</w:t></w:r></w:p>')


tail = cover[cover.index(pi2) + len(pi2):]
_left = re.sub(r"<w:p(?: [^>]*)?/>|<w:p[ >].*?</w:p>", "", tail, flags=re.S).strip(); assert not _left, _left[:600]
cover = cover[:cover.index(pi2)] + cover_field("Proje İsmi", "Yapay Zekâ Destekli Kod İnceleme Asistanı: GitHub Pull Request Analizi için RAG Tabanlı Bir Yaklaşım") + cover_field("Danışman", "Dr. Öğr. Üyesi Atakan DAŞDEMİR")
cover += '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'

# ------------------------------------------------------------------ içindekiler (Word açılışta güncelleyecek)
tocp = ['<w:p><w:pPr><w:pStyle w:val="TBal"/></w:pPr><w:r><w:t>İçindekiler</w:t></w:r></w:p>']
for k, (lvl, text, name) in enumerate(toc):
    start = ('<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> TOC \\o "1-2" \\h \\z \\u </w:instrText></w:r>'
             '<w:r><w:fldChar w:fldCharType="separate"/></w:r>') if k == 0 else ""
    end = '<w:r><w:fldChar w:fldCharType="end"/></w:r>' if k == len(toc) - 1 else ""
    tocp.append(f'<w:p><w:pPr><w:pStyle w:val="T{lvl}"/><w:tabs><w:tab w:val="right" w:leader="dot" w:pos="{PAGE_W}"/></w:tabs></w:pPr>'
                f'{start}<w:hyperlink w:anchor="{name}" w:history="1"><w:r><w:t xml:space="preserve">{esc(text)}</w:t></w:r>'
                f'<w:r><w:tab/></w:r><w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> PAGEREF {name} \\h </w:instrText></w:r>'
                f'<w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t xml:space="preserve"> </w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r></w:hyperlink>{end}</w:p>')
toc_xml = ('<w:sdt><w:sdtPr><w:docPartObj><w:docPartGallery w:val="Table of Contents"/><w:docPartUnique/></w:docPartObj></w:sdtPr>'
           f'<w:sdtContent>{"".join(tocp)}</w:sdtContent></w:sdt>')

# ------------------------------------------------------------------ altbilgi: sayfa numarası (kapakta yok)
footer = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
          '<w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:r><w:rPr><w:sz w:val="20"/></w:rPr><w:fldChar w:fldCharType="begin"/></w:r>'
          '<w:r><w:rPr><w:sz w:val="20"/></w:rPr><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r><w:r><w:rPr><w:sz w:val="20"/></w:rPr><w:fldChar w:fldCharType="separate"/></w:r>'
          '<w:r><w:rPr><w:sz w:val="20"/></w:rPr><w:t>1</w:t></w:r><w:r><w:rPr><w:sz w:val="20"/></w:rPr><w:fldChar w:fldCharType="end"/></w:r></w:p></w:ftr>')
(W / "footer1.xml").write_text(footer, encoding="utf-8")
_st = (W / "styles.xml").read_text(encoding="utf-8")
for _sid in ("T1", "T2"):
    _m = re.search(r'<w:style [^>]*w:styleId="' + _sid + r'".*?</w:style>', _st, re.S)
    _st = _st.replace(_m.group(), _m.group().replace('<w:spacing w:after="100"/>', '<w:spacing w:after="30" w:line="250" w:lineRule="auto"/>'))
    assert 'w:after="30"' in _st
# başlıklar: ince Calibri Light yerine kalın Times New Roman
_TNR = '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="Times New Roman" w:cs="Times New Roman"/><w:b/><w:bCs/>'
_THEME = '<w:rFonts w:asciiTheme="majorHAnsi" w:eastAsiaTheme="majorEastAsia" w:hAnsiTheme="majorHAnsi" w:cstheme="majorBidi"/>'
for _sid, _sz in (("Balk1", 32), ("Balk2", 26), ("Balk1Char", 32), ("Balk2Char", 26)):
    _m = re.search(r'<w:style [^>]*w:styleId="' + _sid + r'".*?</w:style>', _st, re.S).group()
    _n = _m.replace(_THEME, _TNR)
    _n = re.sub(r'<w:sz w:val="\d+"/>', "", _n)
    _n = re.sub(r'<w:szCs w:val="\d+"/>', f'<w:sz w:val="{_sz}"/><w:szCs w:val="{_sz}"/>', _n)
    assert _TNR in _n and f'w:sz w:val="{_sz}"' in _n, _sid
    _st = _st.replace(_m, _n)
_m = re.search(r'<w:style [^>]*w:styleId="TBal".*?</w:style>', _st, re.S).group()
_st = _st.replace(_m, _m.replace('<w:color w:val="2E74B5" w:themeColor="accent1" w:themeShade="BF"/>', '<w:color w:val="000000"/>'))
(W / "styles.xml").write_text(_st, encoding="utf-8")
sect = doc[doc.rindex("<w:sectPr"):doc.rindex("</w:body>")]
sect = re.sub(r"(<w:sectPr[^>]*>)", r'\1<w:footerReference w:type="default" r:id="rIdFtr1"/>', sect, count=1)
sect = sect.replace("<w:docGrid", "<w:titlePg/><w:docGrid", 1)

doc = doc[:b0] + cover + toc_xml + "".join(body) + sect + "</w:body></w:document>"
(W / "document.xml").write_text(doc, encoding="utf-8")

# ------------------------------------------------------------------ ilişkiler, içerik türleri, numaralandırma, ayarlar
rels = (W / "_rels/document.xml.rels").read_text(encoding="utf-8")
add = '<Relationship Id="rIdFtr1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>'
(W / "media").mkdir(exist_ok=True)
for rid, name, data in images:
    (W / "media" / name).write_bytes(data)
    add += f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/{name}"/>'
(W / "_rels/document.xml.rels").write_text(rels.replace("</Relationships>", add + "</Relationships>"), encoding="utf-8")

ct = (WORK / "[Content_Types].xml").read_text(encoding="utf-8")
if 'Extension="png"' not in ct:
    ct = ct.replace('<Default Extension="rels"', '<Default Extension="png" ContentType="image/png"/><Default Extension="rels"')
ct = ct.replace("</Types>", '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/></Types>')
(WORK / "[Content_Types].xml").write_text(ct, encoding="utf-8")

num = (W / "numbering.xml").read_text(encoding="utf-8")
absn = (f'<w:abstractNum w:abstractNumId="{BULLET_NUM}"><w:multiLevelType w:val="hybridMultilevel"/><w:lvl w:ilvl="0"><w:start w:val="1"/>'
        '<w:numFmt w:val="bullet"/><w:lvlText w:val=""/><w:lvlJc w:val="left"/><w:pPr><w:ind w:left="567" w:hanging="283"/></w:pPr>'
        '<w:rPr><w:rFonts w:ascii="Symbol" w:hAnsi="Symbol" w:hint="default"/></w:rPr></w:lvl></w:abstractNum>')
first_num = num.index("<w:num ")
num = num[:first_num] + absn + num[first_num:]
num = num.replace("</w:numbering>", f'<w:num w:numId="{BULLET_NUM}"><w:abstractNumId w:val="{BULLET_NUM}"/></w:num></w:numbering>')
(W / "numbering.xml").write_text(num, encoding="utf-8")

core = WORK / "docProps/core.xml"
if core.exists():
    c = core.read_text(encoding="utf-8")
    c = re.sub(r"<dc:creator>.*?</dc:creator>", "<dc:creator>Ekrem Ağzıgüzel</dc:creator>", c)
    c = re.sub(r"<cp:lastModifiedBy>.*?</cp:lastModifiedBy>", "<cp:lastModifiedBy>Ekrem Ağzıgüzel</cp:lastModifiedBy>", c)
    c = re.sub(r"<dc:title>.*?</dc:title>|<dc:title/>", "<dc:title>Bitirme Projesi Raporu</dc:title>", c)
    core.write_text(c, encoding="utf-8")

# ------------------------------------------------------------------ paketle (klasör girdisi olmadan)
Path(OUT).unlink(missing_ok=True)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    ctp = WORK / "[Content_Types].xml"
    z.write(ctp, "[Content_Types].xml")
    for f in sorted(WORK.rglob("*")):
        if f.is_file() and f != ctp:
            z.write(f, f.relative_to(WORK).as_posix())
shutil.rmtree(WORK)
print(f"{OUT}: {len(toc)} başlık, {ntab} tablo, {len(images)} şekil")
