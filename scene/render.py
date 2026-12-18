"""Remakes the pictures in static/scene. Only needed to change the scene.
Run it, open http://127.0.0.1:5001 and type all() in the browser console."""
import io
import re
from pathlib import Path

from flask import Flask, abort, request
from PIL import Image, ImageFilter

HERE = Path(__file__).parent
OUT = HERE.parent / "static" / "scene"
OUT.mkdir(exist_ok=True)
app = Flask(__name__)
app.config["TRUSTED_HOSTS"] = ["localhost", "127.0.0.1"]


@app.get("/")
def page():
    return (HERE / "render.html").read_text("utf-8")


@app.post("/save/<name>")
def save(name):
    if not re.fullmatch(r"[a-z]+(-[a-z0-9]+)?", name):
        abort(400)
    picture = Image.open(io.BytesIO(request.get_data())).convert("RGBA")
    if name.startswith("close"):  # out of focus, because it is nearer than the pot
        wide = Image.new("RGBA", (picture.width + 80, picture.height + 80))
        wide.paste(picture, (40, 40))
        picture = wide.convert("RGBa").filter(ImageFilter.GaussianBlur(7)).convert("RGBA")
    picture.save(OUT / f"{name}.webp", quality=80, method=5)
    return "saved"


if __name__ == "__main__":
    app.run(port=5001)
