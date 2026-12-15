import re

_DIACRITICS = re.compile('[ً-ٰٟـ]')


def normalize_ar(value):
    """يوحّد النص العربي للبحث: يحذف التشكيل والتطويل ويوحّد الهمزات والياء والتاء المربوطة."""
    text = str(value or '').lower()
    text = _DIACRITICS.sub('', text)
    for src, dst in (('أ', 'ا'), ('إ', 'ا'), ('آ', 'ا'), ('ى', 'ي'), ('ة', 'ه')):
        text = text.replace(src, dst)
    return re.sub(r'\s+', ' ', text).strip()
