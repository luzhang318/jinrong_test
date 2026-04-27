from datetime import datetime
from threading import Thread

from flask import Blueprint, current_app, jsonify, request

from ..auth_utils import admin_required, get_current_user
from ..extensions import db
from ..models import CrawlerJob, StockNews, StockQuote
from ..services.crawler_service import run_crawler_task


admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


def _safe_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _crawl_in_thread(app, job_id: int):
    with app.app_context():
        run_crawler_task(job_id)


@admin_bp.post("/crawler/start")
@admin_required
def start_crawler():
    user = get_current_user()
    sync = request.args.get("sync", "0") == "1"

    job = CrawlerJob(
        status="pending",
        message="任务已创建",
        created_by=user.id,
        started_at=datetime.utcnow(),
    )
    db.session.add(job)
    db.session.commit()

    if sync:
        run_crawler_task(job.id)
    else:
        app = current_app._get_current_object()
        thread = Thread(target=_crawl_in_thread, args=(app, job.id), daemon=True)
        thread.start()

    return jsonify({"message": "爬虫已启动", "job": job.to_dict()})


@admin_bp.get("/crawler/jobs")
@admin_required
def crawler_jobs():
    limit = min(max(_safe_int(request.args.get("limit", 20), 20), 1), 100)
    jobs = CrawlerJob.query.order_by(CrawlerJob.created_at.desc()).limit(limit).all()
    return jsonify({"items": [item.to_dict() for item in jobs]})


@admin_bp.get("/quotes/latest")
@admin_required
def latest_quotes():
    limit = min(max(_safe_int(request.args.get("limit", 20), 20), 1), 100)
    quotes = StockQuote.query.order_by(StockQuote.quote_time.desc()).limit(limit).all()
    return jsonify({"items": [item.to_dict() for item in quotes]})


@admin_bp.get("/news/latest")
@admin_required
def admin_news():
    limit = min(max(_safe_int(request.args.get("limit", 20), 20), 1), 100)
    news = StockNews.query.order_by(StockNews.published_at.desc()).limit(limit).all()
    return jsonify({"items": [item.to_dict() for item in news]})
