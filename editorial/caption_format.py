"""Reader-facing captions for daily Instagram posts."""


def concise_caption(message, ayah, hadith_reference):
    message = message.strip()
    caption = f"{message}\n\nQuran {ayah} | {hadith_reference}"
    if (not message or len(message) > 450 or len(message.split()) > 60
            or any(mark in caption for mark in ("#", "＃", "?"))
            or "\n" in message or len(caption) > 650):
        raise ValueError("CAPTION_STYLE: use a short factual statement and verified references")
    return caption


def format_reader_caption(writer, quran, hadith):
    return concise_caption(writer["caption"], quran["id"], hadith["reference"])
