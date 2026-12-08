"""Reader-facing captions for daily Instagram posts."""
import re

_AYAH_RE = re.compile(r"^([1-9][0-9]{0,2}):([1-9][0-9]{0,2})$")
_CANONICAL_RE = re.compile(r"^(?:sahih-)?(bukhari|muslim):([1-9][0-9]{0,5})$")


def verified_collection_reference(canonical_id, display_reference, ayah_id=None):
    """Ensure the reader-facing caption references are single-line and match canonical IDs."""
    if ayah_id is not None:
        m_ayah = _AYAH_RE.fullmatch(str(ayah_id).strip())
        if not m_ayah or not (1 <= int(m_ayah.group(1)) <= 114):
            raise ValueError("INVALID_AYAH_REFERENCE")
    m_canon = _CANONICAL_RE.fullmatch(str(canonical_id or "").strip())
    if not m_canon or not isinstance(display_reference, str):
        raise ValueError("INVALID_HADITH_REFERENCE")
    ref = display_reference.strip()
    if not ref or "\n" in ref or "\r" in ref or len(ref) > 80:
        raise ValueError("INVALID_HADITH_REFERENCE")
    collection, number = m_canon.groups()
    expected_name = "Bukhari" if collection == "bukhari" else "Muslim"
    if expected_name.casefold() not in ref.casefold():
        raise ValueError("HADITH_COLLECTION_MISMATCH")
    if not re.search(rf"(?<!\d){re.escape(number)}(?!\d)", ref):
        raise ValueError("HADITH_NUMBER_MISMATCH")
    return ref


def concise_caption(message, ayah, hadith_reference):
    message = message.strip()
    ayah_str = str(ayah).strip()
    ref_str = str(hadith_reference).strip()
    if not ayah_str or "\n" in ayah_str or "\r" in ayah_str:
        raise ValueError("CAPTION_STYLE: invalid Quran ayah reference")
    if not ref_str or "\n" in ref_str or "\r" in ref_str:
        raise ValueError("CAPTION_STYLE: invalid Hadith reference")
    caption = f"{message}\n\nQuran {ayah_str} | {ref_str}"
    if (not message or len(message) > 450 or len(message.split()) > 60
            or any(mark in caption for mark in ("#", "＃", "?"))
            or "\n" in message or len(caption) > 650):
        raise ValueError("CAPTION_STYLE: use a short factual statement and verified references")
    return caption


def format_reader_caption(writer, quran, hadith):
    return concise_caption(writer["caption"], quran["id"], hadith["reference"])
