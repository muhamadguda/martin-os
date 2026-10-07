import unittest
from martin.desktop_tools import clipboard_event


class ClipboardPrivacy(unittest.TestCase):
    def test_text_and_unicode(self):
        text='A useful note\nمرحبا'
        self.assertEqual(clipboard_event(text.encode(), 'text/plain;charset=utf-8')['text'], text)

    def test_secrets_and_nontext_are_skipped(self):
        for data, types, state in [
            (b'sk-private-key', 'text/plain', 'data'),
            (b'ordinary text', 'text/plain\nx-kde-passwordManagerHint', 'data'),
            (b'ordinary text', 'text/plain', 'sensitive'),
            (b'ordinary text', 'image/png', 'data'),
            (b'\xff', 'text/plain', 'data'),
            (b'a'*20001, 'text/plain', 'data'),
        ]:
            with self.subTest(state=state, types=types):
                self.assertIsNone(clipboard_event(data,types,state))


if __name__ == '__main__':
    unittest.main()
