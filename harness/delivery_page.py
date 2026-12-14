"""Whole-page proof of a figure sheet. Never used for a manuscript or its caption."""
import base64
import hashlib
import json
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from .review_contracts import checked_ref, need


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def scan(pdf):
    """A diagnostic for text-bearing PDF pages. Outlines must be inspected visually."""
    import fitz
    with fitz.open(stream=pdf,filetype="pdf") as doc:
        need(len(doc)==1 and not doc.needs_pass,"Use one static figure page")
        p=doc[0]
        need(not (p.first_annot or p.first_widget or p.get_links() or doc.embfile_count()),
             "Dynamic or annotated figure page")
        blocks=[" ".join(b[4].split()) for b in p.get_text("blocks") if b[6]==0]
        return [i for i,t in enumerate(blocks)
                if len(t.split())>=12 or len(t)>=90 or sum('\u3400'<=c<='\u9fff' for c in t)>24]


def render(layout, folder):
    import fitz
    need(set(layout)=={"width_pt","panels"},"A sheet accepts only a width and panels")
    width=layout["width_pt"]
    rows=layout["panels"]
    need(type(width) in (int,float) and math.isfinite(width) and 20<=width<=1600,
         "Invalid publication width")
    need(isinstance(rows,list) and rows,"Missing figure panels")
    prepared=[]
    y=18
    for i,row in enumerate(rows):
        need(isinstance(row,dict) and set(row)<={"pdf","heading"},"No sheet notes or captions")
        path=checked_ref(row["pdf"],folder)
        text=row.get("heading","")
        need(isinstance(text,str) and len(text)<=26 and text.isprintable() and
             len(text.split())<=3 and text.isascii() and
             fitz.get_text_length(text,fontname="tibo",fontsize=12)<=width,
             "Only a short panel marker or heading is allowed")
        data=path.read_bytes()
        # Native label outlines have no searchable PDF text. Consult their bound proof.
        proof=path.with_name("report.json")
        if path.name=="figure.pdf" and proof.is_file() and path.with_name("lettering.json").is_file():
            record=read(proof)
            letter=read(path.with_name("lettering.json"))
            need(record["outputs"]["figure.pdf"]==sha(data) and record["lettering"]==letter,
                 "Panel lettering evidence changed")
            need(not letter["review_for_caption"],"Resolve flagged panel text before publishing")
        need(not scan(data),"Panel contains possible explanatory prose; inspect the figure source")
        with fitz.open(stream=data,filetype="pdf") as doc:
            page=doc[0]
            need(page.get_bboxlog() and page.rotation==0,"Expected an upright, visible figure")
            h=width*page.rect.height/page.rect.width
            scaled=page.rect.width
        top=y+(21 if text else 0)
        prepared.append((data,text,top,h,scaled))
        y=top+h+26
    need(y<=4800 and (width+48)*y<=3600000,"Split very large sheets before rendering")
    with fitz.open() as doc:
        pg=doc.new_page(width=width+48,height=y-8)
        for data,text,top,h,_ in prepared:
            if text:
                pg.insert_text((24,top-11),text,fontname="tibo",fontsize=12,color=(.13,.16,.19))
            with fitz.open(stream=data,filetype="pdf") as d:
                pg.show_pdf_page(fitz.Rect(24,top,24+width,top+h),d,0)
        pdf=doc.tobytes(garbage=4,deflate=True,no_new_id=True)
    return pdf,[round(width/r[-1],6) for r in prepared]


def preview(pdf):
    import fitz
    with fitz.open(stream=pdf,filetype="pdf") as doc:
        return doc[0].get_pixmap(dpi=144,alpha=False).tobytes("png")


def web_sheet(png):
    return ('<!doctype html><meta charset="utf-8"><meta name="viewport" '
            'content="width=device-width,initial-scale=1"><title>Figure</title>'
            '<style>body{margin:0}img{display:block;width:100%;max-width:900px;margin:auto}</style>'
            '<img alt="Figure" src="data:image/png;base64,'+
            base64.b64encode(png).decode('ascii')+'">').encode()


def compose(args):
    target=args.out_dir
    need(not target.exists(),"Use a fresh page directory")
    layout=read(args.layout)
    pdf,scales=render(layout,args.layout.parent)
    need(not scan(pdf),"Long paragraph on the composed page")
    png=preview(pdf)
    files={"comparison.pdf":pdf,"page.png":png,"comparison.html":web_sheet(png)}
    record=dict(version=1,layout={"path":os.path.relpath(args.layout.resolve(),target.resolve()),
                                "sha256":sha(args.layout.read_bytes())},
                outputs={n:sha(data) for n,data in files.items()},scales=scales,
                whole_page_review_required=True)
    target.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as tmp:
        stage=Path(tmp)/"page"
        stage.mkdir()
        for n,data in files.items():
            (stage/n).write_bytes(data)
        (stage/"page.json").write_text(json.dumps(record,indent=2),encoding="utf8")
        stage.rename(target)
    return dict(status="pass",panels=len(scales),scales=scales,whole_page_review_required=True)


def verify(report, pdf=None):
    """Rebuild from pinned panels. Also catches text drawn as paths or raster overlays."""
    folder=report.parent
    if pdf is not None:
        need(not scan(pdf.read_bytes()),"Possible explanatory paragraph on final page")
        need(pdf.resolve()==(folder/"comparison.pdf").resolve(),"Unexpected delivery path")
    r=read(report)
    need(r.get("version")==1 and r.get("whole_page_review_required") is True,"Invalid whole-page proof")
    layout=checked_ref(r["layout"],folder)
    rebuilt,scales=render(read(layout),layout.parent)
    actual=(folder/"comparison.pdf").read_bytes()
    need(not scan(actual) and scales==r["scales"],"Unexpected text or changed panel scale")
    need(rebuilt==actual,"Delivery page differs from the rendered panels")
    png=preview(actual)
    files={"comparison.pdf":actual,"page.png":png,"comparison.html":web_sheet(png)}
    need(r["outputs"]=={name:sha(data) for name,data in files.items()} and
         all((folder/name).read_bytes()==data for name,data in files.items()),
         "PDF, preview or HTML is not the reviewed sheet")
    return dict(status="pass",panels=len(scales),whole_page_review_required=True)
