"""易换官网回归测试。用法：python3 -I test_site.py <index.html>
覆盖：本地文件模式（# 网址）与服务器模式（真实路径）两种打开方式；每页渲染、报错、横向滚动、h1；
SEO 标签（title / description 唯一、canonical、hreflang、robots、JSON-LD）；站内链接可达；核心功能；运营后台。"""
import sys,asyncio,json,re,threading,http.server,functools
import os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from routes import routes,NOINDEX,PAIRS
from playwright.async_api import async_playwright
SRC=os.path.abspath(sys.argv[1]); PORT=8799; U=f'http://127.0.0.1:{PORT}/yihuan-proto/'
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith('/frame.html'):
            self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.end_headers()
            self.wfile.write(b'<!doctype html><iframe id="f" src="/yihuan-proto/#/site/home" style="width:1280px;height:900px;border:0"></iframe>');return
        if self.path.startswith('/yihuan-proto/'):
            self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.end_headers();self.wfile.write(open(SRC,'rb').read())
        else: self.send_response(404);self.end_headers()
    def log_message(self,*a):pass
srv=http.server.ThreadingHTTPServer(('127.0.0.1',PORT),H);threading.Thread(target=srv.serve_forever,daemon=True).start()
FAIL=[];WARN=[]
def fail(m):FAIL.append(m)
SEO_JS="""(()=>{const q=s=>document.querySelector(s);let ld=[],bad=0;document.querySelectorAll('script[type="application/ld+json"]').forEach(e=>{try{ld.push(JSON.parse(e.textContent)['@type'])}catch(x){bad++}});
return {title:document.title,desc:(q('meta[name=description]')||{}).content||'',robots:(q('meta[name=robots]')||{}).content||'',canon:(q('link[rel=canonical]')||{}).href||'',
alt:[...document.querySelectorAll('link[rel=alternate][hreflang]')].map(e=>e.hreflang+'|'+e.href),ld,bad,h1:document.querySelectorAll('#site h1').length,
lang:document.documentElement.lang,soon:document.querySelectorAll('#site [data-w-soon]').length,
links:[...document.querySelectorAll('#site a[href]')].map(a=>a.getAttribute('href')),gos:[...document.querySelectorAll('#site [data-w-go]')].map(a=>a.dataset.wGo)}})()"""
KNOWN=None
def known(key):
    key=key.strip('/')
    if key in ('','home'):return True
    if key in KNOWN:return True
    return bool(re.fullmatch(r'(detail/[A-Z]{2}\d+|list/(tutorial|faq|news|risk)(/c\d+)?)',key))
async def main():
    global KNOWN
    KNOWN=set(routes())
    async with async_playwright() as p:
        b=await p.chromium.launch()
        # ---------- 服务器模式：每页 SEO ----------
        pg=await b.new_page(viewport={'width':1440,'height':900});errs=[]
        pg.on('pageerror',lambda e:errs.append(str(e)));pg.on('console',lambda m:errs.append(m.text) if m.type=='error' and 'favicon' not in m.text else None)
        await pg.goto(U+'zh/');await pg.wait_for_timeout(500)
        details=await pg.evaluate("S.contents.filter(c=>c.status==='published').map(c=>'detail/'+c.id)")
        allr=routes()+details
        LANGS=['zh','en','vi','ko','km','th']
        HTML_LANG={'zh':'zh-CN','en':'en','vi':'vi','ko':'ko','km':'km','th':'th'}
        seen={L:{} for L in LANGS};soon_total=0;linkset=set()
        for L in LANGS:
            for r in allr:
                errs.clear()
                await pg.goto(U+L+'/'+r);await pg.wait_for_timeout(250)
                d=await pg.evaluate(SEO_JS)
                tag=f'[{L}/{r or "home"}]'
                if errs:fail(f'{tag} 脚本报错: {errs[:2]}')
                if not d['title'] or d['title'] in seen[L]:fail(f'{tag} title 为空或与 {seen[L].get(d["title"])} 重复: {d["title"]}')
                seen[L].setdefault(d['title'],r)
                dk='D:'+d['desc']
                if dk in seen[L]:fail(f'{tag} description 与 {seen[L][dk]} 重复')
                seen[L].setdefault(dk,r)
                if len(d['desc'])<20:fail(f'{tag} description 过短')
                exp=U+L+'/'+r
                if d['canon']!=exp:fail(f'{tag} canonical 错: {d["canon"]}')
                alts=dict(x.split('|') for x in d['alt'])
                want_alt={HTML_LANG[x]:U+x+'/'+r for x in LANGS}
                want_alt['x-default']=U+'zh/'+r
                if any(alts.get(hk)!=hv for hk,hv in want_alt.items()):fail(f'{tag} hreflang 错: {alts}')
                want='noindex,follow' if r in NOINDEX else 'index,follow'
                if d['robots']!=want:fail(f'{tag} robots={d["robots"]} 期望 {want}')
                if d['bad'] or 'Organization' not in d['ld']:fail(f'{tag} JSON-LD 异常 {d["ld"]} bad={d["bad"]}')
                if r and 'BreadcrumbList' not in d['ld']:fail(f'{tag} 缺 BreadcrumbList')
                if r.startswith('detail/') and 'Article' not in d['ld']:fail(f'{tag} 缺 Article')
                if r=='list/faq' and 'FAQPage' not in d['ld']:fail(f'{tag} 缺 FAQPage')
                if d['h1']!=1:fail(f'{tag} h1 数量 {d["h1"]}')
                if d['lang']!=HTML_LANG[L]:fail(f'{tag} html lang={d["lang"]}')
                soon_total+=d['soon']
                for h in d['links']:
                    if h.startswith('/yihuan-proto/'):
                        k=h[len('/yihuan-proto/'):];k=re.sub(r'^(zh|en|vi|ko|km|th)/?','',k)
                        if not known(k):fail(f'{tag} 链接指向未知页面 {h}')
                for g in d['gos']:
                    if not known(g):fail(f'{tag} data-w-go 指向未知页面 {g}')
        print(f'服务器模式：检查 {len(allr)*len(LANGS)} 个页面')
        if soon_total:WARN.append(f'仍有 {soon_total} 处「页面待设计」占位链接（各页累计，含页脚）')
        # ---------- 核心功能 ----------
        errs.clear()
        await pg.goto(U+'zh/rates');await pg.wait_for_timeout(400)
        await pg.select_option('#wf','USDT');await pg.select_option('#wt','PHP');await pg.fill('#wa','100');await pg.dispatch_event('#wa','input');await pg.wait_for_timeout(150)
        o=await pg.text_content('#wo')
        if o.strip()!='6,375.00' and o.strip()!='6,375':fail(f'计算器 100 USDT→PHP 结果 {o}')
        await pg.goto(U+'zh/');await pg.wait_for_timeout(400)
        await pg.click('.w-qpairs button >> nth=1');await pg.wait_for_timeout(300)
        v=await pg.evaluate("[wf.value,wt.value]")
        if v!=['USDT','VND']:fail(f'首页快捷组合未填入计算器: {v}')
        await pg.click('.w-ft a[data-w-go="city/manila"]');await pg.wait_for_timeout(300)
        if await pg.evaluate("!!document.querySelector('.w-ft .fb,.w-ft .ch,.w-ft .cp') || document.body.innerText.includes('版权所有') || document.body.innerText.includes('中文官方频道')"):fail('页脚品牌区应已删除')
        if not await pg.evaluate("!!document.querySelector('.w-dock [data-w-proto]') && !!document.querySelector('.w-dock [data-w-kf]') && !!document.querySelector('.w-dock a.dl[data-w-go=\"download\"]')"):fail('右侧悬浮按钮缺失')
        await pg.click('[data-w-lang]');await pg.click('[data-w-setlang="en"]');await pg.wait_for_timeout(300)
        if not (await pg.evaluate('location.pathname')).endswith('/en/city/manila'):fail('语言切换后路径不对')
        opts=await pg.evaluate("[...document.querySelectorAll('[data-w-setlang]')].map(o=>o.dataset.wSetlang).join(',')")
        if opts!='zh,en,vi,ko,km,th':fail(f'语言选项不对 {opts}')
        await pg.go_back();await pg.wait_for_timeout(300)
        if not (await pg.evaluate('location.pathname')).endswith('/zh/'):fail(f"后退路径不对 {await pg.evaluate('location.pathname')}")
        await pg.click('[data-w-dl] >> nth=0');await pg.wait_for_timeout(300)
        if not await pg.evaluate("!!document.querySelector('#layer') && document.querySelector('#layer').innerText.includes('iPhone')"):fail('下载弹窗未打开')
        await pg.goto(U+'zh/apply');await pg.wait_for_timeout(400)
        btn=await pg.query_selector('#wform [type=submit], #wform button.w-btn.blue')
        if btn:
            await btn.click();await pg.wait_for_timeout(300)
            if await pg.evaluate("document.querySelectorAll('.w-f.er').length")==0:fail('合作申请空提交未显示校验错误')
        else:fail('找不到合作申请提交按钮')
        await pg.goto(U+'#/site/service');await pg.wait_for_timeout(400)
        if not (await pg.evaluate('location.pathname')).endswith('/zh/service'):fail('旧 # 链接未跳转到路径')
        await pg.goto(U+'zh/rates');await pg.wait_for_timeout(300);await pg.click('[data-w-back]');await pg.wait_for_timeout(400)
        if not await pg.evaluate("!document.querySelector('.app').hidden"):fail('返回运营后台失败')
        for a in ['#/contents','#/slots','#/cats','#/apps','#/settings','#/fx']:
            await pg.goto(U+a);await pg.wait_for_timeout(300)
            if not await pg.evaluate("!document.querySelector('.app').hidden && document.querySelector('.app').innerText.length>60"):fail(f'后台 {a} 未正常渲染')
        # 链接改为 <a> 后：点击不整页刷新、手机抽屉菜单、文章卡片
        await pg.goto(U+'zh/');await pg.wait_for_timeout(400);await pg.evaluate("window.__alive=1")
        await pg.click('.w-nav a[data-w-go="academy"]');await pg.wait_for_timeout(300)
        if not (await pg.evaluate("location.pathname")).endswith('/zh/academy') or not await pg.evaluate("window.__alive===1"):fail('导航链接点击后整页刷新或路径错误')
        await pg.click('a.w-card >> nth=0');await pg.wait_for_timeout(300)
        if '/zh/detail/' not in await pg.evaluate("location.pathname") or not await pg.evaluate("window.__alive===1"):fail('文章卡片点击异常')
        await pg.set_viewport_size({'width':390,'height':844});await pg.goto(U+'zh/');await pg.wait_for_timeout(400)
        await pg.click('[data-w-menu].w-burger');await pg.wait_for_timeout(200)
        await pg.click('.w-drawer-panel a[data-w-go="rates"]');await pg.wait_for_timeout(300)
        if not (await pg.evaluate("location.pathname")).endswith('/zh/rates') or not await pg.evaluate("document.querySelector('.w-drawer').hidden"):fail('手机抽屉菜单导航异常')
        vis=lambda c: pg.evaluate(f"(()=>{{const e=document.querySelector('.w-dock .{c}');return !!e&&e.offsetParent!==null}})()")
        if await vis('tg') or not await vis('tgl'):fail('手机上悬浮按钮没有收成一个')
        await pg.click('[data-w-dock]');await pg.wait_for_timeout(150)
        if not (await vis('tg') and await vis('cs') and await vis('dl')):fail('手机上点开悬浮按钮后没有展开三个按钮')
        await pg.goto(U+'zh/download');await pg.wait_for_timeout(300);await pg.click('[data-w-dock]');await pg.wait_for_timeout(150)
        if await vis('dl'):fail('下载页不该再显示下载悬浮按钮')
        # 手机版：底部下载条、页脚折叠、系统识别、内置浏览器提示
        if await pg.evaluate("!!document.querySelector('.w-appbar')"):fail('下载页不该出现底部下载条')
        await pg.goto(U+'zh/');await pg.wait_for_timeout(300)
        if not await pg.evaluate("(()=>{const e=document.querySelector('.w-appbar');return !!e&&e.offsetParent!==null||getComputedStyle(e).position==='fixed'&&getComputedStyle(e).display!=='none'})()"):fail('手机首页没有底部下载条')
        if await pg.evaluate("document.querySelector('.w-ft .cols>div>a').offsetParent!==null"):fail('手机页脚应默认折叠')
        await pg.click('[data-w-ftg] >> nth=0');await pg.wait_for_timeout(100)
        if await pg.evaluate("document.querySelector('.w-ft .cols>div>a').offsetParent===null"):fail('手机页脚点标题后没有展开')
        await pg.evaluate("window.__INAPP=true");await pg.click('.w-appbar [data-w-dl]');await pg.wait_for_timeout(200)
        if '在浏览器中打开' not in await pg.evaluate("document.body.innerText"):fail('App 内置浏览器里没有提示在浏览器中打开')
        await pg.evaluate("window.__INAPP=false;closeLayer();window.__OS='android'");await pg.click('.w-appbar [data-w-dl]');await pg.wait_for_timeout(200)
        if await pg.evaluate("(()=>{const b=[...document.querySelectorAll('.w-qrm .btn')].map(x=>x.innerText);return b[0]})()")!='Android':fail('安卓手机下载弹窗没有把 Android 排在前面')
        await pg.evaluate("closeLayer()");await pg.click('[data-w-abx]');await pg.wait_for_timeout(100)
        await pg.goto(U+'zh/rates');await pg.wait_for_timeout(200)
        await pg.evaluate("window.__OS='android';renderSite(['download'])");await pg.wait_for_timeout(200)
        if await pg.evaluate("(document.querySelector('.w-dlbox.one')||{}).dataset?.os")!='android':fail('下载页没有按当前手机系统展示')
        if await pg.evaluate("document.querySelectorAll('.w-dlbox.one .w-btn[data-w-dl]').length")!=1:fail('识别到手机系统后应只给一个主下载按钮')
        if await pg.evaluate("document.querySelector('.w-dlbox.one .alt [data-w-dl]').dataset.wDl")!='ios':fail('识别到安卓后缺少「下载 iPhone 版」备用入口')
        await pg.evaluate("window.__BRAND='huawei';renderSite(['download'])");await pg.wait_for_timeout(150)
        if not await pg.evaluate("!!document.querySelector('.w-dlbox.one .note a[data-w-go=\"detail/TU20261009\"]')"):fail('华为手机没有推荐华为鸿蒙安装教程')
        await pg.evaluate("window.__OS='ios';window.__BRAND='';renderSite(['download'])");await pg.wait_for_timeout(150)
        if await pg.evaluate("document.querySelector('.w-dlbox.one .w-btn').dataset.wDl")!='ios' or await pg.evaluate("!!document.querySelector('.w-dlbox .qr')"):fail('iPhone 访问时应只给 iPhone 下载、不显示二维码')
        await pg.evaluate("window.__BRAND=undefined")
        await pg.evaluate("window.__OS=undefined;APPBAR_OFF=false")
        for w in (360,390):
            await pg.set_viewport_size({'width':w,'height':800})
            for l in ('en','vi','th'):
                await pg.goto(U+l+'/');await pg.wait_for_timeout(250)
                if await pg.evaluate("document.documentElement.scrollWidth")>w:fail(f'{w} 宽 {l} 首页横向溢出')
        await pg.set_viewport_size({'width':1440,'height':900})
        await pg.goto(U+'zh/limits');await pg.wait_for_timeout(300)
        if await pg.evaluate("document.querySelectorAll('#site [data-w-soon]').length"):fail('仍有页面待设计占位链接')
        # 文案回归（2026-12-07 定稿的修改）
        txt=lambda: pg.evaluate("document.querySelector('#site').innerText")
        for path in ['zh/','zh/download','zh/guide/transfer','zh/complaints','zh/crypto-withdrawal','zh/detail/FQ20261003']:
            await pg.goto(U+path);await pg.wait_for_timeout(250)
            if '你' in await txt():fail(f'{path} 仍有「你」')
        await pg.goto(U+'zh/limits');await pg.wait_for_timeout(250);t=await txt()
        if '分多笔' in t or '请联系 7×24 在线客服处理' not in t:fail('限额页超出范围文案未更新')
        await pg.goto(U+'zh/');await pg.wait_for_timeout(250);t=await txt()
        if '换汇 0 手续费，秒级到账' not in t or '157 USDT' in t or '\n157\n' in t:fail('首页服务卡或金额未更新')
        await pg.goto(U+'zh/rates');await pg.wait_for_timeout(250)
        if '156.86 USDT' not in await txt():fail('如何换算金额未统一为 156.86')
        rt=await txt()
        for gone in ['仅展示常用币种','全部换出币种分页列出','点选汇率','走势供演示','正式环境改为汇率接口','前 6 行']:
            if gone in rt:fail(f'汇率页仍有原型说明「{gone}」')
        if '越南盾' not in rt:fail('全量汇率第一页缺少新增币种')
        if await pg.evaluate("document.querySelector('#w-rchart').hidden"):fail('打开汇率页时走势图未默认展开')
        if not await pg.evaluate('''()=>{const t=document.querySelector('#w-rates .w-tblw').getBoundingClientRect(),p=document.querySelector('#w-rates .w-rpager').getBoundingClientRect(),c=document.querySelector('#w-rchart').getBoundingClientRect();return t.bottom<=p.top+1 && p.bottom<=c.top+1 && p.top-t.bottom<48}'''):fail('汇率分页器不在表格和走势图之间')
        if '菲律宾比索 → 泰铢' not in await txt():fail('默认走势不是第一格')
        on=await pg.evaluate("document.querySelector('#w-rates button.cell.on').textContent")
        if on!='÷1.884':fail(f'默认选中格子不是 ÷1.884：{on}')
        if '近1个月' not in await txt() or '2025' in await pg.inner_text('#w-rchart .stat'):fail('默认周期不是近1个月')
        await pg.click('#w-rates [data-rrange="1y"]');await pg.wait_for_timeout(150)
        if '2025-12-08' not in await pg.inner_text('#w-rchart .stat'):fail('近1年走势未展开')
        await pg.click('#w-rates [data-rrange="7d"]');await pg.wait_for_timeout(150)
        if '2025' in await pg.inner_text('#w-rchart .stat'):fail('近7天跨度过长')
        await pg.click('#w-rates button.cell >> nth=1')
        await pg.wait_for_timeout(150)
        if await pg.evaluate("document.querySelector('#w-rchart').hidden"):fail('点击汇率后走势图未打开')
        await pg.click('#w-rates [data-rpage="1"]')
        await pg.wait_for_timeout(150)
        if '欧元' not in await txt():fail('汇率表第二页未翻出')
        await pg.goto(U+'en/rates');await pg.wait_for_timeout(250)
        if '1 month' not in await txt() or '1 year' not in await txt():fail('英文周期切换缺失')
        await pg.goto(U+'zh/rates/usdt-php');await pg.wait_for_timeout(250)
        if '100 PHP' not in await txt() or '64 PHP' in await txt():fail('反向换算表未改为整数金额')
        for c,cur in [('tokyo','JPY'),('hong-kong','HKD'),('kuala-lumpur','MYR')]:
            await pg.goto(U+'zh/city/'+c);await pg.wait_for_timeout(250);t=await txt()
            if f'USDT → {cur}' not in t or '请在 App 内查询' in t:fail(f'城市页 {c} 未显示 {cur} 汇率')
        for fa,fb in PAIRS:
            slug=f'{fa}-{fb}'.lower()
            await pg.goto(U+'zh/rates/'+slug);await pg.wait_for_timeout(180)
            if not (await pg.evaluate('location.pathname')).endswith('/zh/rates/'+slug):fail(f'收录页打不开 {slug}')
        await pg.goto(U+'zh/rates/php-twd');await pg.wait_for_timeout(250)
        if not (await pg.evaluate('location.pathname')).endswith('/zh/'):fail('未收录的 php-twd 没有回到首页')
        for c,cur in [('hanoi','VND'),('ho-chi-minh-city','VND'),('manila','PHP'),('kuala-lumpur','MYR'),('singapore','SGD'),('hong-kong','HKD'),('tokyo','JPY')]:
            await pg.goto(U+'zh/city/'+c);await pg.wait_for_timeout(180)
            links=await pg.evaluate("[...document.querySelectorAll('.w-plinks span')].map(e=>e.textContent)")
            if not any(cur in x for x in links):fail(f'城市页 {c} 没有包含 {cur} 的相关组合')
        await pg.goto(U+'zh/');await pg.wait_for_timeout(200)
        await pg.evaluate("RATE_FAIL=true;renderSite(['home'])");await pg.wait_for_timeout(150)
        if await pg.evaluate('''()=>{const t=[...document.querySelectorAll('.w-board .rt .w-qrate')].map(e=>e.textContent);return !t.length||t.some(x=>/\\d/.test(x))||t.some(x=>!x.includes('暂无报价'))}'''):fail('接口失败时首页汇率条仍出现数字')
        await pg.evaluate("renderSite(['service'])");await pg.wait_for_timeout(150)
        if await pg.evaluate('''()=>{const t=[...document.querySelectorAll('.w-rlist .w-qrate')].map(e=>e.textContent);return !t.length||t.some(x=>/\\d/.test(x))||t.some(x=>!x.includes('暂无报价'))}'''):fail('接口失败时服务页常用汇率仍出现数字')
        await pg.evaluate("RATE_FAIL=false");await pg.goto(U+'zh/rates/usdt-jpy');await pg.wait_for_timeout(200)
        await pg.evaluate("QUOTE_GAP=new Set(['usdt-jpy']);renderSite(['rates','usdt-jpy'])");await pg.wait_for_timeout(150)
        if not (await pg.evaluate('location.pathname')).endswith('/zh/rates/usdt-jpy'):fail('暂停报价不该离开收录页')
        big=await pg.evaluate("(document.querySelector('.w-pbig b')||{}).textContent||''")
        if '暂停报价' not in big or re.search(r'\\d', big):fail(f'无报价收录页主数字不对：{big}')
        await pg.evaluate("QUOTE_GAP=new Set();renderSite(['home'])")
        await pg.goto(U+'#/fx');await pg.wait_for_timeout(300)
        fx=await pg.evaluate("document.querySelector('.app').innerText")
        if '不在收录名单' not in fx or 'THB' not in fx:fail('汇率展示未标出未收录的热门对')
        if not await pg.evaluate("document.querySelector('#fxSave').disabled"):fail('含未收录币种对时仍可保存')
        await pg.goto(U+'zh/guide/transfer');await pg.wait_for_timeout(250)
        if not await pg.evaluate("!!document.querySelector('a[data-w-go=\"detail/TU20261011\"]')"):fail('新手汇款指南第 5 步未链到「如何转账」')
        # 领导意见（2026-12-08）
        await pg.goto(U+'zh/');await pg.wait_for_timeout(250);t=await txt()
        for must in ['换汇免手续费，确认即到账','无需审核，秒级到账','一站式服务','多重验证，守护账户与资金','登录保护','支付保护','验证码防盗刷','易夺宝','红包','40 余种货币通兑·特有黄金交付·极速到账']:
            if must not in t:fail(f'首页缺少「{must}」')
        if '上百种' in t:fail('首页仍有「上百种」')
        if '合作商家' in t or '彩云之南' in t:fail('首页不该放合作商家')
        await pg.goto(U+'zh/apply');await pg.wait_for_timeout(250)
        if not await pg.evaluate('''()=>{const hs=[...document.querySelectorAll('#site h2')].map(h=>h.textContent.trim());const a=hs.indexOf('合作流程'),b=hs.indexOf('合作商家'),c=hs.indexOf('提交合作申请');return a>=0&&b>a&&c>b&&document.querySelectorAll('.w-merch a').length===0&&document.querySelectorAll('.w-mtile').length===4}'''):fail('商务合作页合作商家不在合作流程和申请表之间')
        await pg.goto(U+'zh/');await pg.wait_for_timeout(200)
        if await pg.evaluate("document.querySelectorAll('.w-hero-dots button').length")!=3:fail('默认首屏不是三张')
        if await pg.evaluate("!!document.querySelector('.w-hero-slide .w-btn')"):fail('轮播图片上不该有按钮')
        if not await pg.evaluate("!!document.querySelector('.w-hero-cta .w-btn.white')"):fail('查询汇率按钮不在轮播图外面')
        await pg.click('.w-hero-dots button:nth-child(2)')
        if not await pg.evaluate("document.querySelectorAll('.w-hero-slide')[1].classList.contains('on')"):fail('轮播未切到第二张')
        if await pg.evaluate("document.querySelectorAll('#site h1').length")!=1:fail('首屏应只有一个 h1')
        # 新手教程分类和标题与现网一致
        cats=await pg.evaluate("S.cats.tutorial.map(c=>c.zh).join('|')")
        if cats!='易换APP使用教程|德信教程|MK教程|MK飞投教程':fail(f'教程分类与现网不一致: {cats}')
        want={'c1':['如何注册','如何登录','如何充值','如何转账','如何提现','如何换汇','如何扫码','生活缴费'],'c2':['下载信任教程','注册登录教程','存款教程','取款教程'],'c3':['存款教程','取款教程'],'c4':['存款教程','取款教程']}
        for cid,ts in want.items():
            got=await pg.evaluate(f"S.contents.filter(c=>c.type==='tutorial'&&c.cat==='{cid}'&&c.status==='published').sort((a,b)=>new Date(b.publishedAt)-new Date(a.publishedAt)).map(c=>c.data.zh.title)")
            if got[:len(ts)]!=ts:fail(f'{cid} 教程标题或顺序与现网不一致: {got}')
            if cid!='c1' and len(got)!=len(ts):fail(f'{cid} 多出了现网没有的教程: {got}')
        ids=await pg.evaluate("S.contents.map(c=>c.id)")
        if len(ids)!=len(set(ids)):fail('内容编号有重复')
        await pg.goto(U+'zh/academy');await pg.wait_for_timeout(300)
        if await pg.evaluate("[...document.querySelectorAll('.w-pcats button')].map(b=>b.dataset.wGo).join(',')")!='list/tutorial/c2,list/tutorial/c3,list/tutorial/c4':fail('合作方教程缺少德信、MK、MK飞投三个入口')
        # 后台「分类管理 → 调整顺序」能配置出前台教程列表的顺序
        T="[...document.querySelectorAll('.w-g3 > *')].map(x=>(x.querySelector('h3,b,strong')||x).innerText.split('\\n')[0])"
        await pg.goto(U+'#/cats');await pg.wait_for_timeout(300)
        await pg.click('[data-act="ord"][data-i="0"]');await pg.wait_for_timeout(150)
        for _ in range(6):
            i=(await pg.evaluate("[...document.querySelectorAll('#tol .tt b')].map(x=>x.innerText)")).index('如何扫码')
            if i==0:break
            await pg.click(f'#tol [data-mv="-1"][data-i="{i}"]')
        for _ in range(3):
            i=(await pg.evaluate("[...document.querySelectorAll('#tol .tt b')].map(x=>x.innerText)")).index('如何扫码')
            if i==0:break
            await pg.click(f'#tol [data-mv="-1"][data-i="{i}"]')
        await pg.click('#okBtn');await pg.wait_for_timeout(150)
        await pg.evaluate("siteGo('list/tutorial/c1')");await pg.wait_for_timeout(250)
        if (await pg.evaluate(T))[:2]!=['如何扫码','如何注册']:fail('后台调整教程顺序后，前台分类列表没有按新顺序展示')
        await pg.goto(U+'#/cats');await pg.wait_for_timeout(300)
        await pg.click('[data-act="ord"][data-i="2"]');await pg.wait_for_timeout(150);await pg.click('#tol [data-mv="1"][data-i="0"]');await pg.click('[data-act="close"]')
        await pg.evaluate("siteGo('list/tutorial/c3')");await pg.wait_for_timeout(250)
        if await pg.evaluate(T)!=['存款教程','取款教程']:fail('教程顺序弹窗点取消后不应生效')
        nid=await pg.evaluate("nextId('tutorial')")
        if await pg.evaluate(f"S.contents.some(c=>c.id==='{nid}')"):fail('新建内容的编号和已有内容重复')
        # 下载页简化为一屏
        await pg.goto(U+'zh/download');await pg.wait_for_timeout(300)
        if await pg.evaluate("!!document.querySelector('#site .w-osg, #site .w-svc, #site .w-warn')"):fail('下载页还留着简化前的区块')
        if await pg.evaluate("[...document.querySelectorAll('.w-dlbox [data-w-dl]')].map(b=>b.dataset.wDl).sort().join(',')")!='android,ios':fail('下载页缺少 iPhone / Android 按钮')
        if not await pg.evaluate("!!document.querySelector('.w-dlbox .qr img')"):fail('电脑上的下载页缺少二维码')
        await pg.goto(U+'zh/');await pg.wait_for_timeout(300)
        await pg.evaluate("HERO={slides:[{id:'a',kind:'img',imgs:{zh:{pc:'zh.jpg',alt:'中'},en:{pc:'en.jpg',m:'en-m.jpg',alt:'EN'}}}]};SL='vi';renderSite(['home'])");await pg.wait_for_timeout(150)
        if await pg.evaluate("document.querySelector('.w-hero-slide img').getAttribute('src')")!='en.jpg':fail('越南语没有图时应显示英文图')
        if await pg.evaluate("document.querySelector('.w-hero-slide source').getAttribute('srcset')")!='en-m.jpg':fail('手机图没有按语言取')
        if await pg.evaluate("document.querySelectorAll('#site h1').length")!=1:fail('没有默认首屏时也要保留一个 h1')
        await pg.evaluate("HERO=null;SL='zh';renderSite(['home'])");await pg.wait_for_timeout(150)
        if not await pg.evaluate("(()=>{const b=document.querySelector('.w-hero-cta .w-btn.white').getBoundingClientRect();return b.width>0})()"):fail('切换时按钮不见了')
        await pg.evaluate("renderSite(['home'])");await pg.wait_for_timeout(4500)
        if not await pg.evaluate("document.querySelectorAll('.w-hero-slide')[1].classList.contains('on')"):fail('4 秒未自动切到下一张')
        if '40+' not in await txt():fail('轮播时汇率条不见了')
        await pg.goto(U+'#/hero');await pg.wait_for_timeout(250)
        if '首页首屏' not in await pg.evaluate("document.body.innerText") or await pg.evaluate("document.querySelectorAll('.hcard').length")!=3:fail('后台首页首屏不是三张')
        await pg.goto(U+'en/');await pg.wait_for_timeout(250);t=await txt()
        if '40+ currencies · Gold delivery · Fast settlement' not in t:fail('英文下载区未改为 40+')
        if 'Dexin' in t:fail('英文仍写 Dexin，应改为 DX')
        await pg.goto(U+'vi/');await pg.wait_for_timeout(250);t=await txt()
        if 'Tỷ giá theo thị trường' not in t or '实时汇率' in t or '“Yi”' in t:fail('越南语首页未切换')
        if 'PHP' not in t:fail('越南语首页币种缩写丢失')
        await pg.goto(U+'ko/');await pg.wait_for_timeout(200)
        if '실시간 환율' not in await txt():fail('韩语首页未切换')
        await pg.goto(U+'km/');await pg.wait_for_timeout(200)
        if 'អត្រាតាមទីផ្សារ' not in await txt():fail('高棉语首页未切换')
        await pg.goto(U+'th/');await pg.wait_for_timeout(200)
        if 'อัตราตามตลาด' not in await txt():fail('泰语首页未切换')
        await pg.goto(U+'vi/rates');await pg.wait_for_timeout(200)
        if 'USDT' not in await txt() or 'PHP' not in await txt():fail('越南语汇率页缩写丢失')
        if 'Hundreds of currencies' in t:fail('英文下载区仍有 Hundreds of currencies')
        for gone in ['免收换汇手续费','换汇无需审核','一站式资金服务','用户评价','账户安全，订单可查']:
            if gone in t:fail(f'首页仍有「{gone}」')
        await pg.goto(U+'zh/service');await pg.wait_for_timeout(250)
        if '支持 MK、德信充值与提现、红包' not in await txt():fail('服务页娱乐模式未加红包')
        await pg.goto(U+'zh/about');await pg.wait_for_timeout(250);t=await txt()
        if '我们的团队' in t or '团队照片' in t:fail('关于我们仍有「我们的团队」')
        # 关于我们并入旧官网内容、下载入口（2026-12-08）
        await pg.goto(U+'zh/about');await pg.wait_for_timeout(250);t=await txt()
        for must in ['新一代互联网银行','覆盖全球多个国家','支持定制需求服务','每日更新最优惠汇率','我们的优势','安全保证','快速国际汇款','优惠汇率','联系我们']:
            if must not in t:fail(f'关于我们缺少「{must}」')
        if '我们的使命' in t:fail('关于我们仍有重复的「我们的使命」')
        await pg.goto(U+'zh/');await pg.wait_for_timeout(250)
        await pg.click('.w-tools a[data-w-go="download"]');await pg.wait_for_timeout(300)
        if not (await pg.evaluate("location.pathname")).endswith('/zh/download') or '下载易换 App' not in await txt():fail('顶部「下载 App」未进入下载页')
        # 嵌在预览框里（如 Claude 预览）：站内链接必须是 # 地址，点击不跳出
        fp=await b.new_page(viewport={'width':1300,'height':950})
        await fp.goto(f'http://127.0.0.1:{PORT}/frame.html');await fp.wait_for_timeout(800)
        fr=fp.frame_locator('#f')
        fh=fp.frames[1]
        bad=await fh.evaluate("[...document.querySelectorAll('#site a[href]')].map(a=>a.getAttribute('href')).filter(h=>!h.startsWith('#')&&!/^(https?:|mailto:|tel:)/.test(h))")
        if bad:fail(f'预览框内仍有非 # 站内链接 {bad[:3]}')
        await fh.click('.w-nav a[data-w-go="about"]');await fh.wait_for_timeout(400)
        st=await fh.evaluate("[location.pathname,location.hash,(document.querySelector('#site h1')||{}).textContent]")
        if st[0]!='/yihuan-proto/' or st[1]!='#/site/about' or '关于易换' not in (st[2] or ''):fail(f'预览框内点击导航异常 {st}')
        await fp.close()
        if errs:fail(f'功能测试期间脚本报错: {errs[:3]}')
        await pg.close()
        # ---------- 本地文件模式：渲染、溢出 ----------
        n=0
        for w in [1440,390]:
            pg=await b.new_page(viewport={'width':w,'height':900});errs=[]
            pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.goto('file://'+SRC+'#/site/home');await pg.wait_for_timeout(400)
            badf=await pg.evaluate("[...document.querySelectorAll('#site a[href]')].map(a=>a.getAttribute('href')).filter(h=>!h.startsWith('#')&&!/^(https?:|mailto:|tel:)/.test(h))")
            if badf:fail(f'本地文件模式仍有非 # 站内链接 {badf[:3]}')
            for L in ['zh','en','vi','ko','km','th']:
                await pg.evaluate(f"SL='{L}'")
                for r in allr:
                    errs.clear()
                    await pg.evaluate(f"location.hash='#/site/{r or 'home'}'");await pg.wait_for_timeout(120)
                    sw=await pg.evaluate('document.documentElement.scrollWidth');n+=1
                    if sw!=w:fail(f'[文件模式 {w} {L}/{r}] 横向溢出 {sw}')
                    if errs:fail(f'[文件模式 {w} {L}/{r}] 报错 {errs[:2]}')
            await pg.close()
        print(f'文件模式：检查 {n} 次渲染')
        await b.close()
asyncio.run(main())
srv.shutdown()
for w in WARN:print('提示:',w)
if FAIL:
    print(f'失败 {len(FAIL)} 项:');[print(' -',f) for f in FAIL[:40]];sys.exit(1)
print('全部通过')
