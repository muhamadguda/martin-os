"""Actual read-only preview decoding and bounds."""
import base64
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
from martin import file_peek as P


def make_pdf(path,pages=1):
    objects=[b'<< /Type /Catalog /Pages 2 0 R >>',b'',b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>'];kids=[]
    for page in range(pages):
        pageid=len(objects)+1;streamid=pageid+1;kids.append(f'{pageid} 0 R')
        objects.append(f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Resources << /Font << /F1 3 0 R >> >> /Contents {streamid} 0 R >>'.encode())
        stream=f'BT /F1 20 Tf 30 100 Td (Martin peek {page+1}) Tj ET'.encode()
        objects.append(f'<< /Length {len(stream)} >>\nstream\n'.encode()+stream+b'\nendstream')
    objects[1]=f'<< /Type /Pages /Kids [{" ".join(kids)}] /Count {pages} >>'.encode()
    content=b'%PDF-1.4\n';offsets=[0]
    for i,obj in enumerate(objects,1):offsets.append(len(content));content+=str(i).encode()+b' 0 obj\n'+obj+b'\nendobj\n'
    xref=len(content);count=len(objects)+1;content+=f'xref\n0 {count}\n0000000000 65535 f \n'.encode()+b''.join(f'{offset:010} 00000 n \n'.encode() for offset in offsets[1:])+f'trailer\n<< /Size {count} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode();path.write_bytes(content)



class Peek(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.env=patch.dict(os.environ,HOME=str(self.root));self.env.start();self.addCleanup(self.env.stop)
    def inspect(self,path,**kw):return P.preview(dict(uri=path.as_uri(),**kw))
    def test_text_is_bounded_and_unchanged(self):
        path=self.root/'note.txt';body='مرحبا\n'*20000;path.write_text(body)
        value=self.inspect(path);self.assertTrue(value['truncated']);self.assertLessEqual(len(value['body'].encode()),64003);self.assertEqual(path.read_text(),body)
    def test_zip_lists_without_extraction(self):
        path=self.root/'bundle.zip'
        with zipfile.ZipFile(path,'w') as archive:archive.writestr('../escape.txt','original')
        value=self.inspect(path);self.assertEqual(value['kind'],'archive');self.assertIn('../escape.txt',value['body']);self.assertFalse((self.root/'escape.txt').exists())
    def test_pdf_renders_a_real_page_and_validates_page_bounds(self):
        path=self.root/'preview.pdf';make_pdf(path);before=path.read_bytes();value=self.inspect(path)
        self.assertEqual(value['kind'],'pdf');self.assertEqual(value['pages'],1);self.assertTrue(Path(P.file_path(value['image'])).exists());self.assertEqual(path.read_bytes(),before)
        with self.assertRaises(ValueError):self.inspect(path,page=2)
    def test_binary_and_folder_previews(self):
        path=self.root/'data.bin';path.write_bytes(b'\0\x01\x02');self.assertEqual(self.inspect(path)['kind'],'binary')
        self.assertEqual(self.inspect(self.root)['kind'],'folder')
    def test_nonlocal_missing_and_pipe_rejected(self):
        for uri in ['https://example.com/a',(self.root/'missing').as_uri()]:
            with self.assertRaises((ValueError,OSError)):P.preview(dict(uri=uri))
        path=self.root/'pipe';os.mkfifo(path)
        with self.assertRaises(ValueError):self.inspect(path)

if __name__=='__main__':unittest.main()
