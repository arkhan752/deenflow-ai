"""Read-only current source verification; separate records, not a religious pair.
No text leaves the runner; do not approve relationships from connectivity."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"research"))
from verbatim_source import quran,hadith
from source_common import SourceError,RightsBlocked
def check(kind):
    if kind=="quran":
        r=quran(1,1)
        if r["id"]!="1:1" or not r["source_notice"] or r["publishable"] is not False:raise SourceError("Quran verification mismatch")
    elif kind=="hadith":
        r=hadith("2962")
        if r["id"]!="2962" or r["grade"]!="صحيح" or not r["source_notice"] or r["publishable"] is not False:raise SourceError("Hadith verification mismatch")
    else:raise SourceError("Unknown source")
    print("PHASE9_CURRENT_SOURCE_PASS "+kind+" "+r["version"]+"; independent record only, no pair approval")
if __name__=="__main__":
    try:check(sys.argv[1])
    except (SourceError,RightsBlocked):sys.exit("HOLD: current official source check failed; no publishing or source text logged")
    except Exception:sys.exit("HOLD: unexpected source verification error")
