import re,html,glob
o=[]
for f,t in [('son','Son'),('ground','Sols et ciels'),('feuillus','Feuillus'),('conif','Conifères, bois et rochers'),('sousbois','Sous-bois')]:
    o.append(f'<h3>{t}</h3>'); tab=False
    for l in open(f'assets/CREDITS_{f}.md').read().split('\n'):
        l=l.strip()
        def inl(x):
            x=html.escape(x); x=re.sub(r'\*\*(.+?)\*\*',r'<b>\1</b>',x); x=re.sub(r'`(.+?)`',r'\1',x); x=re.sub(r'\[([^\]]+)\]\((https?://[^)]+)\)',r'<a href="\2" target="_blank" rel="noopener">\1</a>',x); return re.sub(r'(?<!")(https?://[^\s<)]+)',lambda m:f'<a href="{m[1]}" target="_blank" rel="noopener">{re.sub("^https?://(www.)?","",m[1])[:38]}</a>',x) if 'href' not in x else x
        if l.startswith('|'):
            if re.match(r'^\|[\s\-|:]+\|$',l): continue
            if not tab: o.append('<table>'); tab=True
            o.append('<tr>'+''.join(f'<td>{inl(c.strip())}</td>' for c in l.strip('|').split('|'))+'</tr>'); continue
        if tab: o.append('</table>'); tab=False
        if not l or l.startswith('# '): continue
        o.append(f'<h4>{inl(l.lstrip("# "))}</h4>' if l.startswith('#') else f'<p>{inl(l.lstrip("- "))}</p>')
    if tab: o.append('</table>')
o.append('<h3>Moteur</h3><p>three.js (MIT), meshoptimizer (MIT).</p>')
open('assets/credits.txt','w').write('\n'.join(o))
