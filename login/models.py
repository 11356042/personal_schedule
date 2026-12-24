from django.db import models
from django.contrib.auth.models import User

# 0. 系所表
class Department(models.Model):
    code = models.CharField(max_length=10, unique=True, verbose_name="系所代碼")
    name = models.CharField(max_length=50, unique=True, verbose_name="系所名稱")

    def __str__(self):
        return f"{self.code} {self.name}"

# 1. 班級表
class SchoolClass(models.Model):
    GRADE_CHOICES = [(i, f"{i}年級") for i in range(1, 5)]

    name = models.CharField(max_length=50, unique=True, verbose_name="班級名稱")
    department = models.ForeignKey(
        Department, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="classes", verbose_name="所屬系所",
    )
    grade = models.IntegerField(
        "年級", choices=GRADE_CHOICES, null=True, blank=True,
    )

    def __str__(self):
        return self.name

# 2. 使用者身分擴充表 (1 對 1 關聯 auth_user)
class UserProfile(models.Model):
    ROLE_CHOICES = (
        ('student', '學生'),
        ('teacher', '老師'),
        ('admin', '管理員'),
    )
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, verbose_name="角色")
    real_name = models.CharField(max_length=50, blank=True, null=True, verbose_name="真實姓名")
    student_id = models.CharField(max_length=20, blank=True, null=True, verbose_name="學號/教職號")
    
    school_class = models.ForeignKey(
        SchoolClass, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        verbose_name="班級"
    )
    avatar = models.FileField("大頭貼", upload_to="avatars/", blank=True, null=True)

    # 學生唯讀資料（帳號頁僅顯示不可改）
    department = models.ForeignKey(
        Department, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="members", verbose_name="所屬系所",
    )
    grade = models.IntegerField("年級", choices=SchoolClass.GRADE_CHOICES, null=True, blank=True)
    advisor_name = models.CharField("導師", max_length=50, blank=True, default="")
    enrollment_year = models.IntegerField("入學年", null=True, blank=True)
    PROGRAM_CHOICES = [
        ("進修學士班", "進修學士班"),
        ("碩士班", "碩士班"),
        ("四技", "四技"),
        ("五專", "五專"),
        ("二技", "二技"),
    ]
    program_type = models.CharField("修業別", max_length=20, choices=PROGRAM_CHOICES, blank=True, default="")

    # 老師公開資訊（教師課表頁上方資訊卡）
    office_location = models.CharField("研究室", max_length=50, blank=True, default="")
    office_phone = models.CharField("分機", max_length=20, blank=True, default="")
    office_hours = models.CharField("Office Hour", max_length=100, blank=True, default="")

    def __str__(self):
        return f"{self.real_name or self.user.username} ({self.get_role_display()})"


class OfficeHour(models.Model):
    """教師輔導時間時段（教師課表頁綠色區塊）。"""

    teacher = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="office_hours"
    )
    weekday = models.IntegerField("星期", choices=[(i, str(i)) for i in range(1, 8)])
    period = models.IntegerField("節次", choices=[(i, str(i)) for i in range(1, 15)])

    class Meta:
        unique_together = ("teacher", "weekday", "period")

    def __str__(self):
        return f"{self.teacher.username} 星期{self.weekday} 第{self.period}節"