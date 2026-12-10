"""Spoken forms for Latin words passed to the Russian-only SSML model."""

import re
import xml.etree.ElementTree as ET


_WORDS = {
    "git": "гит", "github": "гитхаб", "windows": "виндоус", "desktop": "десктоп",
    "downloads": "даунлоудс", "pictures": "пикчерз", "opencode": "опенкод",
    "powershell": "пауэршел", "python": "пайтон", "voice": "войс",
    "users": "юзерс", "projects": "проджектс", "readme": "ридми",
}
_NAMES = dict(zip("abcdefghijklmnopqrstuvwxyz",
    "эй би си ди и эф джи эйч ай джей кей эл эм эн оу пи кью ар эс ти ю ви даблъю экс уай зэд".split(),
    strict=True))
_LETTERS = str.maketrans(dict(zip("abcdefghijklmnopqrstuvwxyz",
    "а б к д е ф г х и дж к л м н о п к р с т у в в кс й з".split(), strict=True)))
_SOUNDS = {"sh": "ш", "ch": "ч", "th": "т", "ph": "ф", "ck": "к", "ee": "и", "oo": "у", "qu": "кв"}
_LATIN = re.compile(r"[A-Za-z]+")


def _spoken(match: re.Match[str]) -> str:
    word = match.group()
    lower = word.lower()
    if lower in _WORDS:
        return _WORDS[lower]
    if word.isupper() or len(word) == 1:
        return "".join(_NAMES[ch] for ch in lower)
    return re.sub("|".join(_SOUNDS), lambda m: _SOUNDS[m.group()], lower).translate(_LETTERS)


def russian_ssml(ssml: str) -> str:
    root = ET.fromstring(ssml)
    changed = False
    for node in root.iter():
        for field in ("text", "tail"):
            original = getattr(node, field)
            if original and _LATIN.search(original):
                # Path separators must not fuse neighbouring names into one word.
                original = re.sub(r"(?<=[A-Za-z]):(?=[\\/])", "", original)
                original = re.sub(r"(?<=\w)[\\/]+(?=\w)", " ", original)
                setattr(node, field, _LATIN.sub(_spoken, original))
                changed = True
    return ET.tostring(root, encoding="unicode") if changed else ssml
