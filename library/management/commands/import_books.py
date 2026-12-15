import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from library.models import Book

DEFAULT_PATH = Path(__file__).resolve().parents[2] / 'data' / 'books.json'


class Command(BaseCommand):
    help = 'يستورد كتب المكتبة من ملف JSON (الافتراضي: library/data/books.json). آمن للتكرار.'

    def add_arguments(self, parser):
        parser.add_argument('path', nargs='?', default=str(DEFAULT_PATH))

    def handle(self, *args, **options):
        path = Path(options['path'])
        if not path.exists():
            raise CommandError(f'الملف غير موجود: {path}')
        rows = json.loads(path.read_text(encoding='utf8')).get('books', [])
        created = updated = 0
        with transaction.atomic():
            for row in rows:
                defaults = {'title': row['t'], 'author': row.get('a', ''), 'publisher': row.get('p', '')}
                number = row.get('n')
                if number is not None:
                    _, was_created = Book.objects.update_or_create(number=int(number), defaults=defaults)
                else:
                    # كتاب بلا رقم: نطابقه بالعنوان والمؤلف
                    _, was_created = Book.objects.update_or_create(
                        number=None, title=defaults['title'], author=defaults['author'],
                        defaults={'publisher': defaults['publisher']})
                if was_created:
                    created += 1
                else:
                    updated += 1
        self.stdout.write(self.style.SUCCESS(f'تم الاستيراد: {created} جديد، {updated} محدَّث.'))
