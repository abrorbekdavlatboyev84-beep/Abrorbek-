"""V3 utilities: safe office file creation, native system readings and download helpers."""
import csv, ctypes, datetime, html, io, os, re, shutil, threading, zipfile
from pathlib import Path

def xml(text):
    # XML 1.0 does not allow control characters.
    return html.escape(''.join(c for c in str(text) if c in '\t\n\r' or (ord(c)>=32 and ord(c) not in (65534,65535))),quote=True)
def zip_files(items):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:
        for name,data in items.items():z.writestr(name,data)
    return b.getvalue()
def docx(title,content):
    ns='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    header='<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    def p(t,bold=False,size=24):
        return '<w:p><w:pPr><w:spacing w:after="140"/></w:pPr><w:r><w:rPr>'+('<w:b/>' if bold else '')+f'<w:sz w:val="{size}"/></w:rPr><w:t xml:space="preserve">{xml(t)}</w:t></w:r></w:p>'
    body=p(title,True,34)+''.join(p(line) for line in content.splitlines())
    return zip_files({
      '[Content_Types].xml':header+'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
      '_rels/.rels':header+'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
      'word/document.xml':header+f'<w:document xmlns:w="{ns}"><w:body>{body}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134"/></w:sectPr></w:body></w:document>'
    })
def columns(n):
    s=''
    while n:n,r=divmod(n-1,26);s=chr(65+r)+s
    return s
def xlsx(title,content):
    # Treat string cells as literal text (including =, +, - prefixes); no formulas are executed.
    delimiter='\t' if '\t' in content else ';' if ';' in content and ';' in content.splitlines()[0] else ','
    raw=list(csv.reader(io.StringIO(content),delimiter=delimiter))
    if not raw:raise ValueError("Jadval bo'sh.")
    if len(raw)>1000 or max(map(len,raw))>50:raise ValueError("Jadval: ko'pi bilan 1000 qator va 50 ustun.")
    rows=[]
    for i,row in enumerate(raw,1):
        cells=[]
        for j,value in enumerate(row,1):
            addr=columns(j)+str(i)
            if i>1 and re.fullmatch(r"-?(0|[1-9]\d*)(\.\d+)?",value) and len(value)<16:
                cells.append(f'<c r="{addr}" s="0"><v>{value}</v></c>')
            else:cells.append(f'<c r="{addr}" s="{1 if i==1 else 0}" t="inlineStr"><is><t xml:space="preserve">{xml(value)}</t></is></c>')
        rows.append(f'<row r="{i}">{"".join(cells)}</row>')
    h='<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    m='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    sheetname=re.sub(r'[\\/:?*\[\]]','_',title)[:31].strip("'") or 'Jadval'
    return zip_files({
      '[Content_Types].xml':h+'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>',
      '_rels/.rels':h+'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
      'xl/workbook.xml':h+f'<workbook xmlns="{m}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="{xml(sheetname)}" sheetId="1" r:id="rId1"/></sheets></workbook>',
      'xl/_rels/workbook.xml.rels':h+'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>',
      'xl/styles.xml':h+f'<styleSheet xmlns="{m}"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF164E63"/><bgColor indexed="64"/></patternFill></fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="2"><xf fontId="0" fillId="0" borderId="0" xfId="0"/><xf fontId="1" fillId="2" borderId="0" xfId="0" applyFill="1" applyFont="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>',
      'xl/worksheets/sheet1.xml':h+f'<worksheet xmlns="{m}"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols><col min="1" max="{max(map(len,raw))}" width="22" customWidth="1"/></cols><sheetData>{"".join(rows)}</sheetData></worksheet>'
    })

def pdf(title,content):
    # Small, dependency-free PDF for Latin-script Uzbek; optional ReportLab for broader Unicode.
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
        paths=[Path(os.environ.get('SystemRoot','C:/Windows'))/'Fonts'/'arial.ttf',Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')]
        font=next((p for p in paths if p.is_file()),None)
        if font:
            pdfmetrics.registerFont(TTFont('AbrorFont',str(font)))
            styles=getSampleStyleSheet()
            for style in ('Title','BodyText'):styles[style].fontName='AbrorFont'
            out=io.BytesIO()
            story=[Paragraph(xml(title),styles['Title']),Spacer(1,12)]
            for line in content.splitlines():story.extend([Paragraph(xml(line) or ' ',styles['BodyText']),Spacer(1,5)])
            SimpleDocTemplate(out,pagesize=A4,leftMargin=50,rightMargin=50,topMargin=50,bottomMargin=50).build(story)
            return out.getvalue()
    except ImportError:pass
    import textwrap
    def esc(t):
        t=t.replace('ʻ',"'").replace('ʼ',"'").replace('‘',"'").replace('’',"'")
        try:b=t.encode('cp1252')
        except UnicodeEncodeError:raise ValueError("Bu PDF uchun Unicode qo'shimchasi kerak. SETUP_OPTIONAL.bat ni ishga tushiring yoki DOCX tanlang.")
        return b.replace(b'\\',b'\\\\').replace(b'(',b'\\(').replace(b')',b'\\)')
    lines=[]
    for line in (title+'\n'+content).splitlines():lines.extend(textwrap.wrap(line,88,replace_whitespace=False) or [''])
    pages=[lines[i:i+49] for i in range(0,len(lines),49)]
    obj=[b'<< /Type /Catalog /Pages 2 0 R >>',b'',b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>']
    kids=[]
    for page in pages:
        page_id=len(obj)+1;stream_id=page_id+1;kids.append(f'{page_id} 0 R')
        stream=b'BT /F1 11 Tf 48 790 Td 15 TL '+b' '.join(b'('+esc(line)+b') Tj T*' for line in page)+b' ET'
        obj.extend([f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents {stream_id} 0 R >>'.encode(),b'<< /Length '+str(len(stream)).encode()+b' >>\nstream\n'+stream+b'\nendstream'])
    obj[1]=f'<< /Type /Pages /Count {len(kids)} /Kids [{" ".join(kids)}] >>'.encode()
    out=bytearray(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n');offsets=[0]
    for i,o in enumerate(obj,1):offsets.append(len(out));out.extend(f'{i} 0 obj\n'.encode()+o+b'\nendobj\n')
    xref=len(out);out.extend(f'xref\n0 {len(offsets)}\n0000000000 65535 f \n'.encode())
    for off in offsets[1:]:out.extend(f'{off:010d} 00000 n \n'.encode())
    out.extend(f'trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode())
    return bytes(out)

FILE_TYPES={'docx':'application/vnd.openxmlformats-officedocument.wordprocessingml.document','xlsx':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet','pdf':'application/pdf','txt':'text/plain','md':'text/markdown','csv':'text/csv','py':'text/plain','cpp':'text/plain','js':'text/plain','html':'text/plain','css':'text/plain','json':'text/plain','sql':'text/plain'}
def make_file(body):
    title=body.get('title');content=body.get('content');fmt=body.get('format')
    if fmt not in FILE_TYPES:raise ValueError("Noma'lum fayl turi.")
    if not isinstance(title,str) or not title.strip() or len(title)>100:raise ValueError("Fayl nomi 1–100 belgi.")
    if not isinstance(content,str) or not content.strip() or len(content)>50000:raise ValueError("Matn 1–50 000 belgi.")
    name=re.sub(r'[^\w .-]','_',title,flags=re.UNICODE).strip(' .')[:80] or 'ABROR_AI'
    if name.split('.')[0].upper() in {'CON','PRN','AUX','NUL','COM1','LPT1'}:name='ABROR_'+name
    if name.lower().endswith('.'+fmt):name=name[:-(len(fmt)+1)]
    if fmt=='csv':
        buf=io.StringIO();writer=csv.writer(buf)
        for row in csv.reader(io.StringIO(content)):
            writer.writerow([("'"+v) if v.lstrip().startswith(('=','+','@','-')) and not re.fullmatch(r"-?\d+(\.\d+)?",v.strip()) else v for v in row])
        data=buf.getvalue().encode('utf-8-sig')
    else:data={'docx':docx,'xlsx':xlsx,'pdf':pdf}[fmt](title,content) if fmt in ('docx','xlsx','pdf') else content.encode('utf-8')
    return name+'.'+fmt,FILE_TYPES[fmt],data

CPU_LOCK=threading.Lock()
CPU_LAST=None
def sys_metrics():
    global CPU_LAST
    ram_total=ram_used=None;cpu=None
    try:
        if os.name=='nt':
            from ctypes import wintypes
            class Memory(ctypes.Structure):
                _fields_=[('length',wintypes.DWORD),('load',wintypes.DWORD)]+[(x,ctypes.c_ulonglong) for x in ('total','avail','page','availpage','virt','availvirt','extended')]
            mem=Memory();mem.length=ctypes.sizeof(mem)
            k=ctypes.WinDLL('kernel32',use_last_error=True)
            if k.GlobalMemoryStatusEx(ctypes.byref(mem)):ram_total=mem.total;ram_used=mem.total-mem.avail
            idle,kernel,user=wintypes.FILETIME(),wintypes.FILETIME(),wintypes.FILETIME()
            if k.GetSystemTimes(ctypes.byref(idle),ctypes.byref(kernel),ctypes.byref(user)):
                v=lambda t:(t.dwHighDateTime<<32)|t.dwLowDateTime
                sample=(v(kernel)+v(user),v(idle))
            else:sample=None
        else:
            mem=dict((line.split(':',1)[0],int(line.split()[1])*1024) for line in Path('/proc/meminfo').read_text().splitlines() if ':' in line and len(line.split())>=2 and line.split()[1].isdigit())
            ram_total=mem.get('MemTotal');ram_used=ram_total-mem.get('MemAvailable',0) if ram_total else None
            values=list(map(int,Path('/proc/stat').read_text().splitlines()[0].split()[1:9]));sample=(sum(values),values[3]+values[4])
        if sample:
            with CPU_LOCK:
                if CPU_LAST and sample[0]>CPU_LAST[0]:cpu=max(0,min(100,100*(1-(sample[1]-CPU_LAST[1])/(sample[0]-CPU_LAST[0]))))
                CPU_LAST=sample
    except Exception:pass
    disk=shutil.disk_usage(Path.home())
    return {'cpu':round(cpu,1) if cpu is not None else None,'ram_total':ram_total,'ram_used':ram_used,'disk_total':disk.total,'disk_used':disk.used,'disk_free':disk.free}
