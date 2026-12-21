from django.core.management.base import BaseCommand
from django.contrib.auth.models import User

from courses.models import (
    Course, CourseSchedule, Enrollment, CommunityPost,
    Semester, Announcement,
)
from login.models import UserProfile, SchoolClass, Department, OfficeHour


class Command(BaseCommand):
    help = "Seed sample courses, schedules, and enrollments for testing"

    def handle(self, *args, **options):
        im_dept, _ = Department.objects.get_or_create(
            code="IM", defaults={"name": "資訊管理系"}
        )
        cs_dept, _ = Department.objects.get_or_create(
            code="CS", defaults={"name": "資訊工程系"}
        )

        semester, _ = Semester.objects.get_or_create(
            academic_year="115", term=1,
            defaults={
                "start_date": "2026-09-01",
                "end_date": "2027-01-31",
                "enrollment_open": True,
                "enrollment_start": "2026-12-15T09:00:00",
                "enrollment_end": "2027-01-15T17:00:00",
                "withdrawal_deadline": "2026-12-31",
                "is_current": True,
            },
        )
        Semester.objects.filter(is_current=True).exclude(pk=semester.pk).update(is_current=False)

        teachers_data = [
            ("t_prof_chen", "陳大明", "TChen12345", "資館 501", "2101", "週三 12:00–13:00"),
            ("t_prof_lin", "林美麗", "TLin12345", "資館 502", "2102", "週二 14:00–15:00"),
            ("t_prof_wang", "王志強", "TWang12345", "資館 503", "2103", "週四 10:00–11:00"),
        ]
        TEACHER_OFFICE_SLOTS = {
            "t_prof_chen": (3, 6),
            "t_prof_lin": (2, 6),
            "t_prof_wang": (4, 6),
        }

        teacher_users = []
        for username, real_name, password, office, phone, office_hours in teachers_data:
            user, created = User.objects.get_or_create(username=username)
            if created:
                user.set_password(password)
                user.save()
            profile, _ = UserProfile.objects.get_or_create(
                user=user,
                defaults={"role": "teacher", "real_name": real_name}
            )
            profile.role = "teacher"
            profile.real_name = real_name
            profile.department = im_dept
            profile.office_location = office
            profile.office_phone = phone
            profile.office_hours = office_hours
            profile.save()
            teacher_users.append(user)
            OfficeHour.objects.get_or_create(teacher=user, weekday=TEACHER_OFFICE_SLOTS[username][0], period=TEACHER_OFFICE_SLOTS[username][1])
            self.stdout.write(f"[老師] {username} / {real_name}")

        students_data = [
            ("stu_41210001", "張小明", "11356001", "Stu12345"),
            ("stu_41210002", "李小華", "11356002", "Stu12345"),
            ("stu_41210003", "陳雅婷", "11356003", "Stu12345"),
            ("stu_41210004", "王國維", "11356004", "Stu12345"),
        ]

        school_class, _ = SchoolClass.objects.get_or_create(name="資管二甲")
        school_class.department = im_dept
        school_class.grade = 2
        school_class.save()

        # 既有班級回填系所與年級（名稱含系所關鍵字、年級取數字）
        for sc in SchoolClass.objects.all():
            if sc.department_id is not None and sc.grade is not None:
                continue
            if "資訊管理" in sc.name or "資管" in sc.name:
                sc.department = im_dept
            elif "資訊工程" in sc.name or "資工" in sc.name:
                sc.department = cs_dept
            # 班級名稱以中文數字標記年級（一甲～五甲）
            cn_grade = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5}
            for ch in sc.name:
                if ch.isdigit():
                    sc.grade = int(ch)
                    break
                if ch in cn_grade:
                    sc.grade = cn_grade[ch]
                    break
            sc.save()

        student_users = []
        for username, real_name, student_id, password in students_data:
            user, created = User.objects.get_or_create(username=username)
            if created:
                user.set_password(password)
                user.save()
            profile, _ = UserProfile.objects.get_or_create(
                user=user,
                defaults={
                    "role": "student",
                    "real_name": real_name,
                    "student_id": student_id,
                    "school_class": school_class,
                }
            )
            profile.role = "student"
            profile.real_name = real_name
            profile.student_id = student_id
            profile.school_class = school_class
            profile.department = im_dept
            profile.grade = 2
            profile.advisor_name = "陳志明"
            profile.enrollment_year = 113
            profile.program_type = "日間部"
            profile.save()
            student_users.append(user)
            self.stdout.write(f"[學生] {username} / {real_name} / {student_id}")

        courses_data = [
            {
                "code": "CS101", "name": "程式設計概論", "credits": 3, "capacity": 50,
                "teacher_idx": 0, "type": "required", "group": "", "location": "資館 R101",
                "min_open": 2,
                "grades": "1,2",
                "syllabus": "本課程介紹程式設計基本概念，包括變數、流程控制、函式與基礎演算法。",
                "schedules": [(1, 1), (1, 2), (3, 1), (3, 2)],
            },
            {
                "code": "CS201", "name": "資料結構", "credits": 3, "capacity": 40,
                "teacher_idx": 0, "type": "required", "group": "", "location": "資館 R202",
                "min_open": 2,
                "grades": "2",
                "syllabus": "講解線性與非線性資料結構：串列、鏈串列、堆疊、佇列、樹與圖，以及排序與搜尋演算法。",
                "schedules": [(2, 3), (2, 4), (4, 3), (4, 4)],
            },
            {
                "code": "CS301", "name": "資料庫管理", "credits": 3, "capacity": 35,
                "teacher_idx": 1, "type": "elective", "group": "A組", "location": "資館 R303",
                "min_open": 2,
                "grades": "2,3,4",
                "syllabus": "介紹關聯式資料庫設計、SQL、正規化、交易與索引，並實作小型資料庫應用。",
                "schedules": [(1, 3), (1, 4), (5, 1), (5, 2)],
            },
            {
                "code": "CS401", "name": "網頁前端開發", "credits": 2.5, "capacity": 30,
                "teacher_idx": 1, "type": "elective", "group": "B組", "location": "資館 R305",
                "min_open": 2,
                "grades": "2,3,4",
                "syllabus": "以 HTML、CSS 與 JavaScript 實作響應式網頁，並介紹前端框架基礎。",
                "schedules": [(2, 1), (2, 2), (4, 1), (4, 2)],
            },
            {
                "code": "CS501", "name": "人工智慧導論", "credits": 3, "capacity": 25,
                "teacher_idx": 2, "type": "elective", "group": "", "location": "資館 R401",
                "min_open": 2,
                "grades": "3,4",
                "syllabus": "介紹人工智慧基礎概念：機器學習、神經網路、自然語言處理與電腦視覺概觀。",
                "schedules": [(3, 3), (3, 4), (5, 3), (5, 4)],
            },
            {
                "code": "GE101", "name": "公民與社會", "credits": 2, "capacity": 60,
                "teacher_idx": 2, "type": "required", "group": "", "location": "綜合館 G201",
                "min_open": 2,
                "grades": "1,2,3,4",
                "syllabus": "探討公民權利與義務、社會結構與公共政策參與。",
                "schedules": [(1, 5), (3, 5)],
            },
            {
                "code": "GE201", "name": "職場溝通技巧", "credits": 2, "capacity": 45,
                "teacher_idx": 0, "type": "elective", "group": "", "location": "綜合館 G305",
                "min_open": 2,
                "grades": "2,3,4",
                "syllabus": "訓練職場表達、簡報、談判與團隊溝通技巧。",
                "schedules": [(4, 5), (6, 9), (6, 10)],
            },
            {
                "code": "CS601", "name": "軟體工程", "credits": 3, "capacity": 30,
                "teacher_idx": 1, "type": "elective", "group": "A組", "location": "資館 R402",
                "min_open": 30,
                "grades": "3,4",
                "syllabus": "介紹軟體開發流程、需求分析、設計模式、測試與版本控制實務。",
                "schedules": [(2, 5), (4, 5), (7, 9)],
            },
        ]

        for cd in courses_data:
            course, created = Course.objects.get_or_create(
                course_code=cd["code"],
                defaults={
                    "name": cd["name"],
                    "credits": cd["credits"],
                    "capacity": cd["capacity"],
                    "teacher": teacher_users[cd["teacher_idx"]],
                    "is_open": True,
                    "course_type": cd["type"],
                    "group_name": cd["group"],
                    "location": cd["location"],
                    "min_open": cd["min_open"],
                    "syllabus": cd["syllabus"],
                    "semester": semester,
                    "department": im_dept,
                    "grade_levels": cd["grades"],
                }
            )
            if not created:
                course.name = cd["name"]
                course.credits = cd["credits"]
                course.capacity = cd["capacity"]
                course.teacher = teacher_users[cd["teacher_idx"]]
                course.course_type = cd["type"]
                course.group_name = cd["group"]
                course.location = cd["location"]
                course.min_open = cd["min_open"]
                course.syllabus = cd["syllabus"]
                course.semester = semester
                course.department = im_dept
                course.grade_levels = cd["grades"]
                course.save()
            for weekday, period in cd["schedules"]:
                CourseSchedule.objects.get_or_create(
                    course=course, weekday=weekday, period=period
                )
            if created:
                self.stdout.write(f"[課程] {cd['code']} {cd['name']}")

        enrollments_data = [
            (0, "CS101"), (0, "CS201"), (0, "GE101"),
            (1, "CS101"), (1, "CS301"), (1, "GE201"),
            (2, "CS201"), (2, "CS401"), (2, "GE101"),
            (3, "CS301"), (3, "CS501"), (3, "GE201"),
        ]

        for stu_idx, course_code in enrollments_data:
            try:
                student = student_users[stu_idx]
                course = Course.objects.get(course_code=course_code)
                Enrollment.objects.get_or_create(student=student, course=course)
            except (IndexError, Course.DoesNotExist):
                pass

        demo_posts = [
            ("有人選到軟體工程嗎？聽說很難搶", "CS601"),
            ("請問資料結構的功課多嗎？", "CS201"),
            ("人工智慧導論老師人很好，推！", "CS501"),
        ]
        first_student = student_users[0]
        for content, code in demo_posts:
            if not CommunityPost.objects.filter(content=content).exists():
                course = Course.objects.filter(course_code=code).first()
                CommunityPost.objects.create(
                    student=first_student, course=course, content=content
                )

        announcements_data = [
            ("115-1 選課作業時程公告", "本學期選課於 12/15 上午 9 時開放第一階段加選，請同學把握時間完成選課。", "department"),
            ("停修申請說明", "欲停修同學請於 12/31 前提出申請，停修後總學分不得低於最低學分下限。", "department"),
            ("耶誕假期課表異動", "耶誕假期期間（12/24–12/25）停止補課，該兩日課程順延，詳見教務處公告。", "all"),
        ]
        for title, content, audience in announcements_data:
            if not Announcement.objects.filter(title=title).exists():
                Announcement.objects.create(
                    title=title, content=content, audience=audience,
                    author=teacher_users[0],
                )

        self.stdout.write(self.style.SUCCESS("\n[完成] 種子資料建立成功"))
        self.stdout.write(f"  學期: {semester.label}（選課{'開放' if semester.enrollment_open else '鎖定'}）")
        self.stdout.write(f"  系所: {Department.objects.count()} 個")
        self.stdout.write(f"  老師: {len(teacher_users)} 位")
        self.stdout.write(f"  學生: {len(student_users)} 位")
        self.stdout.write(f"  課程: {Course.objects.count()} 門")
        self.stdout.write(f"  選課: {Enrollment.objects.count()} 筆")
        self.stdout.write(f"  討論區貼文: {CommunityPost.objects.count()} 則")
        self.stdout.write(f"  公告: {Announcement.objects.count()} 則")