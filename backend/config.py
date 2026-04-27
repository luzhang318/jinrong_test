import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "fund-visualization-secret")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "fund-visualization-jwt-secret")

    # 将此处的密码替换为你本地 MySQL 的真实密码（比如 root）
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "mysql+pymysql://root:123456@127.0.0.1:3306/fund_vis?charset=utf8mb4"
    )

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JSON_SORT_KEYS = False
