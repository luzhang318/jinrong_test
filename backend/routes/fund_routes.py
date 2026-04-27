from datetime import date, datetime, timedelta

from flask import Blueprint, jsonify, request
from sqlalchemy import asc, desc, func

from ..extensions import db
from ..models import Fund, FundNav, MarketIndex, StockNews


fund_bp = Blueprint("funds", __name__, url_prefix="/api/funds")


def _parse_date(value: str):
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


def _safe_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


@fund_bp.get("/meta")
def fund_meta():
    fund_types = [row[0] for row in db.session.query(Fund.type).distinct().all()]
    themes = [row[0] for row in db.session.query(Fund.theme).distinct().all()]
    return jsonify({"types": fund_types, "themes": themes})


@fund_bp.get("")
def fund_list():
    query = Fund.query
    keyword = (request.args.get("keyword") or "").strip()
    fund_type = (request.args.get("type") or "").strip()
    theme = (request.args.get("theme") or "").strip()
    perf_field = (request.args.get("perf_field") or "performance_1y").strip()
    perf_min = _safe_float(request.args.get("perf_min"), None)
    page = max(_safe_int(request.args.get("page", 1), 1), 1)
    size = min(max(_safe_int(request.args.get("size", 10), 10), 1), 1000)
    sort_by = (request.args.get("sort_by") or "performance_1y").strip()
    order = (request.args.get("order") or "desc").strip().lower()

    if keyword:
        like_keyword = f"%{keyword}%"
        query = query.filter(
            (Fund.code.ilike(like_keyword))
            | (Fund.name.ilike(like_keyword))
            | (Fund.pinyin.ilike(like_keyword))
        )

    if fund_type:
        query = query.filter(Fund.type == fund_type)
    if theme:
        query = query.filter(Fund.theme == theme)

    perf_fields = {"performance_1m", "performance_3m", "performance_6m", "performance_1y"}
    if perf_field in perf_fields and perf_min is not None:
        query = query.filter(getattr(Fund, perf_field) >= perf_min)

    sort_fields = {
        "latest_nav": Fund.latest_nav,
        "latest_valuation": Fund.latest_valuation,
        "performance_1m": Fund.performance_1m,
        "performance_3m": Fund.performance_3m,
        "performance_6m": Fund.performance_6m,
        "performance_1y": Fund.performance_1y,
    }
    sort_column = sort_fields.get(sort_by, Fund.performance_1y)
    query = query.order_by(desc(sort_column) if order == "desc" else asc(sort_column))

    pagination = query.paginate(page=page, per_page=size, error_out=False)
    return jsonify(
        {
            "items": [item.to_dict() for item in pagination.items],
            "total": pagination.total,
            "page": page,
            "size": size,
            "pages": pagination.pages,
        }
    )


@fund_bp.get("/<int:fund_id>")
def fund_detail(fund_id: int):
    fund = Fund.query.get_or_404(fund_id)
    payload = fund.to_dict()
    payload["returns"] = {
        "1m": fund.performance_1m,
        "3m": fund.performance_3m,
        "6m": fund.performance_6m,
        "1y": fund.performance_1y,
    }
    return jsonify(payload)


@fund_bp.get("/<int:fund_id>/history")
def fund_history(fund_id: int):
    fund = Fund.query.get_or_404(fund_id)
    start = _parse_date(request.args.get("start", ""))
    end = _parse_date(request.args.get("end", ""))
    page = max(_safe_int(request.args.get("page", 1), 1), 1)
    size = min(max(_safe_int(request.args.get("size", 20), 20), 1), 100)

    query = FundNav.query.filter_by(fund_id=fund.id)
    if start:
        query = query.filter(FundNav.date >= start)
    if end:
        query = query.filter(FundNav.date <= end)
    query = query.order_by(FundNav.date.desc())

    pagination = query.paginate(page=page, per_page=size, error_out=False)
    return jsonify(
        {
            "fund_id": fund.id,
            "fund_name": fund.name,
            "items": [item.to_dict() for item in pagination.items],
            "total": pagination.total,
            "page": page,
            "size": size,
            "pages": pagination.pages,
        }
    )


@fund_bp.get("/<int:fund_id>/trend")
def fund_trend(fund_id: int):
    fund = Fund.query.get_or_404(fund_id)
    days = min(max(_safe_int(request.args.get("days", 365), 365), 30), 1095)
    start_date = date.today() - timedelta(days=days)

    nav_records = (
        FundNav.query.filter(
            FundNav.fund_id == fund.id,
            FundNav.date >= start_date,
        )
        .order_by(FundNav.date.asc())
        .all()
    )
    if len(nav_records) < 2:
        nav_records = (
            FundNav.query.filter(FundNav.fund_id == fund.id)
            .order_by(FundNav.date.asc())
            .all()
        )
    if len(nav_records) < 2:
        return jsonify({"message": "该基金缺少足够的历史净值数据"}), 400

    dates = [item.date for item in nav_records]
    base_nav = nav_records[0].nav
    fund_map = {item.date: round((item.nav / base_nav - 1) * 100, 2) for item in nav_records}

    category_rows = (
        db.session.query(FundNav.date, func.avg(FundNav.nav).label("avg_nav"))
        .join(Fund, Fund.id == FundNav.fund_id)
        .filter(
            Fund.type == fund.type,
            FundNav.date >= dates[0],
            FundNav.date <= dates[-1],
        )
        .group_by(FundNav.date)
        .order_by(FundNav.date.asc())
        .all()
    )
    category_map = {row.date: row.avg_nav for row in category_rows}
    category_base = category_rows[0].avg_nav if category_rows else None

    index_rows = (
        MarketIndex.query.filter(
            MarketIndex.date >= dates[0],
            MarketIndex.date <= dates[-1],
        )
        .order_by(MarketIndex.date.asc())
        .all()
    )
    index_map = {row.date: row.close for row in index_rows}
    index_base = index_rows[0].close if index_rows else None

    labels = [item.isoformat() for item in dates]
    category_series = []
    index_series = []
    for dt in dates:
        cat_val = category_map.get(dt)
        idx_val = index_map.get(dt)
        category_series.append(
            round((cat_val / category_base - 1) * 100, 2)
            if cat_val and category_base
            else None
        )
        index_series.append(
            round((idx_val / index_base - 1) * 100, 2)
            if idx_val and index_base
            else None
        )

    return jsonify(
        {
            "fund_id": fund.id,
            "fund_name": fund.name,
            "labels": labels,
            "series": {
                "fund": [fund_map.get(dt) for dt in dates],
                "category_avg": category_series,
                "csi300": index_series,
            },
        }
    )


@fund_bp.post("/compare")
def compare_funds():
    data = request.get_json(silent=True) or {}
    raw_ids = data.get("fund_ids") or []
    unique_ids = []
    for item in raw_ids:
        try:
            val = int(item)
        except (TypeError, ValueError):
            continue
        if val not in unique_ids:
            unique_ids.append(val)
    fund_ids = unique_ids[:6]

    if len(fund_ids) < 2:
        return jsonify({"message": "至少选择2只基金进行比较"}), 400

    days = min(max(_safe_int(data.get("days", 365), 365), 30), 1095)
    start_date = date.today() - timedelta(days=days)

    funds = Fund.query.filter(Fund.id.in_(fund_ids)).all()
    if len(funds) < 2:
        return jsonify({"message": "可比较基金不足"}), 400

    fund_nav_maps = {}
    all_dates = set()
    for fund in funds:
        nav_records = (
            FundNav.query.filter(
                FundNav.fund_id == fund.id,
                FundNav.date >= start_date,
            )
            .order_by(FundNav.date.asc())
            .all()
        )
        if len(nav_records) < 2:
            nav_records = (
                FundNav.query.filter(FundNav.fund_id == fund.id)
                .order_by(FundNav.date.asc())
                .all()
            )
        if len(nav_records) < 2:
            continue

        base = nav_records[0].nav
        series = {row.date: round((row.nav / base - 1) * 100, 2) for row in nav_records}
        fund_nav_maps[fund.id] = series
        all_dates.update(series.keys())

    if not all_dates:
        return jsonify({"message": "对比基金历史数据不足"}), 400

    labels_date = sorted(all_dates)
    labels = [dt.isoformat() for dt in labels_date]

    compare_series = []
    for fund in funds:
        series_map = fund_nav_maps.get(fund.id, {})
        compare_series.append(
            {
                "fund_id": fund.id,
                "fund_name": fund.name,
                "values": [series_map.get(dt) for dt in labels_date],
            }
        )

    index_rows = (
        MarketIndex.query.filter(
            MarketIndex.date >= labels_date[0],
            MarketIndex.date <= labels_date[-1],
        )
        .order_by(MarketIndex.date.asc())
        .all()
    )
    idx_map = {row.date: row.close for row in index_rows}
    idx_base = index_rows[0].close if index_rows else None
    csi300 = [
        round((idx_map[dt] / idx_base - 1) * 100, 2) if dt in idx_map and idx_base else None
        for dt in labels_date
    ]

    return jsonify(
        {
            "labels": labels,
            "series": compare_series,
            "csi300": csi300,
            "funds": [fund.to_dict() for fund in funds],
        }
    )


@fund_bp.get("/news")
def latest_news():
    limit = min(max(_safe_int(request.args.get("limit", 20), 20), 1), 50)
    news = StockNews.query.order_by(StockNews.published_at.desc()).limit(limit).all()
    return jsonify({"items": [item.to_dict() for item in news]})
