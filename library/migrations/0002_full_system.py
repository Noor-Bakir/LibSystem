from datetime import timedelta

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

from library.text import normalize_ar


def forwards(apps, schema_editor):
    Book = apps.get_model('library', 'Book')
    Borrowing = apps.get_model('library', 'Borrowing')
    Profile = apps.get_model('library', 'Profile')
    User = apps.get_model(*settings.AUTH_USER_MODEL.split('.'))

    # نص البحث الموحّد للكتب الموجودة
    for book in Book.objects.all():
        book.search_text = normalize_ar(f'{book.title} {book.author} {book.publisher}')
        book.save(update_fields=['search_text'])

    # الأعضاء الحاليون يُعتبرون موافَقاً عليهم
    for user in User.objects.all():
        Profile.objects.get_or_create(user=user, defaults={'approved': True})

    # موعد إرجاع للإعارات الجارية التي ليس لها موعد
    for loan in Borrowing.objects.filter(returned=False, due_date__isnull=True):
        loan.due_date = loan.borrow_date + timedelta(days=14)
        loan.save(update_fields=['due_date'])


class Migration(migrations.Migration):

    dependencies = [
        ('library', '0001_initial'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterModelOptions(
            name='book',
            options={'ordering': ['number', 'title']},
        ),
        migrations.AddField(
            model_name='book',
            name='number',
            field=models.PositiveIntegerField(blank=True, null=True, unique=True),
        ),
        migrations.AddField(
            model_name='book',
            name='publisher',
            field=models.CharField(blank=True, default='', max_length=200),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name='book',
            name='search_text',
            field=models.TextField(blank=True, default='', editable=False),
        ),
        migrations.AlterField(
            model_name='book',
            name='author',
            field=models.CharField(blank=True, max_length=200),
        ),
        migrations.AlterField(
            model_name='book',
            name='isbn',
            field=models.CharField(blank=True, max_length=13, null=True, unique=True),
        ),
        migrations.AddField(
            model_name='borrowing',
            name='due_date',
            field=models.DateField(blank=True, null=True),
        ),
        migrations.CreateModel(
            name='Profile',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('phone', models.CharField(blank=True, max_length=24)),
                ('approved', models.BooleanField(default=False)),
                ('notes', models.TextField(blank=True)),
                ('user', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='profile', to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
