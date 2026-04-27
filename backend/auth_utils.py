from functools import wraps

from flask import jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required

from .models import User


def get_current_user():
    user_id = get_jwt_identity()
    if not user_id:
        return None
    return User.query.get(user_id)


def admin_required(fn):
    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if user is None:
            return jsonify({"message": "用户不存在"}), 404
        if user.role != "admin":
            return jsonify({"message": "无后台管理权限"}), 403
        return fn(*args, **kwargs)

    return wrapper
