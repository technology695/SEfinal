"""Create the requested demo account only when it does not already exist."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import create_app
from app.extensions import db
from app.models import User
from scripts.seed_demo import _add_teacher

def ensure_teacher1():
    user = User.query.filter_by(username='teacher1').first()
    if user:
        print('teacher1 already exists; account and password were not changed')
        return
    _add_teacher('teacher1', '李老师', '女', ['数学'], ['初中', '高中'],
                 '南山', 150, 3, '深圳大学', '数学与应用数学',
                 '有初高中数学辅导经验，注重基础与解题思路。')
    db.session.commit()
    print('Created teacher1 with password 123456')

if __name__ == '__main__':
    app = create_app()
    with app.app_context():
        ensure_teacher1()
