"""Stamp index.html's script/style links with a hash of each file (app.js?v=1a2b3c4d), so browsers fetch the new
code right after a push instead of a copy GitHub Pages told them to keep for 10 minutes. Run before committing:
    .venv/bin/python -I tools/stamp.py
"""
import hashlib
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(ROOT, "index.html")


def main():
    html = open(INDEX).read()

    def stamp(m):
        attr, name = m.group(1), m.group(2)
        digest = hashlib.sha1(open(os.path.join(ROOT, name), "rb").read()).hexdigest()[:8]
        return f'{attr}="{name}?v={digest}"'

    new = re.sub(r'(src|href)="((?:app|catalog-art|planner)\.js|styles\.css)(?:\?v=\w+)?"', stamp, html)
    if new != html:
        open(INDEX, "w").write(new)
    for line in re.findall(r'(?:src|href)="[^"]+\?v=\w+"', new):
        print(line)


if __name__ == "__main__":
    main()
