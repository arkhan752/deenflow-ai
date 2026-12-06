"""Conservative second signal for Roman Urdu editorial similarity.
Concept overlap may only upgrade PASS to HOLD, never relax an embedding HOLD.
Rules are developer-authored; not an independent semantic certification.
"""
import re
from supervised_semantic import classify
# Explicit phrases and domain-specific synonyms. Avoid generic 'madad', 'waqt',
# 'khayal', 'izzat' alone, which would hold almost all posts.
PATTERNS={
 "neighbours":r"\b(?:pados\w*|hamsay\w*|hamsai\w*)\b",
 "kinship":r"\b(?:rishtedar\w*|rishtedari|khandani talluq|sil[ae] rahmi)\b",
 "anger":r"\b(?:gh?uss[ae]\w*|narazgi ke lamhe|jazbaat tez|gusse mein|ghusse mein)\b",
 "private_charity":r"\b(?:zarooratmand\w*|tangdast\w*|khairat|sadaq[ae]h?)\b",
 "honesty":r"\b(?:sach bol\w*|sachai|ima?andaar guftagu|jhoot\w*)\b",
 "repentance":r"\b(?:tauba|maghfirat|Allah se maafi)\b",
 "trust":r"\b(?:amanat\w*|supurd kiya|bina (?:raza|ijazat) ke (?:use|kaam))\b",
 "prayer":r"\b(?:namaz\w*|salah)\b",
 "debt":r"\b(?:qarz\w*|udhar ki raqam|adaigi ki tareekh)\b",
 "hospitality":r"\b(?:mehman\w*|ghar ke musafir|ghar aane wale)\b",
 "speech":r"\b(?:zaban\w*|gheebat|peeth peeche|afwah\w*|neecha dikhane|tauheen)\b",
 "gratitude":r"\b(?:shukr\w*|nematon ki qadr)\b",
 "envy":r"\b(?:hasad|jalan|kisi ki kamyabi dekhkar)\b",
 "promise":r"\b(?:wada\w*|waad[ae]\w*|qabool kiye hue kaam)\b",
 "frugality":r"\b(?:fuzool kharch\w*|ghair zaroori kharidari|fazool kharidari)\b",
 "fasting":r"\b(?:roz[ae] ki|sehri|iftar)\b",
 "gentleness":r"\b(?:narmi|aahista lehje|tanhai mein izzat se mashwara)\b"
}
def concepts(text):
    if not isinstance(text,str) or not text or not text.isascii():raise ValueError("INVALID_ORIGINAL_PROSE")
    normalized=" ".join(text.casefold().split())
    return {key for key,pattern in PATTERNS.items() if re.search(pattern,normalized)}
def decide(score,review,hard,a,b):
    overlap=sorted(concepts(a)&concepts(b))
    decision=classify(score,review,hard," ".join(a.casefold().split())==" ".join(b.casefold().split()))
    if decision=="PASS" and overlap:decision="HOLD"
    return decision,overlap
