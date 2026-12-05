"""有圖片就使用，沒有圖片就回傳 None，讓版面改走文字備援。"""

from django.contrib.staticfiles import finders
from django.templatetags.static import static


def static_if_exists(relative_path):
    if not relative_path:
        return None
    if finders.find(relative_path):
        return static(relative_path)
    return None
