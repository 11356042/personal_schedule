from django.conf import settings
from django.db import models


class Semester(models.Model):
    """學期：全站選課開放燈號與課表資料的軸心。"""

    TERM_CHOICES = [(1, "第 1 學期"), (2, "第 2 學期")]

    academic_year = models.CharField("學年", max_length=9, help_text="例如 114-115")
    term = models.IntegerField("學期", choices=TERM_CHOICES)
    start_date = models.DateField("開始日期")
    end_date = models.DateField("結束日期")
    enrollment_open = models.BooleanField("選課開放中", default=False)
    enrollment_start = models.DateTimeField("選課開始時間", null=True, blank=True)
    enrollment_end = models.DateTimeField("選課結束時間", null=True, blank=True)
    withdrawal_deadline = models.DateField("停修申請期限", null=True, blank=True)
    is_current = models.BooleanField("作用中學期", default=False)

    class Meta:
        unique_together = ("academic_year", "term")
        ordering = ["-academic_year", "-term"]

    @property
    def label(self):
        return f"{self.academic_year} 學年第 {self.term} 學期"

    def __str__(self):
        return self.label


class Course(models.Model):
    COURSE_TYPE_CHOICES = [
        ("required", "必修"),
        ("elective", "選修"),
    ]

    course_code = models.CharField("課號", max_length=20, unique=True)
    name = models.CharField("課名", max_length=100)
    credits = models.FloatField("學分數")
    capacity = models.PositiveIntegerField("人數上限")
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="teaching_courses",
        verbose_name="授課老師",
    )
    is_open = models.BooleanField("開放選課", default=True)
    course_type = models.CharField(
        "必選修", max_length=10, choices=COURSE_TYPE_CHOICES, default="elective"
    )
    group_name = models.CharField("組別", max_length=30, blank=True, default="")
    location = models.CharField("上課地點", max_length=50, blank=True, default="")
    min_open = models.PositiveIntegerField("最低開課人數", default=1)
    syllabus = models.TextField("課程大綱", blank=True, default="")
    semester = models.ForeignKey(
        Semester, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="courses", verbose_name="開課學期",
    )
    department = models.ForeignKey(
        "login.Department", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="courses", verbose_name="開課系所",
    )
    grade_levels = models.CharField("適用年級", max_length=20, blank=True, default="", help_text="逗號分隔，例如 1,2")

    @property
    def enrolled_count(self):
        return self.enrollments.filter(status="enrolled").count()

    @property
    def is_open_success(self):
        """開課成功＝開放選課且已選人數達最低開課門檻。"""
        return self.is_open and self.enrolled_count >= self.min_open

    def __str__(self):
        return f"{self.course_code} {self.name}"


class CourseSchedule(models.Model):
    WEEKDAY_CHOICES = [(i, str(i)) for i in range(1, 8)]
    PERIOD_CHOICES = [(i, str(i)) for i in range(1, 15)]

    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="schedules"
    )
    weekday = models.IntegerField("星期", choices=WEEKDAY_CHOICES)
    period = models.IntegerField("節次", choices=PERIOD_CHOICES)

    class Meta:
        unique_together = ("course", "weekday", "period")
        ordering = ["weekday", "period"]

    def __str__(self):
        return f"{self.course.course_code} 星期{self.weekday} 第{self.period}節"


class Enrollment(models.Model):
    STATUS_CHOICES = [
        ("enrolled", "選課中"),
        ("withdrawn", "已停修"),
    ]

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="enrollments",
    )
    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="enrollments"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField("狀態", max_length=10, choices=STATUS_CHOICES, default="enrolled")
    grade = models.IntegerField(null=True, blank=True)
    note = models.TextField(blank=True, default="")

    class Meta:
        unique_together = ("student", "course")

    def __str__(self):
        return f"{self.student.username} -> {self.course.course_code}"


class Attendance(models.Model):
    STATUS_CHOICES = [
        ("present", "出席"),
        ("absent", "缺席"),
        ("late", "遲到"),
    ]

    enrollment = models.ForeignKey(
        Enrollment, on_delete=models.CASCADE, related_name="attendances"
    )
    date = models.DateField("日期")
    status = models.CharField("出缺勤", max_length=10, choices=STATUS_CHOICES, default="present")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recorded_attendances",
        verbose_name="記錄者",
    )

    class Meta:
        unique_together = ("enrollment", "date")
        ordering = ["-date"]

    def __str__(self):
        return f"{self.enrollment} {self.date} {self.get_status_display()}"


class WithdrawalRequest(models.Model):
    """停修申請：學生意送、管理員審核。"""

    STATUS_CHOICES = [
        ("pending", "審核中"),
        ("approved", "已核准"),
        ("rejected", "已駁回"),
    ]

    enrollment = models.ForeignKey(
        Enrollment, on_delete=models.CASCADE, related_name="withdrawal_requests"
    )
    status = models.CharField("審核狀態", max_length=10, choices=STATUS_CHOICES, default="pending")
    requested_at = models.DateTimeField("申請時間", auto_now_add=True)
    reason = models.CharField("停修原因", max_length=500, blank=True, default="")
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="reviewed_withdrawals", verbose_name="審核者",
    )
    reviewed_at = models.DateTimeField("審核時間", null=True, blank=True)

    class Meta:
        ordering = ["-requested_at"]

    def __str__(self):
        return f"{self.enrollment} {self.get_status_display()}"


class Announcement(models.Model):
    """系上公告：學生 Dashboard 右側欄。"""

    AUDIENCE_CHOICES = [
        ("department", "全系"),
        ("all", "全體"),
    ]

    title = models.CharField("標題", max_length=120)
    content = models.TextField("內容")
    audience = models.CharField("受眾", max_length=10, choices=AUDIENCE_CHOICES, default="department")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="announcements", verbose_name="發布者",
    )
    created_at = models.DateTimeField("發布時間", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class CommunityPost(models.Model):
    """學生專屬匿名選課討論區貼文（老師與管理員不可存取）。"""

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="community_posts",
    )
    course = models.ForeignKey(
        Course, on_delete=models.SET_NULL, null=True, blank=True, related_name="community_posts"
    )
    content = models.TextField("內容")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"[匿名] {self.content[:20]}"