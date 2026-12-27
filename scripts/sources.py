"""Language mix by unique file bytes and repository count, using Git tree metadata."""
from collections import Counter
import re
from pathlib import PurePosixPath

# This is deliberately a small explicit extension map, not GitHub Linguist.
# No repository names, file paths or content identifiers are serialized.
LANGUAGE = {ext:name for name,types in {
    'HTML':'html htm xhtml', 'JavaScript':'js mjs cjs jsx', 'CSS':'css',
    'TypeScript':'ts tsx mts cts', 'SCSS':'scss sass', 'Less':'less',
    'Python':'py pyw', 'R':'r', 'SQL':'sql', 'PHP':'php phtml',
    'Swift':'swift', 'Objective-C':'m mm', 'C':'c h', 'C++':'cpp cc hpp cxx',
    'C#':'cs', 'Shell':'sh bash zsh', 'Ruby':'rb', 'Go':'go', 'Rust':'rs',
    'Java':'java', 'Kotlin':'kt kts', 'Lua':'lua', 'Scala':'scala',
    'Vue':'vue', 'Svelte':'svelte', 'Astro':'astro', 'Dart':'dart',
    'GDScript':'gd', 'GLSL':'glsl frag vert', 'Zig':'zig', 'Haskell':'hs',
    'Elixir':'ex exs', 'PowerShell':'ps1', 'Solidity':'sol', 'Julia':'jl',
    'Clojure':'clj cljs', 'Erlang':'erl', 'HLSL':'hlsl', 'WGSL':'wgsl',
    'Perl':'pl', 'F#':'fs fsx', 'Nim':'nim', 'OCaml':'ml', 'Move':'move',
}.items() for ext in types.split()}
IGNORE = set('vendor vendors node_modules third_party third-party pods bower_components packages-cache '
             'dist build .next .venv venv __pycache__ target coverage generated .cache frameworks '
             'plugins plagin-js plagin-css bootstrap bootstrap-icons audio .git'.split())
VENDOR = re.compile(r'^(?:jquery|bootstrap|paper-kit|plugins|svginject|nivo-lightbox|html5shiv|matchmedia|smoothscroll|modernizr|popper|swiper|fontawesome)(?:[._-]|$)')


def language(path, static=False):
    path = PurePosixPath(path.lower())
    if static and path.parts[:1] == ("dist",):
        path = PurePosixPath(*path.parts[1:])
    if IGNORE.intersection(path.parts[:-1]) or any(folder.endswith('.framework') for folder in path.parts[:-1]):
        return None
    if any(part in path.name for part in ('.min.', '.bundle.', '.generated.')) or VENDOR.match(path.name):
        return None
    return LANGUAGE.get(path.suffix.lstrip('.'))


def source_files(tree):
    """Apply the same file rules to the map, project counts and byte totals."""
    tree = list(tree)
    static = any(path.lower() == "dist/index.html" for path, _, _ in tree)
    for path, size, sha in tree:
        tag = language(path, static=static)
        if tag and size != 0:
            if type(size) is not int or size < 1 or not re.fullmatch(r'[0-9a-f]{40}', sha):
                raise ValueError('Unusable file metadata.')
            yield tag, size, sha


def summarize(trees):
    """Count shared bytes once per inventory and each language once per repository."""
    blobs = {}
    projects = Counter()
    scanned = with_code = 0
    for tree in trees:
        scanned += 1
        languages = set()
        for tag, size, sha in source_files(tree):
            # Presence follows the local file extension even for a shared blob.
            languages.add(tag)
            # Stable tie-break if the very same bytes appear under two extensions.
            if sha in blobs and size != blobs[sha][1]:
                raise ValueError('Inconsistent file size.')
            if sha not in blobs or tag < blobs[sha][0]:
                blobs[sha] = (tag, size)
        with_code += bool(languages)
        projects.update(languages)
    totals = Counter()
    for name,n in blobs.values():
        totals[name] += n

    def ranked(counts):
        return dict(sorted(counts.items(), key=lambda pair: (-pair[1], pair[0])))

    return dict(scanned=scanned, with_code=with_code, files=len(blobs),
                bytes=ranked(totals), projects=ranked(projects))
