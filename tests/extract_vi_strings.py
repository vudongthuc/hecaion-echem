"""List every user-visible Vietnamese string in the code (constants and f-string templates).

Used by tests/test_i18n.py and handy when adding translations:
    .venv/bin/python tests/extract_vi_strings.py
"""
import ast
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = ["app.py"] + [os.path.join("ui", f) for f in sorted(os.listdir(os.path.join(ROOT, "ui")))
                      if f.endswith(".py") and not f.startswith("i18n")] \
    + [os.path.join("echem", f) for f in ("io.py", "eis.py", "gcd.py", "gitt.py", "cv.py", "drt.py", "dqdv.py",
                                           "lsv.py", "transference.py")]
VI = re.compile(r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]", re.I)
# names in references that use the same accented letters as Vietnamese
NOT_VI = re.compile(r"Ivers-Tiffée")


def _template(node: ast.JoinedStr) -> str:
    out = []
    for v in node.values:
        if isinstance(v, ast.Constant):
            out.append(str(v.value).replace("{", "{{").replace("}", "}}"))
        else:
            out.append("{}")
    return "".join(out)


def extract():
    consts, templates = {}, {}
    for rel in FILES:
        path = os.path.join(ROOT, rel)
        tree = ast.parse(open(path, encoding="utf-8").read())
        docstrings = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)) and node.body:
                first = node.body[0]
                if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                    docstrings.add(id(first.value))
        # L(vi, en) carries its own English text
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "L" and node.args:
                docstrings.add(id(node.args[0]))
        inside_f = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.JoinedStr):
                for v in node.values:
                    inside_f.add(id(v))
                t = _template(node)
                if VI.search(t):
                    templates.setdefault(t, f"{rel}:{node.lineno}")
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings \
                    and id(node) not in inside_f and VI.search(NOT_VI.sub("", node.value)):
                consts.setdefault(node.value, f"{rel}:{node.lineno}")
    return consts, templates


if __name__ == "__main__":
    c, t = extract()
    print(f"# {len(c)} constants, {len(t)} f-string templates")
    for s, where in c.items():
        print(f"C {where}\t{s!r}")
    for s, where in t.items():
        print(f"T {where}\t{s!r}")
