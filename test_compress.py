import random
import tempfile
import unittest
from pathlib import Path

import engine


class CompressionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.src = Path(folder.name) / 'Hồ sơ.pdf'
        with engine.pdf.open() as doc:
            page = doc.new_page(width=216, height=216)
            pixels = random.Random(42).randbytes(900 * 900 * 3)
            image = engine.pdf.Pixmap(engine.pdf.csRGB, 900, 900, pixels, False)
            page.insert_image(page.rect, stream=image.tobytes('jpeg', jpg_quality=95))
            page.insert_text((20, 30), 'TaxPDF', render_mode=3)
            page.set_rotation(90)
            doc.new_page().insert_text((25, 50), 'Second page')
            doc.save(self.src)

    def test_levels(self):
        original = self.src.read_bytes()
        sizes = [len(original)]
        for level in ('Cao', 'Trung Bình', 'Thấp nhất'):
            dest = self.src.with_name(level + '.pdf')
            progress = []
            before, after = engine.compress(self.src, dest, level,
                                            lambda i,n: progress.append((i,n)))
            self.assertEqual(progress[-1], (5,5))
            self.assertIn((3,5), progress)
            self.assertEqual(before, len(original))
            self.assertEqual(after, dest.stat().st_size)
            self.assertLess(after, sizes[-1])
            sizes.append(after)
            with engine.opened(dest) as doc:
                self.assertEqual(len(doc), 2)
                self.assertEqual(doc[0].rotation, 90)
                self.assertTrue(doc[0].get_images())
                self.assertTrue(doc[0].get_pixmap().width)
                if level == 'Thấp nhất':
                    self.assertLess(after, before/10)
                self.assertEqual(doc[0].get_text().strip(), 'TaxPDF')
                self.assertEqual(doc[1].get_text().strip(), 'Second page')
        self.assertEqual(self.src.read_bytes(), original)

    def test_cancel_and_overwrite(self):
        def cancel(step, total):
            if 0 < step < total:
                raise InterruptedError

        with self.assertRaises(FileExistsError):
            engine.compress(self.src, self.src, 'Cao', cancel)
        with self.assertRaises(InterruptedError):
            engine.compress(self.src, self.src.with_name('out.pdf'), 'Cao', cancel)
        self.assertEqual(list(self.src.parent.iterdir()), [self.src])

    def test_shared_black_and_white_scan(self):
        source = self.src.with_name('mono.pdf')
        dest = self.src.with_name('mono-small.pdf')
        with engine.pdf.open() as doc:
            page = doc.new_page(width=360, height=360)
            xref = doc.get_new_xref()
            doc.update_object(xref, '<</Type/XObject/Subtype/Image/Width 1600/Height 1600'
                                    '/ColorSpace/DeviceGray/BitsPerComponent 1>>')
            doc.update_stream(xref, (b'\x00'*100+b'\xff'*100)*1600, compress=False)
            page.insert_image(page.rect, xref=xref)
            page = doc.new_page(width=360, height=360)
            page.insert_image(page.rect, xref=xref)
            doc.save(source)
        before, after = engine.compress(source, dest, 'Thấp nhất', lambda *args: None)
        self.assertLess(after, before/10)
        with engine.opened(dest) as doc:
            for page in doc:
                image = page.get_pixmap()
                self.assertEqual(image.pixel(50,50), (0,0,0))
                self.assertEqual(image.pixel(300,50), (255,255,255))
                self.assertEqual(page.get_images()[0][4], 1)


if __name__ == '__main__':
    unittest.main()
