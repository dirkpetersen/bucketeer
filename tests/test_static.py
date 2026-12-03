import re
from html.parser import HTMLParser

from fastapi.testclient import TestClient

from bucketeer.main import STATIC_DIR, create_app


def client(settings):
    return TestClient(create_app(settings))


def test_static_security_headers(settings):
    r = client(settings).get("/")
    csp = r.headers["content-security-policy"]
    for part in ("default-src 'self'", "frame-ancestors 'none'", "script-src 'self'"):
        assert part in csp
    assert "unsafe-inline" not in csp
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["referrer-policy"] == "no-referrer"
    assert r.headers["cache-control"] == "no-cache"


def test_assets_and_fonts_cache(settings):
    c = client(settings)
    f = c.get("/fonts/inter.woff2")
    assert f.status_code == 200 and "max-age" in f.headers["cache-control"]
    assert c.get("/js/app.js").headers["cache-control"] == "no-cache"
    assert c.get("/showcase.html").status_code == 200


def test_pages_point_to_versioned_files_cached_for_a_year(settings):
    c = client(settings)
    page = c.get("/")
    assert page.headers["cache-control"] == "no-cache"
    refs = re.findall(r'(?:href|src)="([^"]+)"', page.text)
    assert refs and all(re.match(r"/v/[0-9a-f]{12}/(css|js|img|fonts)/", r) for r in refs)
    assert c.get("/index.html").text == page.text
    version = refs[0].split("/")[2]
    for ref in refs:
        got = c.get(ref)
        assert got.status_code == 200, ref
        assert got.headers["cache-control"] == "public, max-age=31536000, immutable", ref
        assert got.headers["x-content-type-options"] == "nosniff"
    # what the files load themselves stays under the version: imports and the CSS fonts
    assert c.get(f"/v/{version}/js/views/login.js").headers["cache-control"].endswith("immutable")
    assert c.get(f"/v/{version}/fonts/inter.woff2").headers["cache-control"].endswith("immutable")
    assert c.get(f"/v/{version}/js/app.js").content == c.get("/js/app.js").content
    assert f"/v/{version}/js/showcase.js" in c.get("/showcase.html").text


def test_old_or_odd_versions_are_never_kept(settings):
    c = client(settings)
    old = c.get("/v/000000000000/js/app.js")  # an open tab from before a deploy
    assert old.status_code == 200 and old.headers["cache-control"] == "no-cache"
    assert c.get("/v/000000000000/js/nope.js").status_code == 404
    assert c.get("/v/not-a-version/js/app.js").status_code == 404
    assert c.get("/v/000000000000/index.html").status_code == 404
    assert c.get("/v/000000000000/../../app.py").status_code == 404
    assert c.get("/v/000000000000/%2e%2e/%2e%2e/app.py").status_code == 404
    assert c.post("/v/000000000000/js/app.js").status_code == 405
    current = re.search(r'src="/v/([0-9a-f]{12})/', c.get("/").text).group(1)
    head = c.head(f"/v/{current}/js/app.js")
    assert head.status_code == 200 and head.headers["cache-control"].endswith("immutable")
    assert c.head("/").status_code == 200


def test_git_commit_reads_loose_and_packed_refs(tmp_path):
    from bucketeer.main import git_commit

    sha = "0123456789abcdef0123456789abcdef01234567"
    assert git_commit(tmp_path) is None  # no .git at all
    git = tmp_path / ".git"
    (git / "refs" / "heads").mkdir(parents=True)
    (git / "HEAD").write_text("ref: refs/heads/main\n")
    assert git_commit(tmp_path) is None  # branch without a commit
    (git / "packed-refs").write_text(f"# pack-refs with: peeled\n{sha} refs/heads/main\n")
    assert git_commit(tmp_path) == sha[:12]
    (git / "refs" / "heads" / "main").write_text("f" * 40 + "\n")
    assert git_commit(tmp_path) == "f" * 12  # a loose ref wins over packed-refs
    (git / "HEAD").write_text(sha + "\n")  # detached HEAD
    assert git_commit(tmp_path) == sha[:12]
    (git / "HEAD").write_text("garbage\n")
    assert git_commit(tmp_path) is None


def test_version_changes_when_a_file_changes(tmp_path):
    from bucketeer.main import compute_static_version, versioned_page

    (tmp_path / "js").mkdir()
    f = tmp_path / "js" / "a.js"
    f.write_text("1")
    first = compute_static_version(tmp_path)
    assert first == compute_static_version(tmp_path) and re.fullmatch(r"[0-9a-f]{12}", first)
    f.write_text("22")
    assert compute_static_version(tmp_path) != first
    html = '<link href="css/a.css"><script src="js/a.js"></script><a href="https://x/js/">x</a>'
    assert versioned_page(html, "abc") == (
        '<link href="/v/abc/css/a.css"><script src="/v/abc/js/a.js"></script>'
        '<a href="https://x/js/">x</a>'
    )


def test_api_and_health_behind_static_mount(settings):
    c = client(settings)
    r = c.get("/api/me")
    assert r.status_code == 401 and r.headers["cache-control"] == "no-store"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert c.post("/api/logout").status_code == 403  # CSRF guard still applies
    h = c.get("/health")
    assert h.status_code == 200 and h.json() == {"status": "ok"}
    assert "cache-control" not in h.headers


class _Scan(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls, self.problems = [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for k in ("src", "href"):
            if a.get(k) and tag != "a":
                self.urls.append(a[k])
        if tag == "script" and "src" not in a:
            self.problems.append("inline <script>")
        if tag == "style":
            self.problems.append("inline <style>")
        if "style" in a:
            self.problems.append(f"style attribute on <{tag}>")
        for k in a:
            if k.startswith("on"):
                self.problems.append(f"{k} handler on <{tag}>")


def _scan(path):
    scan = _Scan()
    scan.feed(path.read_text())
    return scan


def _html_files():
    files = sorted(STATIC_DIR.rglob("*.html"))
    assert files
    return files


def test_html_has_no_inline_code_and_only_same_origin_assets():
    for path in _html_files():
        scan = _scan(path)
        assert not scan.problems, (path.name, scan.problems)
        for url in scan.urls:
            assert not re.match(r"^([a-z]+:)?//", url), (path.name, url)
            assert not url.startswith(("javascript:", "data:")), (path.name, url)


def test_referenced_assets_exist():
    for path in _html_files():
        for url in _scan(path).urls:
            assert (path.parent / url).is_file(), (path.name, url)


def test_example_url_exemption_is_narrow():
    pattern = r"https://(?:[\w*-]+\.)*example\.(?:org|com)(?![\w.-])"
    for ok in ("https://example.org", "https://www.example.com/x", "https://*.example.org"):
        assert re.fullmatch(pattern + r"(?:/\S*)?", ok), ok
    for bad in ("https://evil-example.org/x.js", "https://example.com.evil.net/x.js",
                "https://notexample.org/a"):
        assert re.search(r"https?://", re.sub(pattern, "", bad)), bad


def test_js_and_css_have_no_external_urls_or_innerhtml():
    for path in [*STATIC_DIR.rglob("*.js"), *STATIC_DIR.rglob("*.css")]:
        text = path.read_text().replace("http://www.w3.org/2000/svg", "")  # SVG namespace
        text = text.replace("https://s3.example.org", "")  # showcase demo data
        # example URLs: example.org / example.com and their subdomains only
        text = re.sub(r"https://(?:[\w*-]+\.)*example\.(?:org|com)(?![\w.-])", "", text)
        assert not re.search(r"https?://", text), path
        for bad in ("innerHTML", "insertAdjacentHTML", "outerHTML =", "document.write"):
            assert bad not in text, (path.name, bad)


def test_dom_h_assigns_custom_element_props_as_properties():
    # h() must not turn string props on custom elements into attributes (secrets).
    src = (STATIC_DIR / "js" / "dom.js").read_text()
    assert 'el.localName.includes("-")' in src and "el[k] = v" in src


def test_every_bucket_delete_asks_for_the_typed_name():
    # owner 2026-11-25: on premises and cloud, empty or not, the name must be typed
    js = STATIC_DIR / "js"
    dialog = (js / "components" / "bucket-delete.js").read_text()
    assert "requireText: name" in dialog and "danger: true" in dialog
    assert "180 days" in dialog  # the Deep Archive early deletion note
    for view in ("buckets.js", "cloud-buckets.js"):
        text = (js / "views" / view).read_text()
        assert "deleteBucketDialog(" in text, view
        # the delete request always carries the typed name once confirmed
        call = "deleteBucket(b.name, b.name)" if view == "buckets.js" \
            else "deleteCloudBucket(b.name, b.name)"
        assert call in text, view
        assert '"Delete bucket"' not in text.replace('label: "Delete bucket"', ""), view
