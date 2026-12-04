"""QR code generation service producing PNG or SVG output."""

import base64
import io

import qrcode
import qrcode.image.svg


def generate_qr_code(short_url: str, fmt: str = "png", size: int = 256) -> tuple[str, str]:
    """Generate a QR code for short_url and return (content_type, data_string)."""
    box_size = max(4, min(20, size // 29))
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=box_size,
        border=2,
    )
    qr.add_data(short_url)
    qr.make(fit=True)

    if fmt == "svg":
        factory = qrcode.image.svg.SvgPathImage
        img = qr.make_image(image_factory=factory)
        buf = io.BytesIO()
        img.save(buf)
        svg_text = buf.getvalue().decode("utf-8")
        return "image/svg+xml", svg_text

    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    return "image/png", f"data:image/png;base64,{encoded}"
