# 官网全部可收录路由（新增子页面时在这里登记，测试与 sitemap 都从这里读）
PAIRS=[('USDT','PHP'),('USDT','VND'),('USDT','THB'),('USDT','SGD'),('USDT','USD'),('USDT','MYR'),('USDT','HKD'),('USDT','JPY'),('SGD','VND'),('USD','PHP'),('PHP','USDT'),('THB','USDT'),('USD','VND')]
CITIES=['hanoi','ho-chi-minh-city','manila','kuala-lumpur','singapore','hong-kong','tokyo']
NEW_PAGES=['transfer','download','guide/transfer','tracking','limits','crypto-withdrawal','complaints']   # 新子页面逐个加入
BASE_ROUTES=['','rates','service','academy','apply','about','list/tutorial','list/faq','list/news','page/privacy','page/terms']
def routes():
    return BASE_ROUTES+NEW_PAGES+['rates/'+(a+'-'+b).lower() for a,b in PAIRS]+['city/'+c for c in CITIES]
NOINDEX={'detail/TU20261004'}
