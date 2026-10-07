"""Read-only, bounded local-file previews; no indexing or agent requests."""
import hashlib
import json
import mimetypes
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile
from martin.staging_shelf import file_path

TEXT={'.txt','.md','.log','.json','.jsonl','.csv','.py','.js','.ts','.tsx','.jsx','.qml','.yaml','.yml','.toml','.ini','.conf','.html','.css','.xml','.sh','.rs','.go','.c','.h','.cpp','.sql','.env'}


def cache():
    root=Path.home()/'.cache/martin/os/peek';root.mkdir(parents=True,exist_ok=True,mode=0o700)
    if root.is_symlink():raise ValueError('Preview cache is unavailable.')
    existing=sorted((p for p in root.glob('*.png') if re.fullmatch(r'[a-f0-9]{64}\.png',p.name)),key=lambda p:p.stat().st_mtime,reverse=True)
    for p in existing[60:]:p.unlink(missing_ok=True)
    return root


def pdf(path,page,info):
    if info.st_size>50_000_000:raise ValueError('This PDF is too large for inline preview. Open it in its default app.')
    metadata=subprocess.check_output(['pdfinfo',str(path)],text=True,stderr=subprocess.DEVNULL,timeout=4)
    count=re.search(r'^Pages:\s+(\d+)',metadata,re.M)
    pages=int(count.group(1)) if count else 1
    if type(page) is not int or not 1<=page<=pages:raise ValueError('Choose an existing PDF page.')
    key=hashlib.sha256((str(path)+':'+str(info.st_mtime_ns)+':'+str(info.st_size)+':'+str(info.st_ino)+':'+str(info.st_ctime_ns)+':'+str(page)).encode()).hexdigest()
    root=cache();target=root/(key+'.png')
    if not target.exists():
        with tempfile.TemporaryDirectory(prefix='render-',dir=root) as temporary:
            prefix=Path(temporary)/'page'
            subprocess.run(['pdftoppm','-f',str(page),'-l',str(page),'-singlefile','-scale-to','1600','-png',str(path),str(prefix)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=7)
            os.replace(prefix.with_suffix('.png'),target)
    return dict(kind='pdf',image=target.as_uri(),page=page,pages=pages,body='',truncated=False)


def preview(request):
    path=Path(file_path(request.get('uri')));info=path.stat();mime=mimetypes.guess_type(path)[0] or 'application/octet-stream'
    value=dict(ok=True,uri=path.as_uri(),name=path.name or str(path),path=str(path),bytes=info.st_size,modified=info.st_mtime,mime=mime,image='',body='',truncated=False,page=1,pages=1)
    if path.is_dir():
        entries=[]
        with os.scandir(path) as stream:
            for item in stream:
                entries.append((item.name,item.is_dir(follow_symlinks=False)))
                if len(entries)>200:break
        value.update(kind='folder',body='\n'.join(('▸ ' if folder else '  ')+name for name,folder in sorted(entries[:200],key=lambda i:(not i[1],i[0].casefold()))),truncated=len(entries)>200)
    elif path.suffix.lower()=='.pdf':value.update(pdf(path,request.get('page',1),info))
    elif mime.startswith('image/'):
        if info.st_size>30_000_000:raise ValueError('This image is too large for inline preview. Open it in its default app.')
        value.update(kind='image',image=path.as_uri())
    elif mime.startswith(('audio/','video/')):value.update(kind='audio' if mime.startswith('audio/') else 'video',media=path.as_uri())
    elif path.suffix.lower() in ('.zip','.epub','.jar','.docx','.xlsx','.pptx'):
        if info.st_size>100_000_000:raise ValueError('This archive is too large for inline preview. Open it in its default app.')
        with zipfile.ZipFile(path) as archive:
            entries=archive.infolist();value.update(kind='archive',body='\n'.join(i.filename+'  ·  '+str(i.file_size)+' bytes' for i in entries[:200]),truncated=len(entries)>200,entries=len(entries))
    else:
        with path.open('rb') as stream:raw=stream.read(64001)
        if raw.startswith((b'\xff\xfe',b'\xfe\xff')):body=raw[:64000].decode('utf-16',errors='replace');text=True
        else:
            text=path.suffix.lower() in TEXT or mime.startswith('text/') or (b'\0' not in raw[:4096] and all(b in (9,10,13) or b>=32 for b in raw[:4096]))
            body=raw[:64000].decode('utf-8-sig',errors='replace') if text else 'Binary file · open it in its default app to inspect its contents.'
        value.update(kind='text' if text else 'binary',body=body,truncated=text and len(raw)>64000)
    return value


def main():
    try:
        raw=sys.stdin.read(16001)
        if len(raw)>16000:raise ValueError('Preview request is too large.')
        request=json.loads(raw or '{}')
        if not isinstance(request,dict):raise ValueError('Invalid preview request.')
        value=preview(request)
    except (ValueError,OSError,TypeError,KeyError,zipfile.BadZipFile,subprocess.SubprocessError) as error:value=dict(ok=False,text=str(error))
    print(json.dumps(value,ensure_ascii=False))


if __name__=='__main__':main()
