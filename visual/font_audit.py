"""Check font cmap coverage against the pinned full Tanzil dataset; no text logged."""
import json,sys
from pathlib import Path
from fontTools.ttLib import TTFont
from renderer import ROOT,font_info,sha
sys.path.insert(0,str(ROOT/"research"))
from quran_source import load_tanzil
def main():
    rows,_=load_tanzil()
    chars={ord(c) for text in rows.values() for c in text if c not in " \n\r\t"}
    candidates=[font_info("arabic")[0]]
    candidates.extend(sorted(Path("/usr/share/fonts").rglob("AmiriQuran.ttf")))
    report=[]
    for p in dict.fromkeys(candidates):
        with TTFont(p) as f:
            cmap=f.getBestCmap();missing=sorted(chars-set(cmap))
            report.append({"font":p.name,"version":f["name"].getDebugName(5),"sha256":sha(p.read_bytes()),"unique_source_codepoints":len(chars),"missing":["U+%04X"%x for x in missing],"coverage_pass":not missing})
    print("PHASE8_TANZIL_CMAP "+json.dumps(report),flush=True)
    # Coverage alone is not a visual certification; real source rendering remains gated.
    return report
if __name__=="__main__":main()
