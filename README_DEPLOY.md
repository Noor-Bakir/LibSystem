# الرّكن الثّقافي: التجربة والنشر على الإنترنت

## ما الذي في النظام
- **الفهرس العام** (بلا تسجيل دخول): 700 كتاب، بحث بالعنوان والمؤلف والدار والرقم (يتجاوز اختلاف الهمزات والتشكيل)، وحالة كل كتاب (متاح / مُعار).
- **الأعضاء:** يسجّلون حساباً بالاسم والهاتف، ويبقى حسابهم «بانتظار الموافقة» حتى يوافق الأمين. بعد الموافقة يستعير العضو حتى 3 كتب لمدة 14 يوماً، ويرى كتبه ومواعيد الإرجاع، ويُرجع بنفسه.
- **أمين المكتبة** (حساب `is_staff`): لوحة تحكم، إدارة الإعارات (قيد الإعارة / متأخرة / مُرجَعة)، إدارة الأعضاء (موافقة، إيقاف، ملاحظات، سجل كل عضو)، إعارة وإرجاع نيابةً عن العضو من صفحة الكتاب، وإضافة الكتب وتعديلها.
- **الخصوصية:** الزائر والعضو لا يريان من يستعير كتاباً، بل يريان فقط أنه مُعار وأقرب موعد لتوفره. أسماء المستعيرين وهواتفهم للأمين فقط.

## 1) التجربة على جهازك أولاً (VS Code)
```
git fetch origin
git checkout full-system
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```
قبل التشغيل **انسخ ملف `db.sqlite3` احتياطاً** إن كانت فيه بيانات تهمّك، ثم:
```
python manage.py test          # اختبارات آلية: يجب أن تنجح كلها
python manage.py migrate       # يحدّث قاعدة البيانات (الأعضاء الحاليون يصبحون موافَقاً عليهم)
python manage.py import_books  # يستورد الكتب الـ700 (آمن للتكرار)
python manage.py createsuperuser
python manage.py runserver
```
افتح http://localhost:8000 وجرّب: التسجيل بحساب عادي، موافقتك عليه من `/manage/members/`، ثم الاستعارة والإرجاع.
إن ظهرت رسالة عن تغييرات غير مطبّقة على النماذج فنفّذ `python manage.py makemigrations` ثم `migrate`.

## 2) النشر على PythonAnywhere (مجاناً، HTTPS جاهز)
1. أنشئ حساباً «Beginner» على pythonanywhere.com. اسم المستخدم يصبح رابطك: `اسمك.pythonanywhere.com`.
2. من تبويب Consoles افتح **Bash** ونفّذ (بدّل `USER` باسمك):
```
git clone https://github.com/Noor-Bakir/LibSystem.git
cd LibSystem
git checkout full-system        # أو main بعد دمج الـ Pull Request
mkvirtualenv --python=/usr/bin/python3.10 lib
pip install -r requirements.txt
rm -f db.sqlite3                # لا تنقل بيانات التجربة إلى الموقع الحقيقي
python manage.py migrate
python manage.py import_books
python manage.py createsuperuser
python manage.py collectstatic --noinput
python -c "import secrets; print(secrets.token_urlsafe(50))"   # انسخ الناتج: هذا مفتاحك السري
```
3. تبويب **Web** ثم Add a new web app ثم Manual configuration ثم Python 3.10، وضبط:
   - Source code: `/home/USER/LibSystem`
   - Virtualenv: `/home/USER/.virtualenvs/lib`
   - Static files: الرابط `/static/` والمسار `/home/USER/LibSystem/staticfiles`
4. افتح ملف WSGI (الرابط داخل تبويب Web) واستبدل كل محتواه بما يلي:
```python
import os, sys
path = '/home/USER/LibSystem'
if path not in sys.path:
    sys.path.insert(0, path)

os.environ['DJANGO_SETTINGS_MODULE'] = 'library_project.settings'
os.environ['DJANGO_DEBUG'] = '0'
os.environ['DJANGO_SECRET_KEY'] = 'ضع هنا المفتاح الذي نسخته'
os.environ['DJANGO_ALLOWED_HOSTS'] = 'USER.pythonanywhere.com'
os.environ['DJANGO_CSRF_ORIGINS'] = 'https://USER.pythonanywhere.com'

from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()
```
5. اضغط **Reload**. افتح `https://USER.pythonanywhere.com`.

بدون ضبط `DJANGO_SECRET_KEY` و`DJANGO_ALLOWED_HOSTS` يرفض الموقع الإقلاع عمداً (حماية). 

## 3) بعد النشر
- ادخل بحساب الـ superuser من `/login/`، ثم `/dashboard/` للوحة الأمين. صفحة `/admin/` هي لوحة Django التقنية (للطوارئ).
- شارك رابط الموقع مع المصلّين واطبع منه رمز QR. يستطيعون «تثبيت التطبيق» على أندرويد من Chrome ومن Safari على آيفون.
- **تحديث الموقع لاحقاً:** في Bash: `cd LibSystem && git pull && python manage.py migrate && python manage.py collectstatic --noinput`، ثم Reload.
- **النسخ الاحتياطي:** كل البيانات في ملف `db.sqlite3` داخل مجلد المشروع. نزّله من تبويب Files كل أسبوع.
- الحساب المجاني يتطلب الضغط على زر «Run until 3 months from today» في تبويب Web كل ثلاثة أشهر، وإلا يتوقف الموقع.

## الإعدادات (في `library/models.py`)
`LOAN_DAYS = 14` مدة الإعارة، و`MAX_ACTIVE_LOANS = 3` أقصى عدد كتب للعضو.

## إضافة كتب جديدة
من الأمين: زر «＋ كتاب». ولإضافة دفعة كبيرة حدّث `library/data/books.json` ونفّذ `python manage.py import_books`.
