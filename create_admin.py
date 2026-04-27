from backend.app import create_app
from backend.extensions import db
from backend.models import User

# 创建 Flask 应用上下文
app = create_app()

with app.app_context():
    # 检查数据库是否已经创建（如果没有则创建表）
    db.create_all()

    # 检查是否已经存在 admin 账号
    admin = User.query.filter_by(username="admin").first()
    if not admin:
        # 创建新的管理员账号
        admin = User(username="admin", role="admin")
        admin.set_password("admin123")  # 设置密码为 admin123
        db.session.add(admin)
        db.session.commit()
        print("✅ 管理员账号创建成功！账号: admin, 密码: admin123")
    else:
        print("⚠️ 管理员账号已存在，无需重复创建。")