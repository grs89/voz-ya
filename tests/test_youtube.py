"""Ejecutar: python -m tests.test_youtube (no usa la red)."""
from app.youtube import ENLACE

ID = "aqz-KE-bpKQ"
for url in (
    f"https://www.youtube.com/watch?v={ID}", f"https://youtu.be/{ID}?t=83", f"youtube.com/shorts/{ID}",
    f"https://m.youtube.com/watch?list=PL1&v={ID}&t=5s", f"https://www.youtube.com/live/{ID}",
):
    m = ENLACE.fullmatch(url)
    assert m and m[1] == ID, url
for url in (
    "", "--exec=id", "http://127.0.0.1:8000/", "file:///etc/passwd", "https://www.youtube.com/@canal",
    f"https://evil.com/watch?v={ID}", f"https://youtube.com.evil.com/watch?v={ID}",
    f"https://evil.com/?u=youtu.be/{ID}", f"https://youtube.com@evil.com/watch?v={ID}", "https://youtu.be/corto",
):
    assert not ENLACE.fullmatch(url), url
print("ok")
