"""Extraction / reconstruction des textes du site diagonia.fr pour la traduction."""
import json, re, os, sys, copy
from bs4 import BeautifulSoup, NavigableString, Comment

SRC = '/home/claude/site'
BLOCKS = {'p', 'div', 'li', 'ul', 'ol', 'h1', 'h2', 'h3', 'h4', 'h5', 'section', 'article', 'header', 'footer',
          'main', 'nav', 'figure', 'figcaption', 'table', 'tr', 'td', 'th', 'thead', 'tbody', 'details', 'summary',
          'dl', 'dt', 'dd', 'blockquote', 'form', 'aside', 'body', 'html', 'button', 'label'}
SKIP = {'script', 'style', 'svg'}
ATTRS = ['alt', 'aria-label', 'title', 'placeholder']
LD_KEYS = {'name', 'text', 'description', 'genre'}

PAGES = ['index.html', '404.html', 'regles/index.html', 'regles/jeu-de-societe/index.html',
         'regles/application/index.html', 'jouer/index.html', 'jeu-de-pieces/index.html', 'faq/index.html',
         'confidentialite/index.html', 'mentions-legales/index.html']


def has_text(el):
    for d in el.descendants:
        if isinstance(d, NavigableString) and not isinstance(d, Comment) and d.strip():
            if not any(p.name in SKIP for p in d.parents if p is not el and p is not None):
                return True
    return False


def is_unit(el):
    if el.name in SKIP or el.name in ('head', 'title'):
        return False
    if not has_text(el):
        return False
    for d in el.find_all(True):
        if d.name in BLOCKS and has_text(d):
            return False
    return True


def svg_protect(html):
    svgs = []
    def rep(m):
        svgs.append(m.group(0)); return '⟦S%d⟧' % (len(svgs) - 1)
    return re.sub(r'<svg.*?</svg>', rep, html, flags=re.S), svgs


def svg_restore(html, svgs):
    return re.sub('⟦S(\\d+)⟧', lambda m: svgs[int(m.group(1))], html)


def walk_units(soup):
    """Renvoie la liste des éléments 'unité' (blocs de texte) dans l'ordre."""
    out = []
    def rec(el):
        for c in el.children:
            if getattr(c, 'name', None) is None or c.name in SKIP:
                continue
            if is_unit(c):
                out.append(c)
            else:
                rec(c)
    rec(soup.body)
    return out


def ld_strings(obj, acc, key=None):
    if isinstance(obj, dict):
        for k, v in obj.items():
            ld_strings(v, acc, k)
    elif isinstance(obj, list):
        for v in obj:
            ld_strings(v, acc, key)
    elif isinstance(obj, str) and key in LD_KEYS and obj != 'Diagonia':
        acc.append(obj)


def extract():
    units = []
    def add(s):
        s = s.strip()
        if s and s not in units and not re.fullmatch(r'[\W\d_]*', s):
            units.append(s)
    for p in PAGES:
        soup = BeautifulSoup(open(os.path.join(SRC, p), encoding='utf-8').read(), 'html.parser')
        add(soup.title.string)
        for m in soup.find_all('meta'):
            if m.get('name') == 'description' or m.get('property') in ('og:title', 'og:description'):
                add(m['content'])
        for sc in soup.find_all('script', type='application/ld+json'):
            acc = []; ld_strings(json.loads(sc.string), acc); [add(a) for a in acc]
        for el in soup.find_all(True):
            for a in ATTRS:
                if el.get(a):
                    add(el[a])
        for t in soup.find_all('text'):
            add(t.get_text())
        for u in walk_units(soup):
            inner, _ = svg_protect(u.decode_contents())
            add(inner)
    return units


if __name__ == '__main__':
    u = extract()
    json.dump(u, open('/home/claude/i18n/fr.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(len(u), sum(len(x) for x in u))
