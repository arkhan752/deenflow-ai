"""Typeset the source credits in the same carousel as the quotations."""
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont


def render_notice_slide(text):
    image = Image.new("RGB", (1080, 1350), "#fffdf6")
    draw = ImageDraw.Draw(image)
    regular = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    draw.text((46, 32), "Asal zaraye aur huqooq", font=ImageFont.truetype(regular, 36), fill="#104548")
    for size in range(23, 14, -1):
        font = ImageFont.truetype(regular, size)
        lines = []
        for source_line in text.splitlines():
            stripped = source_line.strip()
            if stripped and stripped.startswith("#") and set(stripped[1:]) == {"="}:
                rule = "#"
                while draw.textlength(rule + "=", font=font) <= 980:
                    rule += "="
                lines.append(rule)
                continue
            line = ""
            for token in source_line.split(" "):
                candidate = (line + " " + token) if line else token
                if draw.textlength(candidate, font=font) <= 980:
                    line = candidate
                else:
                    if line:
                        lines.append(line)
                        line = ""
                    if draw.textlength(token, font=font) <= 980:
                        line = token
                    else:
                        for char in token:
                            if line and draw.textlength(line + char, font=font) > 980:
                                lines.append(line)
                                line = ""
                            line += char
            lines.append(line)
        if 98 + len(lines) * (size + 5) <= 1310:
            break
    else:
        raise ValueError("SOURCE_NOTICE_OVERFLOW")
    for i, line in enumerate(lines):
        draw.text((46, 98 + i * (size + 5)), line, font=font, fill="#203434")
    output = BytesIO()
    image.save(output, format="JPEG", quality=87, optimize=True)
    if output.tell() > 512000:
        raise ValueError("SOURCE_NOTICE_IMAGE_SIZE")
    return output.getvalue()
