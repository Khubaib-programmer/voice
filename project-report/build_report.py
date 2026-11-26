#!/usr/bin/env python3
"""Build Vaani report DOCX and PDF from the Markdown source in this directory."""
from pathlib import Path
import re, subprocess, sys, textwrap
from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parent
MD = ROOT / 'Vaani_Project_Report.md'
DOCX = ROOT / 'Vaani_Project_Report.docx'
PDF = ROOT / 'Vaani_Project_Report.pdf'
ASSETS = ROOT / 'assets'
ASSETS.mkdir(exist_ok=True)
GREEN='174D38'; DEEP='103A2B'; PURPLE='8B5CF6'; BEIGE='E8DCC5'; WARM='FAF8F2'; DARK='242424'
FONT='/System/Library/Fonts/Supplemental/Arial.ttf'
BOLD='/System/Library/Fonts/Supplemental/Arial Bold.ttf'

def fill_cell(cell, color):
    tcPr=cell._tc.get_or_add_tcPr(); shd=OxmlElement('w:shd'); shd.set(qn('w:fill'),color); tcPr.append(shd)
def set_cell_margins(cell, top=75, start=85, bottom=75, end=85):
    tc=cell._tc; tcPr=tc.get_or_add_tcPr(); m=OxmlElement('w:tcMar')
    for side,val in [('top',top),('start',start),('bottom',bottom),('end',end)]:
        e=OxmlElement('w:'+side);e.set(qn('w:w'),str(val));e.set(qn('w:type'),'dxa');m.append(e)
    tcPr.append(m)
def page_field(paragraph):
    r=paragraph.add_run(); b=OxmlElement('w:fldChar');b.set(qn('w:fldCharType'),'begin'); i=OxmlElement('w:instrText');i.set(qn('xml:space'),'preserve');i.text=' PAGE '; e=OxmlElement('w:fldChar');e.set(qn('w:fldCharType'),'end');r._r.extend([b,i,e])
def add_inline(p, text, color=None):
    # Lightweight Markdown inline formatting and links, with safe plain text fallback.
    pat=re.compile(r'(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))')
    pos=0
    for m in pat.finditer(text):
        if m.start()>pos: p.add_run(text[pos:m.start()])
        token=m.group(0)
        if token.startswith('**'):
            r=p.add_run(token[2:-2]);r.bold=True
        elif token.startswith('`'):
            r=p.add_run(token[1:-1]);r.font.name='Courier New';r.font.size=Pt(8)
        else:
            mm=re.match(r'\[([^\]]+)\]\(([^)]+)\)',token); r=p.add_run(mm.group(1));r.underline=True;r.font.color.rgb=RGBColor(23,77,56)
            rid=p.part.relate_to(mm.group(2), RT.HYPERLINK, is_external=True)
            hyperlink=OxmlElement('w:hyperlink');hyperlink.set(qn('r:id'),rid)
            hyperlink.append(r._r);p._p.append(hyperlink)
        pos=m.end()
    if pos<len(text):p.add_run(text[pos:])

def wrap_draw(text, font, max_width, draw):
    words=text.split(); lines=[]; cur=''
    for w in words:
        test=(cur+' '+w).strip()
        if draw.textbbox((0,0),test,font=font)[2] <= max_width: cur=test
        else:
            if cur: lines.append(cur)
            cur=w
    if cur: lines.append(cur)
    return lines or ['']

def diagram_image(code, idx):
    d=ImageDraw.Draw(Image.new('RGB',(2,2)))
    normal=ImageFont.truetype(FONT,25); bold=ImageFont.truetype(BOLD,28); small=ImageFont.truetype(FONT,20)
    if 'erDiagram' in code:
        labels=['USER','id : string  (primary key)','email : string  (unique)','passwordHash : string','createdAt : datetime']
        w,h=1250,520; im=Image.new('RGB',(w,h),(250,248,242)); draw=ImageDraw.Draw(im)
        draw.rounded_rectangle((140,55,1110,460),radius=26,fill=(255,255,255),outline=(23,77,56),width=4)
        draw.rounded_rectangle((140,55,1110,130),radius=24,fill=(23,77,56))
        draw.text((180,76),labels[0],font=bold,fill='white')
        y=165
        for line in labels[1:]: draw.text((205,y),line,font=normal,fill=(36,36,36)); y+=62
        out=ASSETS/f'diagram-{idx}.png'; im.save(out); return out
    # Render actual Mermaid edges as relation cards; this preserves branches and edge labels.
    edges=[]; labels={}
    pat=re.compile(r'([A-Za-z0-9_]+)(?:\[([^\]]+)\])?\s*-->\s*(?:\|([^|]+)\|)?\s*([A-Za-z0-9_]+)(?:\[([^\]]+)\])?')
    for line in code.splitlines():
        for nm in re.finditer(r'([A-Za-z0-9_]+)\[([^\]]+)\]',line): labels[nm.group(1)]=nm.group(2).strip()
        for nm in re.finditer(r'([A-Za-z0-9_]+)\{([^}]+)\}',line): labels[nm.group(1)]=nm.group(2).strip()
        m=pat.search(line)
        if not m: continue
        a,al,edge,b,bl=m.groups()
        if al: labels[a]=al.strip()
        if bl: labels[b]=bl.strip()
        edges.append((a,b,(edge or '').strip()))
    if not edges: edges=[('Vaani','System','')]; labels={'Vaani':'Vaani','System':'System workflow'}
    w=1500; row_h=100; top=36; height=top*2+row_h*len(edges)
    im=Image.new('RGB',(w,height),(250,248,242)); draw=ImageDraw.Draw(im)
    nodefont=ImageFont.truetype(FONT,23); edgefont=ImageFont.truetype(BOLD,19)
    for i,(a,b,edge) in enumerate(edges):
        y=top+i*row_h; draw.rounded_rectangle((24,y,1476,y+78),radius=16,fill=(255,255,255),outline=(23,77,56),width=3)
        left=labels.get(a,a); right=labels.get(b,b)
        # Keep the relationship labels concise while retaining the node names.
        left_lines=wrap_draw(left,nodefont,480,draw); right_lines=wrap_draw(right,nodefont,480,draw)
        draw.text((48,y+24),left_lines[0],font=nodefont,fill=(16,58,43))
        draw.line((565,y+39,925,y+39),fill=(139,92,246),width=5)
        draw.polygon([(925,y+39),(908,y+29),(908,y+49)],fill=(139,92,246))
        if edge:
            eb=draw.textbbox((0,0),edge,font=edgefont); ew=eb[2]
            draw.rounded_rectangle((745-ew//2-15,y+3,745+ew//2+15,y+31),radius=7,fill=(232,220,197))
            draw.text((745-ew//2,y+5),edge,font=edgefont,fill=(36,36,36))
        draw.text((960,y+24),right_lines[0],font=nodefont,fill=(16,58,43))
    out=ASSETS/f'diagram-{idx}.png'; im.save(out); return out

def main():
    text=MD.read_text(encoding='utf-8').splitlines()
    doc=Document(); sec=doc.sections[0]
    sec.page_width=Inches(8.27);sec.page_height=Inches(11.69)
    sec.top_margin=Inches(.72);sec.bottom_margin=Inches(.68);sec.left_margin=Inches(.78);sec.right_margin=Inches(.78)
    styles=doc.styles
    styles['Normal'].font.name='Arial';styles['Normal']._element.rPr.rFonts.set(qn('w:eastAsia'),'Arial');styles['Normal'].font.size=Pt(9.5);styles['Normal'].font.color.rgb=RGBColor(36,36,36)
    styles['Normal'].paragraph_format.space_after=Pt(5);styles['Normal'].paragraph_format.line_spacing=1.08
    for nm,size,col in [('Title',28,GREEN),('Heading 1',19,GREEN),('Heading 2',14,DEEP),('Heading 3',11,PURPLE)]:
        st=styles[nm];st.font.name='Arial';st._element.rPr.rFonts.set(qn('w:eastAsia'),'Arial');st.font.size=Pt(size);st.font.bold=True;st.font.color.rgb=RGBColor.from_string(col)
        st.paragraph_format.space_before=Pt(12 if nm!='Title' else 8);st.paragraph_format.space_after=Pt(6);st.paragraph_format.keep_with_next=True
    header=sec.header.paragraphs[0];header.text='VAANI  |  AI VOICE TRANSLATOR                                      PROJECT REPORT';header.style='Caption';header.runs[0].font.color.rgb=RGBColor.from_string(GREEN);header.runs[0].font.size=Pt(8)
    footer=sec.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER;footer.add_run('Vaani — AI Voice Translator     •     ');page_field(footer)
    # Source parser
    i=0; in_code=False; code=[]; diagram_count=0; title_seen=False
    while i<len(text):
        raw=text[i]; s=raw.strip()
        if s.startswith('```'):
            if not in_code:
                in_code=True; code=[]; code_kind=s[3:].strip()
            else:
                in_code=False; content='\n'.join(code)
                if code_kind=='mermaid':
                    diagram_count+=1; p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.add_run().add_picture(str(diagram_image(content,diagram_count)),width=Inches(6.45))
                else:
                    p=doc.add_paragraph();p.paragraph_format.left_indent=Inches(.18);p.paragraph_format.right_indent=Inches(.12)
                    r=p.add_run(content);r.font.name='Courier New';r.font.size=Pt(7.4);r.font.color.rgb=RGBColor.from_string(DEEP)
                i+=1;continue
            i+=1;continue
        if in_code: code.append(raw);i+=1;continue
        if not s or s=='---': i+=1;continue
        # Markdown table
        if s.startswith('|'):
            rows=[]
            while i<len(text) and text[i].strip().startswith('|'):
                cells=[c.strip() for c in text[i].strip().strip('|').split('|')]
                if not all(re.fullmatch(r':?-{3,}:?',c.replace(' ','')) for c in cells): rows.append(cells)
                i+=1
            if rows:
                cols=max(map(len,rows));table=doc.add_table(rows=0,cols=cols);table.alignment=WD_TABLE_ALIGNMENT.CENTER;table.autofit=True
                table.style='Table Grid'
                for ri,row in enumerate(rows):
                    cells=table.add_row().cells
                    for ci in range(cols):
                        val=row[ci] if ci<len(row) else '';cell=cells[ci];cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER;set_cell_margins(cell)
                        if ri==0:fill_cell(cell,GREEN)
                        elif ri%2==0:fill_cell(cell,'F2F0E8')
                        p=cell.paragraphs[0];p.paragraph_format.space_after=Pt(1);p.paragraph_format.line_spacing=1.0
                        add_inline(p,val)
                        for run in p.runs:
                            run.font.size=Pt(7.5)
                            if ri==0:run.bold=True;run.font.color.rgb=RGBColor(255,255,255)
                doc.add_paragraph().paragraph_format.space_after=Pt(1)
            continue
        if s.startswith('#'):
            level=len(s)-len(s.lstrip('#')); heading=s[level:].strip()
            if level==1 and heading=='VAANI — AI Voice Translator':
                p=doc.add_paragraph(style='Title');p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.add_run(heading)
            elif level==2 and heading=='Design, Implementation, Dataset, Evaluation and Deployment Report':
                p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;r=p.add_run(heading);r.bold=True;r.font.size=Pt(15);r.font.color.rgb=RGBColor.from_string(DEEP)
            else:
                if heading=='Abstract': doc.add_page_break()
                doc.add_heading(heading,level=min(3,max(1,level-1)))
            i+=1;continue
        # blockquote
        if s.startswith('>'):
            p=doc.add_paragraph();p.paragraph_format.left_indent=Inches(.25);p.paragraph_format.right_indent=Inches(.2)
            p.paragraph_format.space_before=Pt(4);p.paragraph_format.space_after=Pt(8)
            add_inline(p,s.lstrip('> ').strip())
            for r in p.runs:r.italic=True;r.font.color.rgb=RGBColor.from_string(DEEP)
            i+=1;continue
        if re.match(r'^\d+\.\s',s):
            p=doc.add_paragraph();p.paragraph_format.left_indent=Inches(.28);p.paragraph_format.first_line_indent=Inches(-.25)
            n,body=re.match(r'^(\d+)\.\s*(.*)$',s).groups();p.add_run(n+'.  ');add_inline(p,body);i+=1;continue
        if s.startswith('- '):
            p=doc.add_paragraph(style='List Bullet');add_inline(p,s[2:]);i+=1;continue
        p=doc.add_paragraph();add_inline(p,s)
        i+=1
    # Cover separation after title/subtitle/front matter ends at abstract heading: cover is formed from top matter.
    doc.core_properties.title='Vaani — AI Voice Translator: Project Report'
    doc.core_properties.subject='Design, implementation, dataset, evaluation and deployment report'
    doc.core_properties.author='Vaani project team'
    doc.save(DOCX)
    # Export PDF with LibreOffice's headless conversion. This creates the requested deliverable at the exact path.
    out=ROOT/'.qa'/'lo';out.mkdir(parents=True,exist_ok=True)
    soffice='/Users/wamiq/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override/soffice'
    result=subprocess.run([soffice,'--headless','--convert-to','pdf','--outdir',str(out),str(DOCX)],capture_output=True,text=True)
    generated=out/(DOCX.stem+'.pdf')
    if result.returncode or not generated.exists():
        print(result.stdout,result.stderr,file=sys.stderr);raise SystemExit('LibreOffice PDF export failed')
    generated.replace(PDF)
    print(f'Generated {DOCX} and {PDF}; rendered {diagram_count} diagrams.')
if __name__=='__main__': main()
