"""Construit diagonia.fr en 4 langues à partir des pages françaises + fichiers de traduction."""
import json, os, re, shutil, sys
from bs4 import BeautifulSoup
sys.path.insert(0, '/home/claude/i18n')
from tools import SRC, PAGES, ATTRS, LD_KEYS, walk_units, svg_protect, svg_restore

OUT = '/home/claude/out'
LANGS = ['fr', 'en', 'es', 'pt']
PREFIX = {'fr': '', 'en': '/en', 'es': '/es', 'pt': '/pt'}
LOCALE = {'fr': 'fr_FR', 'en': 'en_GB', 'es': 'es_ES', 'pt': 'pt_PT'}
LABEL = {'fr': 'Français', 'en': 'English', 'es': 'Español', 'pt': 'Português'}
SLUG = {  # chemin FR -> chemin par langue
    '/': {'en': '/', 'es': '/', 'pt': '/'},
    '/regles/': {'en': '/rules/', 'es': '/reglas/', 'pt': '/regras/'},
    '/regles/jeu-de-societe/': {'en': '/rules/board-game/', 'es': '/reglas/juego-de-mesa/', 'pt': '/regras/jogo-de-tabuleiro/'},
    '/regles/application/': {'en': '/rules/app/', 'es': '/reglas/aplicacion/', 'pt': '/regras/aplicacao/'},
    '/jouer/': {'en': '/play/', 'es': '/jugar/', 'pt': '/jogar/'},
    '/jeu-de-pieces/': {'en': '/tile-game/', 'es': '/juego-de-fichas/', 'pt': '/jogo-de-pecas/'},
    '/faq/': {'en': '/faq/', 'es': '/preguntas-frecuentes/', 'pt': '/perguntas-frequentes/'},
    '/confidentialite/': {'en': '/privacy/', 'es': '/privacidad/', 'pt': '/privacidade/'},
    '/mentions-legales/': {'en': '/legal-notice/', 'es': '/aviso-legal/', 'pt': '/aviso-legal/'},
}
EXTRA = {  # textes hors pages
    'switch': {'fr': 'Langue', 'en': 'Language', 'es': 'Idioma', 'pt': 'Idioma'},
    'video': {'fr': 'Vidéo de présentation de Diagonia', 'en': 'Diagonia trailer video',
              'es': 'Vídeo de presentación de Diagonia', 'pt': 'Vídeo de apresentação do Diagonia'},
}


def page_path(fr_file):
    p = '/' + fr_file[:-len('index.html')] if fr_file.endswith('index.html') else None
    return p


def url_for(fr_path, lang):
    if lang == 'fr':
        return fr_path
    return PREFIX[lang] + SLUG[fr_path][lang]


def map_href(h, lang):
    if lang == 'fr' or not h.startswith('/') or h.startswith('//'):
        return h
    path, frag = (h.split('#', 1) + [''])[:2]
    if path in SLUG:
        return url_for(path, lang) + ('#' + frag if frag else '')
    return h  # images, css, etc.


def tr_ld(obj, T, key=None):
    if isinstance(obj, dict):
        return {k: tr_ld(v, T, k) for k, v in obj.items()}
    if isinstance(obj, list):
        return [tr_ld(v, T, key) for v in obj]
    if isinstance(obj, str):
        if key in LD_KEYS and obj in T:
            return T[obj]
        if key in ('item', 'url') and obj.startswith('https://diagonia.fr/'):
            return obj  # remplacé plus bas
    return obj


def build_page(fr_file, lang, T):
    html = open(os.path.join(SRC, fr_file), encoding='utf-8').read()
    soup = BeautifulSoup(html, 'html.parser')
    t = (lambda s: T.get(s.strip(), s)) if lang != 'fr' else (lambda s: s)
    fr_path = page_path(fr_file)
    # textes
    if lang != 'fr':
        soup.title.string = t(soup.title.string)
        for m in soup.find_all('meta'):
            if m.get('name') == 'description' or m.get('property') in ('og:title', 'og:description'):
                m['content'] = t(m['content'])
        for el in soup.find_all(True):
            for a in ATTRS:
                if el.get(a):
                    el[a] = t(el[a])
        for x in soup.find_all('text'):
            x.string = t(x.get_text())
        for u in walk_units(soup):
            inner, svgs = svg_protect(u.decode_contents())
            key = inner.strip()
            if key in T:
                new = svg_restore(T[key], svgs)
                u.clear()
                u.append(BeautifulSoup(new, 'html.parser'))
        for sc in soup.find_all('script', type='application/ld+json'):
            obj = tr_ld(json.loads(sc.string), T)
            s = json.dumps(obj, ensure_ascii=False)
            sc.string = s
        for sc in soup.find_all('script'):
            if sc.string and 'Vidéo de présentation' in sc.string:
                sc.string = sc.string.replace(EXTRA['video']['fr'], EXTRA['video'][lang])
    soup.html['lang'] = lang
    # liens internes
    for a in soup.find_all(href=True):
        if a.name == 'a':
            a['href'] = map_href(a['href'], lang)
    for sc in soup.find_all('script', type='application/ld+json'):
        s = sc.string
        for frp in sorted(SLUG, key=len, reverse=True):
            s = s.replace('"https://diagonia.fr%s"' % frp, '"https://diagonia.fr%s"' % (url_for(frp, lang)))
        if lang != 'fr':
            s = s.replace('"inLanguage": "fr"', '"inLanguage": "%s"' % lang)
        sc.string = s
    # favicon : forcer le rechargement
    for l in soup.find_all('link', href=True):
        if l['href'] in ('/favicon.ico', '/favicon.png', '/apple-touch-icon.png'):
            l['href'] += '?v=2'
    head = soup.head
    if fr_path:
        full = 'https://diagonia.fr' + url_for(fr_path, lang)
        can = soup.find('link', rel='canonical')
        if can:
            can['href'] = full
        for m in soup.find_all('meta', property='og:url'):
            m['content'] = full
        # hreflang
        anchor = can or soup.find('meta', attrs={'name': 'description'})
        tags = []
        for L in LANGS:
            tags.append(soup.new_tag('link', rel='alternate', hreflang=L, href='https://diagonia.fr' + url_for(fr_path, L)))
        tags.append(soup.new_tag('link', rel='alternate', hreflang='x-default', href='https://diagonia.fr' + fr_path))
        for tg in reversed(tags):
            anchor.insert_after(tg)
    for m in soup.find_all('meta', property='og:locale'):
        m['content'] = LOCALE[lang]
        for L in LANGS:
            if L != lang:
                alt = soup.new_tag('meta', property='og:locale:alternate', content=LOCALE[L])
                m.insert_after(alt)
    # sélecteur de langue
    wrap = soup.select_one('header.top .wrap')
    if wrap:
        box = soup.new_tag('div', attrs={'class': 'lang', 'aria-label': EXTRA['switch'][lang]})
        for L in LANGS:
            target = url_for(fr_path, L) if fr_path else PREFIX[L] + '/'
            a = soup.new_tag('a', href=target, hreflang=L, lang=L, title=LABEL[L])
            a.string = L.upper()
            if L == lang:
                a['aria-current'] = 'true'
            box.append(a)
        wrap.append(box)
    return str(soup)


def out_path(fr_file, lang):
    p = page_path(fr_file)
    if p is None:
        return os.path.join(OUT, fr_file) if lang == 'fr' else None
    u = url_for(p, lang)
    return os.path.join(OUT, u.lstrip('/'), 'index.html')


def main():
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    shutil.copytree(SRC, OUT)
    T = {'fr': {}}
    for L in LANGS[1:]:
        T[L] = json.load(open('/home/claude/i18n/%s.json' % L, encoding='utf-8'))
        T[L] = {k.strip(): v for k, v in T[L].items()}
    for f in PAGES:
        for L in LANGS:
            op = out_path(f, L)
            if op is None:
                continue
            os.makedirs(os.path.dirname(op), exist_ok=True)
            open(op, 'w', encoding='utf-8').write(build_page(f, L, T[L]))
    # CSS du sélecteur
    css = open(os.path.join(OUT, 'style.css'), encoding='utf-8').read()
    css += ('\n.lang{display:flex;gap:2px;margin-left:auto}'
            '.lang a{text-decoration:none;color:var(--mut);font-size:13px;font-weight:700;letter-spacing:.04em;'
            'padding:6px 8px;border-radius:999px;min-width:36px;text-align:center}'
            '.lang a:hover{color:var(--txt);background:var(--bg2)}'
            '.lang a[aria-current]{color:var(--txt);background:var(--bg2)}'
            '@media(min-width:760px){.lang{margin-left:0}}\n')
    open(os.path.join(OUT, 'style.css'), 'w', encoding='utf-8').write(css)
    # sitemap
    rows = []
    prio = {'/': '1.0', '/regles/': '0.9', '/jouer/': '0.9', '/confidentialite/': '0.3', '/mentions-legales/': '0.2'}
    for frp in SLUG:
        alts = ''.join('<xhtml:link rel="alternate" hreflang="%s" href="https://diagonia.fr%s"/>' % (L, url_for(frp, L)) for L in LANGS)
        for L in LANGS:
            rows.append('  <url><loc>https://diagonia.fr%s</loc>%s<lastmod>2026-12-09</lastmod><priority>%s</priority></url>'
                        % (url_for(frp, L), alts, prio.get(frp, '0.8')))
    open(os.path.join(OUT, 'sitemap.xml'), 'w', encoding='utf-8').write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + '\n'.join(rows) + '\n</urlset>\n')
    print('ok', sum(len(fs) for _, _, fs in os.walk(OUT)), 'fichiers')


if __name__ == '__main__':
    main()


def apply_privacy():
    from privacy import P
    for L in LANGS:
        f = os.path.join(OUT, url_for('/confidentialite/', L).lstrip('/'), 'index.html')
        s = open(f, encoding='utf-8').read()
        a = s.index('<div class="wrap sec narrow prose">') + len('<div class="wrap sec narrow prose">')
        b = s.index('</div>\n</main>')
        s = s[:a] + '\n' + P[L] + '\n' + s[b:]
        open(f, 'w', encoding='utf-8').write(s)


def add_compte():
    d = os.path.join(OUT, 'compte-valide'); os.makedirs(d, exist_ok=True)
    shutil.copy('/home/claude/extra/compte-valide/index.html', d)


if __name__ == '__main__':
    apply_privacy(); add_compte(); print('confidentialité + compte-valide ok')
