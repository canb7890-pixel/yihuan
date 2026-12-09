"""从 routes.py 生成 sitemap.xml。用法：python3 build_sitemap.py <输出路径> [文章编号,逗号分隔]"""
import sys
sys.path.insert(0,__file__.rsplit('/',1)[0])
from routes import routes,NOINDEX
ORIGIN='https://www.example.com/'   # 上线时换成正式域名
out,ids=sys.argv[1],(sys.argv[2].split(',') if len(sys.argv)>2 else [])
pages=routes()+['detail/'+i for i in ids if 'detail/'+i not in NOINDEX]
L=['<?xml version="1.0" encoding="UTF-8"?>','<!-- 由 测试/build_sitemap.py 生成；域名为占位；德信 / MK 相关文章不收录 -->','<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
for p in pages:
    for l in ['zh','en','vi','ko','km','th']:
        freq='hourly' if p.startswith('rates') else 'daily' if p.startswith(('list/','detail/')) else 'weekly'
        alts=''.join(f'<xhtml:link rel="alternate" hreflang="{hl}" href="{ORIGIN}{code}/{p}"/>' for code,hl in [('zh','zh-CN'),('en','en'),('vi','vi'),('ko','ko'),('km','km'),('th','th')])
        L.append(f'  <url><loc>{ORIGIN}{l}/{p}</loc>{alts}<xhtml:link rel="alternate" hreflang="x-default" href="{ORIGIN}zh/{p}"/><changefreq>{freq}</changefreq></url>')
L.append('</urlset>');open(out,'w').write('\n'.join(L)+'\n');print(len(pages)*6,'URLs ->',out)
