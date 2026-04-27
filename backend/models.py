from datetime import datetime

from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db


class TimestampMixin:
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False,
    )


class User(TimestampMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default="user", nullable=False, index=True)

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "username": self.username,
            "role": self.role,
            "created_at": self.created_at.isoformat(),
        }


class Fund(TimestampMixin, db.Model):
    __tablename__ = "funds"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False, index=True)
    pinyin = db.Column(db.String(80), nullable=False, index=True)
    type = db.Column(db.String(30), nullable=False, index=True)
    theme = db.Column(db.String(50), nullable=False, index=True)
    company = db.Column(db.String(100), nullable=False)
    latest_nav = db.Column(db.Float, nullable=False, default=1.0)
    latest_valuation = db.Column(db.Float, nullable=False, default=1.0)
    performance_1m = db.Column(db.Float, nullable=False, default=0.0)
    performance_3m = db.Column(db.Float, nullable=False, default=0.0)
    performance_6m = db.Column(db.Float, nullable=False, default=0.0)
    performance_1y = db.Column(db.Float, nullable=False, default=0.0)

    nav_records = db.relationship(
        "FundNav",
        backref="fund",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "pinyin": self.pinyin,
            "type": self.type,
            "theme": self.theme,
            "company": self.company,
            "latest_nav": self.latest_nav,
            "latest_valuation": self.latest_valuation,
            "performance_1m": self.performance_1m,
            "performance_3m": self.performance_3m,
            "performance_6m": self.performance_6m,
            "performance_1y": self.performance_1y,
        }


class FundNav(db.Model):
    __tablename__ = "fund_navs"

    id = db.Column(db.Integer, primary_key=True)
    fund_id = db.Column(db.Integer, db.ForeignKey("funds.id"), nullable=False, index=True)
    date = db.Column(db.Date, nullable=False, index=True)
    nav = db.Column(db.Float, nullable=False)
    acc_nav = db.Column(db.Float, nullable=False)
    daily_return = db.Column(db.Float, nullable=False, default=0.0)

    __table_args__ = (
        db.UniqueConstraint("fund_id", "date", name="uq_fund_date"),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "fund_id": self.fund_id,
            "date": self.date.isoformat(),
            "nav": self.nav,
            "acc_nav": self.acc_nav,
            "daily_return": self.daily_return,
        }


class MarketIndex(db.Model):
    __tablename__ = "market_indexes"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, unique=True, nullable=False, index=True)
    close = db.Column(db.Float, nullable=False)
    daily_return = db.Column(db.Float, nullable=False, default=0.0)

    def to_dict(self) -> dict:
        return {
            "date": self.date.isoformat(),
            "close": self.close,
            "daily_return": self.daily_return,
        }


class StockQuote(TimestampMixin, db.Model):
    __tablename__ = "stock_quotes"

    id = db.Column(db.Integer, primary_key=True)
    symbol = db.Column(db.String(20), nullable=False, index=True)
    name = db.Column(db.String(60), nullable=False)
    price = db.Column(db.Float, nullable=False)
    change_pct = db.Column(db.Float, nullable=False)
    quote_time = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "symbol": self.symbol,
            "name": self.name,
            "price": self.price,
            "change_pct": self.change_pct,
            "quote_time": self.quote_time.isoformat(),
        }


class StockNews(TimestampMixin, db.Model):
    __tablename__ = "stock_news"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    summary = db.Column(db.Text, nullable=False)
    source = db.Column(db.String(80), nullable=False, default="系统抓取")
    url = db.Column(db.String(255), nullable=False, default="")
    published_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "summary": self.summary,
            "source": self.source,
            "url": self.url,
            "published_at": self.published_at.isoformat(),
        }


class CrawlerJob(db.Model):
    __tablename__ = "crawler_jobs"

    id = db.Column(db.Integer, primary_key=True)
    status = db.Column(db.String(20), default="pending", nullable=False, index=True)
    message = db.Column(db.String(255), nullable=False, default="")
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    started_at = db.Column(db.DateTime, nullable=True)
    finished_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    creator = db.relationship("User", backref="crawler_jobs")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "status": self.status,
            "message": self.message,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
        }
