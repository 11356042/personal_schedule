from django.db import migrations, models
from django.conf import settings


class Migration(migrations.Migration):

    dependencies = [
        ('login', '0002_userprofile_real_name_userprofile_student_id'),
    ]

    operations = [
        migrations.AlterField(
            model_name='userprofile',
            name='role',
            field=models.CharField(
                choices=[('student', '學生'), ('teacher', '老師'), ('admin', '管理員')],
                max_length=10,
                verbose_name='角色',
            ),
        ),
    ]