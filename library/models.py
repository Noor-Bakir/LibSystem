from datetime import timedelta

from django.contrib.auth.models import User
from django.db import models
from django.db.models import Count, Q
from django.utils import timezone

from .text import normalize_ar

LOAN_DAYS = 14          # مدة الإعارة الافتراضية بالأيام
MAX_ACTIVE_LOANS = 3    # أقصى عدد كتب يستعيرها العضو في وقت واحد


class BookQuerySet(models.QuerySet):
    def with_loans(self):
        """يضيف عدد النسخ المُعارة حالياً لكل كتاب (active_count) باستعلام واحد."""
        return self.annotate(
            active_count=Count('borrowing', filter=Q(borrowing__returned=False))
        )


# نموذج الكتاب
class Book(models.Model):
    number = models.PositiveIntegerField(null=True, blank=True, unique=True)   # رقم الكتاب على الرف
    title = models.CharField(max_length=200)                                   # عنوان الكتاب
    author = models.CharField(max_length=200, blank=True)                      # المؤلف
    publisher = models.CharField(max_length=200, blank=True)                   # دار النشر
    isbn = models.CharField(max_length=13, unique=True, null=True, blank=True) # ISBN (اختياري)
    quantity = models.IntegerField(default=1)                                  # عدد النسخ
    available = models.BooleanField(default=True)                              # مسموح بإعارته؟
    search_text = models.TextField(blank=True, default='', editable=False)     # نص موحّد للبحث

    objects = BookQuerySet.as_manager()

    class Meta:
        ordering = ['number', 'title']

    def save(self, *args, **kwargs):
        self.search_text = normalize_ar(f'{self.title} {self.author} {self.publisher}')
        update_fields = kwargs.get('update_fields')
        if update_fields is not None and 'search_text' not in update_fields:
            kwargs['update_fields'] = list(update_fields) + ['search_text']
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title

    @property
    def loaned(self):
        if hasattr(self, 'active_count'):
            return self.active_count
        return self.borrowing_set.filter(returned=False).count()

    @property
    def copies_available(self):
        return max(0, self.quantity - self.loaned)

    @property
    def is_available(self):
        return self.available and self.copies_available > 0

    @property
    def next_due_date(self):
        """أقرب موعد إرجاع متوقع إن كانت كل النسخ مُعارة."""
        loan = self.borrowing_set.filter(returned=False, due_date__isnull=False).order_by('due_date').first()
        return loan.due_date if loan else None


# نموذج الاستعارة
class Borrowing(models.Model):
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    borrow_date = models.DateField(auto_now_add=True)       # تاريخ الاستعارة
    due_date = models.DateField(null=True, blank=True)      # موعد الإرجاع
    return_date = models.DateField(null=True, blank=True)   # تاريخ الإرجاع الفعلي
    returned = models.BooleanField(default=False)           # هل أُرجع؟

    def __str__(self):
        return f"{self.user} - {self.book}"

    @property
    def is_overdue(self):
        return (not self.returned and self.due_date is not None
                and self.due_date < timezone.localdate())

    @property
    def days_late(self):
        if not self.is_overdue:
            return 0
        return (timezone.localdate() - self.due_date).days

    @property
    def days_left(self):
        if self.returned or self.due_date is None:
            return None
        return (self.due_date - timezone.localdate()).days


# ملف العضو: الهاتف وحالة الموافقة وملاحظات الأمين
class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    phone = models.CharField(max_length=24, blank=True)
    approved = models.BooleanField(default=False)   # وافق الأمين على عضويته؟
    notes = models.TextField(blank=True)            # ملاحظات خاصة بالأمين

    def __str__(self):
        return f'ملف {self.user}'


def get_profile(user):
    """يعيد ملف العضو وينشئه إن لم يوجد (الموظفون موافَق عليهم تلقائياً)."""
    profile, _ = Profile.objects.get_or_create(user=user, defaults={'approved': user.is_staff})
    return profile


def default_due_date(days=LOAN_DAYS):
    return timezone.localdate() + timedelta(days=days)
