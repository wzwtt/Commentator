#!/usr/bin/env python3
"""Commentator 站点自动化核验脚本。

用法：python3 tools/site_check.py [--base https://commentator.wcy.one]
检查两层：
  A. 本地源文件（content/posts/*.md）：正文行首缩进、cover YAML 结构、参考资料区块唯一、旧标题残留、列表层级。
  B. 线上站点：首页/文章页/归档页 200、首页文章链接齐全、参考资料区块唯一且无旧标题、题图 200、llms.txt 可达。
退出码 0 = 全部通过；1 = 存在失败项。
"""
import re
import sys
import urllib.request
from pathlib import Path

BASE = "https://commentator.wcy.one"
POSTS_DIR = Path(__file__).resolve().parent.parent / "content" / "posts"
OLD_TITLES = ["参考与核查", "事实核查与参考资料", "编辑说明"]
REF_TITLE = "参考资料"

failures = []
checked = 0


def fail(scope, item, detail):
    failures.append(f"[{scope}] {item}: {detail}")


def ok(scope, item, detail=""):
    print(f"  PASS [{scope}] {item}" + (f" — {detail}" if detail else ""))
    globals()["checked"] += 1


def fetch(url, timeout=90):
    req = urllib.request.Request(url, headers={"User-Agent": "CommentatorBot/1.0 (site-check)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, resp.read()


def split_front_matter(text):
    """返回 (front_matter_text, body_text)。"""
    if text.startswith("---"):
        parts = text.split("\n---", 1)
        if len(parts) == 2:
            return parts[0], parts[1].lstrip("-\n")
    return "", text


# ---------- A. 本地源文件检查 ----------
def check_local():
    print("== 本地源文件检查 ==")
    files = sorted(POSTS_DIR.glob("*.md"))
    if not files:
        fail("local", "文章目录", "未找到任何 .md 文件")
        return []
    for f in files:
        name = f.name
        text = f.read_text(encoding="utf-8")
        fm, body = split_front_matter(text)
        lines = body.split("\n")
        # 1. 正文行首缩进（避免代码块渲染）
        indented = [i + 1 for i, ln in enumerate(lines) if ln[:1] in " \t" and ln.strip()]
        if indented:
            fail("local", name, f"正文行首缩进行: {indented[:5]}")
        else:
            ok("local", name, "正文无行首缩进")
        # 2. cover 为 YAML 结构而非内联字符串
        if re.search(r"^cover:[ \t]*\S", fm, re.M):
            fail("local", name, "cover 为内联写法，应为 YAML 结构（cover:\\n  image: ...）")
        elif re.search(r"^cover:\s*$", fm, re.M) and re.search(r"^\s{2}image:\s*\S", fm, re.M):
            ok("local", name, "cover 为 YAML 结构")
        else:
            fail("local", name, "缺少 cover 或 cover.image 字段")
        # 3. 旧标题残留
        old = [t for t in OLD_TITLES if t in text]
        if old:
            fail("local", name, f"旧标题残留: {old}")
        else:
            ok("local", name, "无旧标题残留")
        # 4. 参考资料区块唯一（网站版为 ## 级标题，兼容旧 ###）
        n_ref = len(re.findall(rf"^#{{2,}}\s*{REF_TITLE}\s*$", text, re.M))
        if n_ref == 1:
            ok("local", name, "参考资料区块唯一")
        else:
            fail("local", name, f"参考资料区块数量 {n_ref}（应为 1）")
        # 5. 参考资料列表层级拉平
        ref_block = re.search(rf"^#{{2,}}\s*{REF_TITLE}\s*$\n(.*?)(?=^#{{2,}}\s|\Z)", text, re.M | re.S)
        if ref_block:
            nested = [i + 1 for i, ln in enumerate(ref_block.group(1).split("\n")) if re.match(r"^\s+[-*]\s", ln)]
            if nested:
                fail("local", name, f"参考资料列表存在缩进条目（区块内行 {nested[:5]}）")
            else:
                ok("local", name, "参考资料列表层级拉平")
        else:
            fail("local", name, "未找到参考资料区块内容")
    return files


# ---------- B. 线上检查 ----------
def extract_hrefs(html):
    """兼容带引号与不带引号的 href。返回相对或绝对路径列表。"""
    return re.findall(r"""href=["']?([^"'>\s]+)""", html)


def check_remote(files):
    print("== 线上站点检查 ==")
    status, body = fetch(f"{BASE}/")
    html = body.decode("utf-8", "ignore")
    if status == 200:
        ok("remote", "首页", "200")
    else:
        fail("remote", "首页", f"状态码 {status}")
    # 首页应包含每篇文章的链接（按日期前缀匹配，slug 百分号编码不影响日期段）
    hrefs = extract_hrefs(html)
    post_urls = []
    for f in files:
        date = f.name[:10]
        matched = [l for l in hrefs if f"/posts/{date}-" in l]
        if matched:
            u = matched[0]
            post_urls.append(u if u.startswith("http") else BASE + u)
            ok("remote", f"首页含文章链接 {date}")
        else:
            fail("remote", f"首页含文章链接 {date}", "未在首页找到")
    # 首页卡片摘要不得嵌入全文（读屏器会整篇读出；摘要超过 600 字视为回归）
    card_bodies = re.findall(r'<div class="?entry-content"?>(.*?)</footer>', html, re.S)
    for i, c in enumerate(card_bodies):
        text_len = len(re.sub(r'<[^>]+>', '', c).strip())
        if text_len > 600:
            fail("remote", f"首页卡片摘要 {i}", f"摘要含全文（{text_len} 字），读屏器会整篇读出")
        else:
            ok("remote", f"首页卡片摘要 {i}", f"{text_len} 字")
    # 逐篇文章页
    for f, url in zip(files, post_urls):
        label = f.name[:10]
        try:
            status, body = fetch(url)
        except Exception as e:
            fail("remote", f"文章页 {label}", f"请求失败 {e}")
            continue
        page = body.decode("utf-8", "ignore")
        if status != 200:
            fail("remote", f"文章页 {label}", f"状态码 {status}")
            continue
        ok("remote", f"文章页 {label}", "200")
        # 构建期 URL 注入检查：自域绝对链接必须是 https（favicon 曾因注入 http 失效）
        if "http://commentator.wcy.one" in page:
            fail("remote", f"文章页 {label}", "存在 http:// 自域链接（构建期 URL 注入）")
        else:
            ok("remote", f"文章页 {label}", "无 http 自域链接")
        old = [t for t in OLD_TITLES if t in page]
        if old:
            fail("remote", f"文章页 {label}", f"旧标题残留: {old}")
        else:
            ok("remote", f"文章页 {label}", "无旧标题")
        if page.count(REF_TITLE) >= 1 and not old:
            ok("remote", f"文章页 {label}", "参考资料区块存在")
        # 正文未被渲染成代码块：正文含中文段落标签
        if re.search(r"<p>[^<]*[\u4e00-\u9fff]", page):
            ok("remote", f"文章页 {label}", "正文按段落渲染")
        else:
            fail("remote", f"文章页 {label}", "未检测到中文段落渲染（疑似代码块）")
        # 题图 200
        imgs = re.findall(r"""<img[^>]+src=["']?([^"'>\s]+)""", page)
        cover = next((i for i in imgs if "/images/" in i), None)
        if cover:
            img_url = cover if cover.startswith("http") else BASE + "/" + cover.lstrip("/")
            try:
                st, _ = fetch(img_url)
                if st == 200:
                    ok("remote", f"题图 {label}", "200")
                else:
                    fail("remote", f"题图 {label}", f"状态码 {st}")
            except Exception as e:
                fail("remote", f"题图 {label}", f"请求失败 {e}")
        else:
            fail("remote", f"题图 {label}", "未找到题图")
    # 归档页
    try:
        status, body = fetch(f"{BASE}/archives/")
    except Exception as e:
        fail("remote", "归档页", f"请求失败 {e}")
        return
    arch = body.decode("utf-8", "ignore")
    if status == 200 and all(f.name[:10] in arch for f in files):
        ok("remote", "归档页", f"200，{len(files)} 篇齐全")
    else:
        fail("remote", "归档页", f"状态码 {status} 或文章缺失")
    # llms.txt
    try:
        status, _ = fetch(f"{BASE}/llms.txt")
        if status == 200:
            ok("remote", "llms.txt", "200")
        else:
            fail("remote", "llms.txt", f"状态码 {status}")
    except Exception as e:
        fail("remote", "llms.txt", f"请求失败 {e}")
    # RSS 订阅源：链接全部为 https 自域（命名空间 URI 除外）
    try:
        status, body = fetch(f"{BASE}/index.xml")
        rss = body.decode("utf-8", "ignore")
        if status != 200:
            fail("remote", "RSS", f"状态码 {status}")
        elif "http://commentator.wcy.one" in rss:
            fail("remote", "RSS", "存在 http:// 自域链接（构建期 URL 注入）")
        else:
            links = re.findall(r"<(?:link|guid)>([^<]+)</(?:link|guid)>", rss)
            bad = [u for u in links if not u.startswith(BASE + "/")]
            if bad:
                fail("remote", "RSS", f"非 https 自域链接: {bad[:3]}")
            else:
                ok("remote", "RSS", f"200，{len(links)} 个链接均为 https 自域")
    except Exception as e:
        fail("remote", "RSS", f"请求失败 {e}")


def main():
    args = sys.argv[1:]
    global BASE
    if "--base" in args:
        BASE = args[args.index("--base") + 1].rstrip("/")
    files = check_local()
    check_remote(files)
    print(f"\n共 {checked} 项通过，{len(failures)} 项失败")
    for x in failures:
        print("FAIL " + x)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
