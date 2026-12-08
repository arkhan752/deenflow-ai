"""Approved premium visual direction, deterministic text, private review only.
Never lets the image model typeset scripture. Long evidence is never abbreviated.
"""
import math
from PIL import Image,ImageDraw,ImageOps,ImageEnhance,ImageFilter
import renderer as r
from background import VisualError
W,H=r.W,r.H
D="#092e25"; DARK="#08251e"; GOLD="#d9b76c"; LIGHT="#fff3d9"; INK="#12352b"
def star(draw,x,y,radius=12):
    pts=[(x+math.cos(i*math.pi/4)*radius,y+math.sin(i*math.pi/4)*radius) for i in range(8)]
    draw.polygon(pts[::2],outline=GOLD,width=2);draw.polygon(pts[1::2],outline=GOLD,width=2)
def panel(draw,box,fill=D,outline=GOLD):
    x,y,z,k=box
    draw.rounded_rectangle((x+5,y+9,z+5,k+9),radius=35,fill=DARK)
    draw.rounded_rectangle(box,radius=35,fill=fill,outline=outline,width=3)
    draw.rounded_rectangle((x+7,y+7,z-7,k-7),radius=29,outline=outline,width=1)
def rule(d,y,x=150,z=930):
    d.line((x,y,520,y),fill=GOLD,width=2);d.line((560,y,z,y),fill=GOLD,width=2);star(d,540,y)
def base(bg,n):
    if n not in range(1,6):raise VisualError("Unknown slide")
    photo=ImageOps.fit(bg.convert("RGB"),(W,H),method=Image.Resampling.LANCZOS,centering=(.5,.38 if n==1 else .55))
    photo=ImageEnhance.Color(photo).enhance(.85)
    if n!=1:photo=photo.filter(ImageFilter.GaussianBlur(2))
    # Smooth gradients, no abrupt full-width header banner.
    mask=Image.new("L",(1,H))
    mask.putdata([round(min(225,45+(95 if n!=1 else 0)+110*math.exp(-y/145)+105*math.exp(-(H-y)/155))) for y in range(H)])
    im=Image.composite(Image.new("RGB",(W,H),DARK),photo,mask.resize((W,H)))
    d=ImageDraw.Draw(im);b=[]
    def txt(text,box,role,maximum,minimum,field,**kw):
        r.block(d,text,box,role,maximum,minimum,b,field,**kw)
    # Small architectural emblem and two-tone serif wordmark, no boxed header.
    d.line([(76,125),(76,99),(96,77),(116,99),(116,125),(76,125)],fill=GOLD,width=3,joint="curve")
    d.arc((88,58,104,76),30,300,fill=GOLD,width=2)
    txt("DeenFlow",(134,77,362,133),"serif_bold",42,34,"brand",fill=LIGHT)
    txt("AI",(365,77,430,133),"serif_bold",42,34,"brand_accent",fill=GOLD)
    d.line((136,133,407,133),fill=GOLD,width=2)
    d.rounded_rectangle((847,75,1008,128),radius=26,fill=DARK,outline=GOLD,width=2)
    txt(f"{n:02d} / 05",(860,86,995,121),"serif",30,26,"number",fill=LIGHT,align="center")
    txt("Deeni taleem",(75,1228,405,1276),"serif",28,24,"footer",fill=LIGHT)
    d.rounded_rectangle((650,1208,1008,1277),radius=32,fill=GOLD)
    txt("Agli slide dekhein" if n<5 else "Aaj se amal karein",(665,1226,992,1268),"bold",26,24,"navigation",fill=INK,align="center")
    return im,d,b,txt
def ordinary(bg,slide,notes):
    n=slide["position"];im,d,b,t=base(bg,n)
    if n==1:
        panel(d,(74,545,1006,1110))
        t("Mauzu ka taaruf",(120,579,960,633),"serif_bold",32,28,"heading",fill=GOLD,align="center")
        t(slide["title"],(120,670,960,855),"serif_bold",80,44,"title",fill=LIGHT,align="center")
        rule(d,875)
        t(slide["introduction"],(130,914,950,1075),"latin",40,32,"introduction",fill=LIGHT,align="center")
    elif n==4:
        t("Mushtarka samajh",(90,175,990,249),"serif_bold",54,40,"heading",fill=LIGHT,align="center")
        for x,title,key in [(80,"Quran","quran"),(560,"Hadith","hadith")]:
            panel(d,(x,288,x+440,566))
            t(title,(x+22,315,x+418,370),"serif_bold",43,34,"diagram_"+key,fill=GOLD,align="center")
            d.rounded_rectangle((x+13,386,x+427,550),radius=20,fill=LIGHT)
            t(notes[key],(x+29,410,x+411,540),"bold",34,26,"summary_"+key,fill=INK,align="center")
        d.line([(300,566),(300,625),(540,625),(780,625),(780,566)],fill=GOLD,width=5,joint="curve")
        star(d,540,625,22);d.line((540,649,540,694),fill=GOLD,width=5);d.polygon([(526,690),(554,690),(540,712)],fill=GOLD)
        panel(d,(80,730,1000,1124))
        t("Mushtarka pehlu",(120,757,960,821),"serif_bold",44,36,"relation",fill=GOLD,align="center")
        rule(d,838)
        t(slide["text"],(128,870,952,1092),"latin",39,30,"understanding",fill=LIGHT,align="center")
    elif n==5:
        panel(d,(74,180,1006,1167))
        t("Rozmarrah amal",(104,212,976,291),"serif_bold",56,40,"heading",fill=LIGHT,align="center")
        rule(d,312)
        for i,action in enumerate(slide["actions"]):
            y=344+i*204
            d.rounded_rectangle((110,y,970,y+178),radius=28,fill=LIGHT,outline=GOLD,width=2)
            d.rounded_rectangle((121,y+12,263,y+166),radius=22,fill=D)
            t(str(i+1),(136,y+23,248,y+73),"serif_bold",42,32,"step_number_"+str(i),fill=GOLD,align="center")
            # Neutral line icons: prayer mat, sun, upward path.
            if i==0:d.rounded_rectangle((164,y+91,218,y+149),radius=7,outline=GOLD,width=3);d.line([(171,y+111),(191,y+97),(211,y+111)],fill=GOLD,width=3)
            elif i==1:
                d.ellipse((176,y+104,206,y+134),outline=GOLD,width=3)
                for j in range(8):
                    a=j*math.pi/4;d.line((191+21*math.cos(a),y+119+21*math.sin(a),191+31*math.cos(a),y+119+31*math.sin(a)),fill=GOLD,width=3)
            else:d.line([(158,y+145),(180,y+125),(193,y+133),(222,y+96)],fill=GOLD,width=4);d.line([(203,y+96),(222,y+96),(222,y+115)],fill=GOLD,width=3)
            t(action,(290,y+28,940,y+156),"latin",38,30,"action_"+str(i+1),fill=INK)
        d.rounded_rectangle((110,972,970,1136),radius=28,fill=GOLD)
        t(slide["cta"],(140,1000,940,1114),"serif_bold",42,32,"cta",fill=INK,align="center")
    else:raise VisualError("Not an ordinary slide")
    return im,b
def evidence(bg,n,record,title,summary):
    fields=[("arabic","arabic",56,42),("urdu","urdu",48,36),("footnotes","urdu",36,28)] if n==2 else [("urdu","urdu",50,36),("reference","urdu",32,24)]
    for reduction in range(0,20,2):
        im,d,b,t=base(bg,n);panel(d,(74,155,1006,1175))
        t(title,(110,180,970,225),"serif_bold",36,28,"heading",fill=GOLD,align="center")
        try:
            y=248
            if n==3:
                t("Hadith ka khulasa",(110,y,970,y+35),"bold",27,25,"summary_label",fill=GOLD,align="center")
                t(summary,(120,y+46,960,y+130),"serif_bold",35,29,"summary",fill=LIGHT,align="center")
                y=max(l["ink_box"][3] for l in b[-1]["lines"])+22
                t("Asal Urdu tarjuma",(110,y,970,y+33),"bold",25,23,"original_label",fill=GOLD,align="center")
                y+=43
            for field,role,maximum,minimum in fields:
                value=record[field]
                if not value:continue
                size=max(minimum,maximum-reduction)
                t(value,(104,y,976,1090),role,size,size,field,direction="rtl",align="right",fill=LIGHT,source_id=record["id"],expected_hash=record.get(field+"_sha256",r.sha(value.encode())))
                y=max(line["ink_box"][3] for line in b[-1]["lines"])+18
            if n==3:t(record["grade"],(105,1100,260,1156),"urdu",30,24,"grade",direction="rtl",align="right",fill=GOLD,source_id=record["id"],expected_hash=r.sha(record["grade"].encode()))
            t(("Tanzil | QuranEnc " if n==2 else "HadeethEnc ")+record["version"],(285,1110,970,1155),"serif",25,23,"provider",fill=GOLD,align="right")
            return im,b
        except VisualError:continue
    # Long source records get the whole panel. The editorial summary is already
    # shown on slide four. Keep every source field and its original checksum.
    def render_whole_panel(sizes, x_box=(88, 992), y_bounds=(225, 1176), gap_ratio=.23, min_gap=8, line_pad=8):
        im,d,b,t=base(bg,n)
        panel(d,(74,145,1006,1190))
        t(title,(96,162,548,211),"serif_bold",30,16,"heading",fill=GOLD)
        if n==3:
            t(record["grade"],(552,156,678,219),"urdu",30,24,"grade",direction="rtl",align="right",
              fill=GOLD,source_id=record["id"],expected_hash=r.sha(record["grade"].encode()))
        t(("Tanzil | QuranEnc " if n==2 else "HadeethEnc ")+record["version"],(680,163,985,211),
          "serif",24,23,"provider",fill=GOLD,align="right")
        y=y_bounds[0]
        for (field,role,_,_), sz in zip(fields, sizes):
            value=record[field]
            if value:
                t(value,(x_box[0],y,x_box[1],y_bounds[1]),role,sz,sz,field,direction="rtl",align="right",
                  fill=LIGHT,source_id=record["id"],expected_hash=record.get(field+"_sha256",r.sha(value.encode())),
                  gap_ratio=gap_ratio,min_gap=min_gap)
                y=max(line["ink_box"][3] for line in b[-1]["lines"])+line_pad
        return im,b

    try:
        return render_whole_panel([f[3] for f in fields])
    except VisualError as exc:
        compact_tiers = [
            ([42, 36, 24], (84, 996), (220, 1180), .14, 4, 6),
            ([42, 34, 24], (84, 996), (220, 1180), .14, 4, 6),
            ([40, 32, 23], (84, 996), (220, 1180), .12, 4, 6),
        ] if n == 2 else [
            ([36, 24], (84, 996), (220, 1180), .14, 4, 6),
            ([32, 23], (84, 996), (220, 1180), .12, 4, 6),
        ]
        last_err = exc
        for sizes, x_box, y_bounds, gr, mg, lp in compact_tiers:
            try:
                return render_whole_panel(sizes, x_box, y_bounds, gr, mg, lp)
            except VisualError as retry_err:
                last_err = retry_err
        raise last_err
