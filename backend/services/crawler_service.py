import time
import requests
import re
import json
from datetime import datetime

from backend.extensions import db
from backend.models import CrawlerJob, Fund, FundNav


def run_crawler_task(job_id: int):
    job = CrawlerJob.query.get(job_id)
    if job is None:
        return

    try:
        job.status = "running"
        job.started_at = datetime.utcnow()
        job.message = "正在自动同步抓取基金基础信息与历史净值..."
        db.session.commit()

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Referer": "http://fund.eastmoney.com/data/fundranking.html"
        }

        # ==========================================
        # 1. 真实全市场分类：获取所有类型的基金列表
        # ==========================================
        categories = {
            "gp": "股票型",
            "hh": "混合型",
            "zq": "债券型",
            "zs": "指数型",
            "qdii": "QDII"
        }

        all_funds = []
        for cat_code, cat_name in categories.items():
            # 每种类型最多翻150页，绝对足以覆盖全市场所有基金
            for page in range(1, 150):
                # 👇 注意这里的 ft={cat_code}，它会自动切换类型去爬取
                url = f"http://fund.eastmoney.com/data/rankhandler.aspx?op=ph&dt=kf&ft={cat_code}&rs=&gs=0&sc=1nzf&st=desc&pi={page}&pn=50&dx=1"
                try:
                    res = requests.get(url, headers=headers, timeout=10)
                    fund_list = re.findall(r'"(\d{6},.*?)"', res.text)
                    if not fund_list: break  # 这页没数据了，说明该类型爬完了，提前跳出

                    for item in fund_list:
                        all_funds.append((item, cat_name))  # 将数据和它的真实类型死死绑定！
                    time.sleep(0.2)
                except Exception:
                    continue

        if not all_funds:
            raise ValueError("未能匹配到基金数据")

        success_count = 0
        print(f"🚀 列表获取完毕！全市场共找到 {len(all_funds)} 只基金，开始处理...")

        # ==========================================
        # 2. 核心：遍历每只基金，基础信息和净值一起抓！
        # ==========================================
        for item_data, real_type in all_funds:
            fields = item_data.split(',')
            code = fields

            def safe_float(val):
                try:
                    return float(val)
                except:
                    return 0.0

            # === A. 更新/插入基础信息 ===
            fund = Fund.query.filter_by(code=code).first()
            if fund:
                fund.name = fields
                # 👇 关键修复1：强制把数据库里旧的、错的类型，更正为真实的类型！
                fund.type = real_type
                fund.latest_nav = safe_float(fields)
                fund.latest_valuation = safe_float(fields)
                fund.performance_1m = safe_float(fields)
                fund.performance_1y = safe_float(fields)
            else:
                fund = Fund(
                    code=code, name=fields, pinyin=fields,
                    type=real_type, theme="综合", company="天天基金",  # 👇 关键修复2：新基金录入真实类型
                    latest_nav=safe_float(fields), latest_valuation=safe_float(fields),
                    performance_1m=safe_float(fields), performance_1y=safe_float(fields)
                )
                db.session.add(fund)

            db.session.commit()  # 必须先提交，才能获取到新基金的 ID

            # === B. 紧接着立刻抓取它的历史净值 ===
            # （⚠️注意：从这里开始往下保留你原本抓取历史净值的 try 逻辑，不要删掉！！！）
            # === B. 紧接着立刻抓取它的历史净值 ===
            try:
                js_url = f"http://fund.eastmoney.com/pingzhongdata/{fund.code}.js"
                hist_res = requests.get(js_url, headers=headers, timeout=5)
                trend_match = re.search(r'var Data_netWorthTrend\s*=\s*(\[.*?\]);', hist_res.text)

                if trend_match:
                    trend_data = json.loads(trend_match.group(1))[-130:]  # 取近半年净值

                    # 清理旧净值，防止重复主键报错
                    FundNav.query.filter_by(fund_id=fund.id).delete()

                    navs = []
                    for pt in trend_data:
                        dt = datetime.fromtimestamp(pt['x'] / 1000.0).date()
                        navs.append(FundNav(
                            fund_id=fund.id, date=dt, nav=float(pt['y']),
                            acc_nav=float(pt['y']), daily_return=float(pt.get('equityReturn') or 0.0)
                        ))
                    if navs:
                        db.session.add_all(navs)
                        db.session.commit()
                        success_count += 1
            except Exception as e:
                db.session.rollback()
                print(f"⚠️ {fund.code} 净值抓取失败，跳过: {e}")

            time.sleep(0.1)  # 礼貌性停顿，防封 IP

        job.status = "success"
        job.finished_at = datetime.utcnow()
        job.message = f"自动执行完成！同步更新了 {success_count} 只基金的所有数据。"
        db.session.commit()
        print("🎉 后台自动爬虫任务完美收工！")

    except Exception as exc:
        db.session.rollback()
        job.status = "failed"
        job.finished_at = datetime.utcnow()
        job.message = f"执行异常: {str(exc)[:50]}"
        db.session.commit()