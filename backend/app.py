from flask import Flask, render_template

from backend.config import Config
from backend.extensions import cors, db, jwt
from backend.routes.admin_routes import admin_bp
from backend.routes.auth_routes import auth_bp
from backend.routes.fund_routes import fund_bp
from backend.services.data_seed import seed_demo_data
from backend.services.crawler_service import run_crawler_task

# 统一在文件顶部导入所有需要的模块和模型，避免作用域冲突
from apscheduler.schedulers.background import BackgroundScheduler
import atexit
from datetime import datetime
from backend.models import CrawlerJob, User, Fund


def create_app():
    app = Flask(
        __name__,
        static_folder="../static",
        template_folder="../templates",
    )
    app.config.from_object(Config)

    # 这里的 db 不会再报错，因为顶部已经导入了全局的 db
    db.init_app(app)
    jwt.init_app(app)
    cors.init_app(app, resources={r"/api/*": {"origins": "*"}})

    app.register_blueprint(auth_bp)
    app.register_blueprint(fund_bp)
    app.register_blueprint(admin_bp)

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.cli.command("init-db")
    def init_db_command():
        db.drop_all()
        db.create_all()
        seed_demo_data(force=True)
        print("数据库初始化完成，示例账号：admin/admin123，user01/user123")

    @app.cli.command("seed-db")
    def seed_db_command():
        seed_demo_data(force=False)
        print("示例数据补充完成")

    with app.app_context():
        db.create_all()
        seed_demo_data(force=False)

    # ================= 启动自动爬虫 =================
    start_auto_crawler(app)

    # ================= 开机智能判断 =================
    with app.app_context():
        # 【关键修改】引入 FundNav
        from backend.models import CrawlerJob, User, Fund, FundNav

        # 【关键修改】去检查有没有“历史净值”数据，而不是只检查基金名字
        nav_count = FundNav.query.count()

        if nav_count == 0:
            print("🚀 检测到历史净值数据为空，系统自动在后台启动全量同步抓取...")
            admin = User.query.filter_by(username="admin").first()
            admin_id = admin.id if admin else 1

            startup_job = CrawlerJob(
                status="pending",
                message="[系统自动] 基础数据与历史净值同步抓取",
                created_by=admin_id
            )
            db.session.add(startup_job)
            db.session.commit()

            run_crawler_task(startup_job.id)
        else:
            print(f"✅ 数据库非常健康！已有 {Fund.query.count()} 只基金和 {nav_count} 条净值数据。")
    start_auto_crawler(app)

    return app


# ================= 定义自动爬虫调度逻辑 =================
def start_auto_crawler(app):
    # 设置时区为中国上海，确保时间准确
    scheduler = BackgroundScheduler(timezone="Asia/Shanghai")

    def auto_task():
        # 因为在后台运行，必须手动开启应用上下文
        with app.app_context():
            from backend.models import CrawlerJob, User
            from backend.extensions import db
            from backend.services.crawler_service import run_crawler_task

            print(f"\n⏰ [{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 定时器触发：开始自动同步最新基金数据与净值...")

            admin = User.query.filter_by(username="admin").first()
            admin_id = admin.id if admin else 1

            # 生成一条任务记录
            job = CrawlerJob(
                status="pending",
                message="[系统自动执行] 定时全量抓取与净值更新",
                created_by=admin_id,
                started_at=datetime.utcnow()
            )
            db.session.add(job)
            db.session.commit()

            # 调用你写好的“一步到位”爬虫去干活
            run_crawler_task(job.id)

    # ---------------- 触发器设置 ----------------
    # 【模式 1：实战模式】每天凌晨 2:00 自动执行一次（因为基金公司一般在半夜公布最新净值）
    scheduler.add_job(func=auto_task, trigger='cron', hour=2, minute=0)

    # 【模式 2：答辩演示模式】如果你答辩时想给老师演示“它全自动运行”，把上面那行注释掉，取消下面这行的注释（每隔 10 分钟自动跑一次）
    # scheduler.add_job(func=auto_task, trigger='interval', minutes=10)
    # --------------------------------------------

    scheduler.start()
    # 确保 Flask 服务关闭时，定时任务也安全关闭
    atexit.register(lambda: scheduler.shutdown(wait=False))


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)