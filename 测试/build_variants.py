"""由总模型 模型/index.html 生成官网版文件。

生成：
- 根目录 index.html、404.html：GitHub Pages 发布用，两份内容相同（故意的）
- 易换官网_静态模型.html：本地双击直接看官网

唯一的区别：默认路由改成官网。通过 http 打开且没有 # 时，地址栏改成 /zh/ 首页。
运营后台仍可用 #/contents 进入。

用法：python3 -I 测试/build_variants.py
"""
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ROOT, '模型', 'index.html'), encoding='utf-8').read()
old = "  const h=location.hash||'#/contents';"
new = ("  if(PATHMODE&&!location.hash){history.replaceState(null,'',realPath('home','zh'));return route()}\n"
       "  const h=location.hash||'#/site/home';")
assert src.count(old) == 1, '总模型的默认路由写法变了，请同步修改本脚本'
out = src.replace(old, new)
for name in ['index.html', '404.html', '易换官网_静态模型.html']:
    with open(os.path.join(ROOT, name), 'w', encoding='utf-8') as f:
        f.write(out)
    print('已生成', name)
