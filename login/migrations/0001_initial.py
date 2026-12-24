import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Department",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("code", models.CharField(max_length=10, unique=True, verbose_name="系所代碼")),
                ("name", models.CharField(max_length=50, unique=True, verbose_name="系所名稱")),
            ],
        ),
        migrations.CreateModel(
            name="SchoolClass",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("name", models.CharField(max_length=50, unique=True, verbose_name="班級名稱")),
                (
                    "grade",
                    models.IntegerField(
                        blank=True,
                        choices=[(1, "1年級"), (2, "2年級"), (3, "3年級"), (4, "4年級")],
                        null=True,
                        verbose_name="年級",
                    ),
                ),
                (
                    "department",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="classes",
                        to="login.department",
                        verbose_name="所屬系所",
                    ),
                ),
            ],
        ),
        migrations.CreateModel(
            name="UserProfile",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "role",
                    models.CharField(
                        choices=[("student", "學生"), ("teacher", "老師"), ("admin", "管理員")],
                        max_length=10,
                        verbose_name="角色",
                    ),
                ),
                (
                    "real_name",
                    models.CharField(blank=True, max_length=50, null=True, verbose_name="真實姓名"),
                ),
                (
                    "student_id",
                    models.CharField(blank=True, max_length=20, null=True, verbose_name="學號/教職號"),
                ),
                (
                    "avatar",
                    models.FileField(blank=True, null=True, upload_to="avatars/", verbose_name="大頭貼"),
                ),
                (
                    "advisor_name",
                    models.CharField(blank=True, default="", max_length=50, verbose_name="導師"),
                ),
                (
                    "enrollment_year",
                    models.IntegerField(blank=True, null=True, verbose_name="入學年"),
                ),
                (
                    "grade",
                    models.IntegerField(
                        blank=True,
                        choices=[(1, "1年級"), (2, "2年級"), (3, "3年級"), (4, "4年級")],
                        null=True,
                        verbose_name="年級",
                    ),
                ),
                (
                    "office_hours",
                    models.CharField(blank=True, default="", max_length=100, verbose_name="Office Hour"),
                ),
                (
                    "office_location",
                    models.CharField(blank=True, default="", max_length=50, verbose_name="研究室"),
                ),
                (
                    "office_phone",
                    models.CharField(blank=True, default="", max_length=20, verbose_name="分機"),
                ),
                (
                    "program_type",
                    models.CharField(
                        blank=True,
                        choices=[
                            ("進修學士班", "進修學士班"),
                            ("碩士班", "碩士班"),
                            ("四技", "四技"),
                            ("五專", "五專"),
                            ("二技", "二技"),
                        ],
                        default="",
                        max_length=20,
                        verbose_name="修業別",
                    ),
                ),
                (
                    "department",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="members",
                        to="login.department",
                        verbose_name="所屬系所",
                    ),
                ),
                (
                    "school_class",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        to="login.schoolclass",
                        verbose_name="班級",
                    ),
                ),
                (
                    "user",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="profile",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
        ),
        migrations.CreateModel(
            name="OfficeHour",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "weekday",
                    models.IntegerField(
                        choices=[(1, "1"), (2, "2"), (3, "3"), (4, "4"), (5, "5"), (6, "6"), (7, "7")],
                        verbose_name="星期",
                    ),
                ),
                (
                    "period",
                    models.IntegerField(
                        choices=[
                            (1, "1"),
                            (2, "2"),
                            (3, "3"),
                            (4, "4"),
                            (5, "5"),
                            (6, "6"),
                            (7, "7"),
                            (8, "8"),
                            (9, "9"),
                            (10, "10"),
                            (11, "11"),
                            (12, "12"),
                            (13, "13"),
                            (14, "14"),
                        ],
                        verbose_name="節次",
                    ),
                ),
                (
                    "teacher",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="office_hours",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "unique_together": {("teacher", "weekday", "period")},
            },
        ),
    ]
