"""The canonical lexical normalization shared by indexed recall and OS search."""
import re
import unicodedata

def lexical(text):
    """Normalize Arabic marks/article; leave Latin words and numbers intact."""
    text = ''.join(c for c in unicodedata.normalize('NFKD', text)
                   if not unicodedata.combining(c) and c != 'ـ')
    tokens = re.findall(r'[^\W_]+', text.lower(), re.UNICODE)
    return ' '.join(t[2:] if t.startswith('ال') and len(t) > 4 else t for t in tokens)


STOP_WORDS = set('a an the and or of to in on for with is are was were be been it my i me do does did how what when where why which should can at from before after into am our its as this that you your'.split())
STOP_WORDS.update('في من على إلى الى عن ما ماذا متى اين أين كيف لماذا هل هو هي هذا هذه التي الذي ان أن او أو و يا'.split())


def fts_query(text):
    # Every token is a quoted literal, never an FTS operator. Bound expression size.
    tokens = list(dict.fromkeys(lexical(text).split()))
    content = [t for t in tokens if t not in STOP_WORDS]
    return ' OR '.join('"' + t + '"' for t in (content or tokens)[:64])


def pieces(text, size=800):
    """Bounded overlapping windows, preserving Markdown section boundaries."""
    for section in re.split(r'\n(?=#{1,6} )', text):
        section = section.strip()
        start = 0
        while start < len(section):
            end = min(start + size, len(section))
            if end < len(section):
                boundary = section.rfind(' ', start + size // 2, end)
                if boundary > start:
                    end = boundary
            yield section[start:end]
            if end == len(section):
                break
            overlap = max(start + 1, end - 100)
            boundary = section.find(' ', overlap, end)
            start = boundary + 1 if boundary >= 0 else end
