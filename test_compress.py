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
            before, after = engine.compress(self.src, dest, level, lambda *args: None)
            self.assertEqual(before, len(original))
            self.assertEqual(after, dest.stat().st_size)
            self.assertLess(after, sizes[-1])
            sizes.append(after)
            with engine.opened(dest) as doc:
                self.assertEqual(len(doc), 2)
                self.assertEqual(doc[0].rotation, 90)
                self.assertTrue(doc[0].get_images())
                self.assertEqual(doc[0].get_text().strip(), 'TaxPDF')
                self.assertEqual(doc[1].get_text().strip(), 'Second page')
        self.assertEqual(self.src.read_bytes(), original)

    def test_cancel_and_overwrite(self):
        def cancel(step, total):
            if step == total:
                raise InterruptedError

        with self.assertRaises(FileExistsError):
            engine.compress(self.src, self.src, 'Cao', cancel)
        with self.assertRaises(InterruptedError):
            engine.compress(self.src, self.src.with_name('out.pdf'), 'Cao', cancel)
        self.assertEqual(list(self.src.parent.iterdir()), [self.src])


if __name__ == '__main__':
    unittest.main()
