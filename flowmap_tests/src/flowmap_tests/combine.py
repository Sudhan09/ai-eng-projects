import json, sys


def combine(outs):
    """The projects' map data (build/proj_*.json) as the one script the page reads."""
    projects = [json.load(open(f, encoding="utf-8")) for f in outs]
    return "window.FLOWMAP = " + json.dumps({"projects": projects}, separators=(",", ":")) + ";\n"


def fill(page, js):
    """The page with that data in it (its debug hook still to fill)."""
    assert page.count("/*__W3_DATA__*/") == 1 and page.count("/*__DEBUG_HOOK__*/") == 1
    return page.replace("/*__W3_DATA__*/", js.replace("</", "<\\/"))


if __name__ == "__main__":
    open(sys.argv[1], "w", encoding="utf-8").write(combine(sys.argv[2:]))
