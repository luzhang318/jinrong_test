import random
from datetime import date, timedelta
from typing import List

from ..extensions import db
from ..models import Fund, FundNav, MarketIndex, User


FUND_LIBRARY = [
    {"code": "000001", "name": "华夏科技成长", "pinyin": "hxkjcz", "type": "股票型", "theme": "科技", "company": "华夏基金"},
    {"code": "000002", "name": "易方达新能源优选", "pinyin": "yfdxnyyx", "type": "股票型", "theme": "新能源", "company": "易方达基金"},
    {"code": "000003", "name": "嘉实医药创新", "pinyin": "jsyycx", "type": "混合型", "theme": "医药", "company": "嘉实基金"},
    {"code": "000004", "name": "南方消费升级", "pinyin": "nfxfsj", "type": "混合型", "theme": "消费", "company": "南方基金"},
    {"code": "000005", "name": "广发红利价值", "pinyin": "gfhljz", "type": "股票型", "theme": "红利", "company": "广发基金"},
    {"code": "000006", "name": "富国AI智选", "pinyin": "fgai", "type": "股票型", "theme": "AI", "company": "富国基金"},
    {"code": "000007", "name": "中欧稳健债券", "pinyin": "zowjzq", "type": "债券型", "theme": "固收", "company": "中欧基金"},
    {"code": "000008", "name": "工银纯债增强", "pinyin": "gyczzq", "type": "债券型", "theme": "固收", "company": "工银瑞信"},
    {"code": "000009", "name": "华泰柏瑞沪深300", "pinyin": "htbrhs300", "type": "指数型", "theme": "宽基", "company": "华泰柏瑞"},
    {"code": "000010", "name": "招商中证红利ETF联接", "pinyin": "zszzhl", "type": "指数型", "theme": "红利", "company": "招商基金"},
    {"code": "000011", "name": "天弘现金管家", "pinyin": "thxjgj", "type": "货币型", "theme": "现金管理", "company": "天弘基金"},
    {"code": "000012", "name": "博时短债稳盈", "pinyin": "bsdzw y".replace(" ", ""), "type": "债券型", "theme": "短债", "company": "博时基金"},
]


def _build_dates(days: int = 365, step: int = 7):
    end_date = date.today()
    start_date = end_date - timedelta(days=days)
    dates = []
    current = start_date
    while current <= end_date:
        dates.append(current)
        current += timedelta(days=step)
    if dates[-1] != end_date:
        dates.append(end_date)
    return dates


def _calc_period_return(records: List[FundNav], days: int) -> float:
    if not records:
        return 0.0
    latest = records[-1]
    target_date = latest.date - timedelta(days=days)
    base = records[0]
    for item in records:
        if item.date <= target_date:
            base = item
        else:
            break
    if base.nav == 0:
        return 0.0
    return round((latest.nav / base.nav - 1) * 100, 2)


def _fund_drift_and_volatility(fund_type: str):
    mapping = {
        "股票型": (0.0012, 0.018),
        "混合型": (0.0010, 0.014),
        "债券型": (0.0005, 0.004),
        "指数型": (0.0010, 0.012),
        "货币型": (0.0002, 0.001),
    }
    return mapping.get(fund_type, (0.0008, 0.01))


def seed_demo_data(force: bool = False):
    random.seed(42)

    if force:
        FundNav.query.delete()
        Fund.query.delete()
        MarketIndex.query.delete()

    admin = User.query.filter_by(username="admin").first()
    if admin is None:
        admin = User(username="admin", role="admin")
        admin.set_password("admin123")
        db.session.add(admin)

    demo_user = User.query.filter_by(username="user01").first()
    if demo_user is None:
        demo_user = User(username="user01", role="user")
        demo_user.set_password("user123")
        db.session.add(demo_user)

    if Fund.query.count() > 0 and not force:
        db.session.commit()
        return

    dates = _build_dates(days=365, step=7)

    # 先生成沪深300模拟基准
    index_close = 3500.0
    prev_close = index_close
    for dt in dates:
        move = random.gauss(0.0010, 0.012)
        index_close = max(1500, prev_close * (1 + move))
        daily_return = round((index_close / prev_close - 1) * 100, 2) if prev_close else 0.0
        db.session.add(
            MarketIndex(date=dt, close=round(index_close, 2), daily_return=daily_return)
        )
        prev_close = index_close

    db.session.flush()

    for meta in FUND_LIBRARY:
        fund = Fund(
            code=meta["code"],
            name=meta["name"],
            pinyin=meta["pinyin"],
            type=meta["type"],
            theme=meta["theme"],
            company=meta["company"],
        )
        db.session.add(fund)
        db.session.flush()

        drift, vol = _fund_drift_and_volatility(fund.type)
        nav = round(random.uniform(0.8, 1.6), 4)
        prev_nav = nav
        records: List[FundNav] = []
        for dt in dates:
            shock = random.gauss(drift, vol)
            nav = max(0.2, round(prev_nav * (1 + shock), 4))
            daily_return = round((nav / prev_nav - 1) * 100, 2) if prev_nav else 0.0
            rec = FundNav(
                fund_id=fund.id,
                date=dt,
                nav=nav,
                acc_nav=round(nav * random.uniform(1.0, 1.05), 4),
                daily_return=daily_return,
            )
            records.append(rec)
            prev_nav = nav

        db.session.add_all(records)

        fund.latest_nav = records[-1].nav
        fund.latest_valuation = round(records[-1].nav * random.uniform(0.992, 1.008), 4)
        fund.performance_1m = _calc_period_return(records, 30)
        fund.performance_3m = _calc_period_return(records, 90)
        fund.performance_6m = _calc_period_return(records, 180)
        fund.performance_1y = _calc_period_return(records, 360)

    db.session.commit()
