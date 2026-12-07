"""增补一组可重复导入的虚构演示数据，不覆盖现有记录。"""
import os
import sys
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from werkzeug.security import generate_password_hash
from app import create_app
from app.extensions import db
from app.models import User, TeacherProfile, TutorOrder, Application


def expand_demo():
    password = generate_password_hash('123456')
    surnames = '李张刘陈杨黄赵周吴徐孙马朱胡郭何高林罗郑'
    parents = [User.query.filter_by(username='parent1').first()]
    for i in range(1, 20):
        username = f'demo_parent_{i:02d}'
        user = User.query.filter_by(username=username).first()
        if user and user.role != 'parent':
            raise ValueError(f'{username} 已被其他角色使用')
        if not user:
            user = User(username=username, password_hash=password, role='parent',
                        nickname=surnames[i] + ('女士' if i % 2 else '先生'))
            db.session.add(user)
        parents.append(user)
    if parents[0] is None:
        raise ValueError('缺少原始演示账号 parent1，请先初始化演示数据')
    teachers = []
    subjects = ['数学', '英语', '语文', '物理', '化学', '生物', '历史', '地理', '数学', '英语']
    majors = ['数学与应用数学', '英语', '汉语言文学', '物理学', '化学', '生物科学', '历史学', '地理科学', '应用数学', '英语教育']
    schools = ['深圳大学', '华南师范大学', '中山大学', '华南理工大学', '广东外语外贸大学']
    regions = ['南山', '福田', '罗湖', '宝安', '龙岗']
    for i in range(1, 11):
        username = f'demo_teacher_{i:02d}'
        user = User.query.filter_by(username=username).first()
        if user and user.role != 'teacher':
            raise ValueError(f'{username} 已被其他角色使用')
        if not user:
            user = User(username=username, password_hash=password, role='teacher', nickname=surnames[i+3]+'老师')
            db.session.add(user)
            db.session.flush()
        profile = TeacherProfile.query.filter_by(user_id=user.id).first()
        if not profile:
            subject = subjects[i-1]
            profile = TeacherProfile(user_id=user.id, real_name=user.nickname, gender='女' if i % 2 else '男',
                school=schools[(i-1)%len(schools)], degree='本科', major=majors[i-1],
                teach_grades=['初中', '高中'] if subject in ('物理','化学','生物') else ['小学','初中'],
                teach_subjects=[subject], region=regions[(i-1)%len(regions)], expected_rate=100+i*10,
                experience_years=1+i%5, free_time='周末及工作日晚上',
                intro=f'有{subject}辅导经验，注重基础梳理与学习习惯培养。', verified=1, rating=5.0)
            db.session.add(profile)
            db.session.flush()
            profile.employee_no = f'T{profile.id:03d}'
        teachers.append(user)
    db.session.flush()
    places = ['南山区 科技园附近', '福田区 车公庙附近', '罗湖区 翠竹附近', '宝安区 新安附近', '龙岗区 坂田附近', '南山区 桃园附近', '福田区 莲花北附近']
    grades = ['小学','初中','高中']
    course = ['语文','数学','英语','物理','化学','生物','历史','地理']
    details = ['希望巩固基础知识，提升课堂学习效率', '需要梳理重点难点，加强习题训练', '希望制定学习计划，培养独立思考习惯', '期末复习，查漏补缺并巩固知识点', '基础尚可，希望提升综合运用能力']
    requirements = ['有相关辅导经验，耐心负责', '表达清晰，能结合学生情况安排课程', '熟悉教材，善于启发和鼓励学生', '有教学计划，课后能反馈学习情况']
    existing = {o.full_no for o in TutorOrder.query.filter(TutorOrder.full_no.like('DEMO2026%')).all()}
    max_no = max([int(x[0]) for x in db.session.query(TutorOrder.order_no).all() if x[0] and x[0].isdigit()] or [0])
    for i in range(1,97):
        full_no = f'DEMO2026{i:04d}'
        if full_no in existing:
            continue
        grade = grades[(i-1)%3]
        subject = course[((i-1)//3 + (i-1)%3) % len(course)]
        if grade == '小学' and subject in ('物理','化学','生物'):
            subject = ['语文','数学','英语'][i%3]
        rate = [90,100,120,140,160,180,200,220][(i*7)%8]
        status = 'pending_review' if i%13==0 else ('offline' if i%29==0 else 'published')
        max_no += 1
        created = datetime(2026, 10, 1, 9, 0) + timedelta(hours=i*8)
        db.session.add(TutorOrder(order_no=str(max_no), full_no=full_no, publisher_id=parents[(i-1)%len(parents)].id,
            grade=grade, subject=subject, location=places[(i*3)%len(places)], student_gender=['不限','女','男'][i%3],
            teacher_requirement=requirements[(i*3)%len(requirements)], hourly_rate=str(rate), rate_value=rate,
            rate_bucket='80-100' if rate<100 else '100-150' if rate<150 else '150-200' if rate<200 else '200+',
            textbook_version=['人教版','部编版','北师大版','苏教版','外研版'][i%5],
            student_info=details[(i*2)%len(details)], status=status, created_at=created,
            published_at=created if status=='published' else None))
    db.session.commit()
    print('演示数据补充完成：', User.query.filter_by(role='parent').count(), '位家长，',
          User.query.filter_by(role='teacher').count(), '位教员，', TutorOrder.query.count(), '条需求单')

if __name__ == '__main__':
    application = create_app()
    with application.app_context():
        expand_demo()
