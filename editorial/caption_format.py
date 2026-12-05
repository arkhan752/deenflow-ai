"""Reader-facing caption for reviewed drafts, not a production publishing gate.
The original provider notices remain in the draft's source_credits and evidence.
Never treat this concise preview as sufficient legal attribution without review.
"""
def format_reader_caption(writer, quran, hadith):
    """Use already validated writer fields and verified evidence, never AI references."""
    parts = [
        writer["title"],
        writer["caption"],
        "Apni zindagi mein:",
        "\n".join("- " + action for action in writer["actions"]),
        writer["cta"],
        "Quran aur Hadith ke hawale:\n"
        + "- Quran: " + quran["id"] + "\n"
        + "- Hadith: " + hadith["reference"] + " (" + hadith["canonical_id"] + ")",
        "Asal zaraye:\n"
        + "Quran: Tanzil.net\n"
        + "Urdu Tarjuma: " + quran["attribution"] + " (" + quran["version"] + ")\n"
        + quran["source_url"] + "\n"
        + "Hadith: " + hadith["attribution"] + " (" + hadith["version"] + ")\n"
        + hadith["source_url"] + " | ID " + hadith["id"],
        " ".join(writer["hashtags"]),
    ]
    result = "\n\n".join(parts)
    if len(result) > 2200:
        raise ValueError("CAPTION_LENGTH_HOLD: shorten editorial copy; never truncate source credits")
    return result
