from functools import wraps

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, F, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import BookForm, RegisterForm
from .models import (LOAN_DAYS, MAX_ACTIVE_LOANS, Book, Borrowing, Profile,
                      default_due_date, get_profile)
from .text import normalize_ar

BOOKS_PER_PAGE = 24
ROWS_PER_PAGE = 30


# ---------------------------------------------------------------- مساعدات
def staff_required(view):
    """للأمين فقط: غير المسجّل يُحوَّل إلى الدخول، والعضو العادي يُمنع (403)."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not (request.user.is_active and request.user.is_staff):
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return wrapper


def can_borrow(user):
    return bool(user.is_authenticated and user.is_active
                and (user.is_staff or get_profile(user).approved))


def borrow_error(user, book):
    """يعيد نص سبب المنع، أو None إن كانت الإعارة ممكنة."""
    if not can_borrow(user):
        return 'حسابك بانتظار موافقة أمين المكتبة، وبعدها تستطيع الاستعارة.'
    if not book.available:
        return 'هذا الكتاب غير متاح للإعارة.'
    if book.loaned >= book.quantity:
        return 'جميع نسخ هذا الكتاب مُعارة حالياً.'
    if Borrowing.objects.filter(user=user, book=book, returned=False).exists():
        return 'هذا الكتاب لديك بالفعل.'
    if Borrowing.objects.filter(user=user, returned=False).count() >= MAX_ACTIVE_LOANS:
        return f'وصلت إلى الحد الأقصى ({MAX_ACTIVE_LOANS} كتب). أرجع كتاباً أولاً.'
    return None


def safe_next(request, default):
    target = request.POST.get('next') or request.GET.get('next') or ''
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()},
                                                  require_https=request.is_secure()):
        return target
    return default


def display_name(user):
    return user.get_full_name() or user.username


# ---------------------------------------------------------------- الكتالوج (عام)
def search_books(request):
    q = request.GET.get('q', '').strip()
    books = Book.objects.with_loans()
    for term in normalize_ar(q).split():
        cond = Q(search_text__contains=term)
        if term.isdigit():
            cond |= Q(number=int(term))
        books = books.filter(cond)
    if request.GET.get('available') == '1':
        books = books.filter(available=True, active_count__lt=F('quantity'))
    return q, books.order_by('number', 'title', 'id')


def book_list(request):
    q, books = search_books(request)
    page_obj = Paginator(books, BOOKS_PER_PAGE).get_page(request.GET.get('page'))
    params = request.GET.copy()
    params.pop('page', None)
    my_book_ids = set()
    if request.user.is_authenticated:
        my_book_ids = set(Borrowing.objects.filter(user=request.user, returned=False)
                          .values_list('book_id', flat=True))
    return render(request, 'library/book_list.html', {
        'page_obj': page_obj,
        'q': q,
        'only_available': request.GET.get('available') == '1',
        'qs': params.urlencode(),
        'my_book_ids': my_book_ids,
        'can_borrow': can_borrow(request.user),
    })


def book_search(request):
    return book_list(request)


def book_detail(request, pk):
    book = get_object_or_404(Book.objects.with_loans(), pk=pk)
    ctx = {'book': book, 'can_borrow': can_borrow(request.user), 'my_loan': None}
    if request.user.is_authenticated:
        ctx['my_loan'] = Borrowing.objects.filter(user=request.user, book=book, returned=False).first()
    if book.copies_available == 0:
        ctx['next_due'] = book.next_due_date
    if request.user.is_authenticated and request.user.is_staff:
        ctx['active_loans'] = (Borrowing.objects.filter(book=book, returned=False)
                               .select_related('user', 'user__profile').order_by('due_date'))
        ctx['history'] = (Borrowing.objects.filter(book=book, returned=True)
                          .select_related('user').order_by('-id')[:10])
        ctx['members'] = (User.objects.filter(is_staff=False, is_active=True, profile__approved=True)
                          .order_by('first_name', 'username'))
        ctx['loan_days'] = LOAN_DAYS
    return render(request, 'library/book_detail.html', ctx)


# ---------------------------------------------------------------- إدارة الكتب (الأمين)
@staff_required
def book_add(request):
    form = BookForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'تمت إضافة الكتاب.')
        return redirect('book_list')
    return render(request, 'library/book_form.html', {'form': form, 'title': 'إضافة كتاب'})


@staff_required
def book_edit(request, pk):
    book = get_object_or_404(Book, pk=pk)
    form = BookForm(request.POST or None, instance=book)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'تم حفظ التعديلات.')
        return redirect('book_detail', pk=book.pk)
    return render(request, 'library/book_form.html', {'form': form, 'title': 'تعديل كتاب'})


@staff_required
def book_delete(request, pk):
    book = get_object_or_404(Book, pk=pk)
    if book.loaned > 0:
        messages.error(request, 'لا يمكن حذف كتاب لديه نسخ مُعارة. استرجعها أولاً.')
        return redirect('book_detail', pk=book.pk)
    if request.method == 'POST':
        book.delete()
        messages.success(request, 'تم حذف الكتاب.')
        return redirect('book_list')
    return render(request, 'library/book_confirm_delete.html', {'book': book})


# ---------------------------------------------------------------- الدخول والتسجيل
def user_login(request):
    form = AuthenticationForm(request, data=request.POST or None)
    if request.method == 'POST' and form.is_valid():
        login(request, form.get_user())
        return redirect(safe_next(request, 'book_list'))
    return render(request, 'library/login.html', {'form': form, 'next': request.GET.get('next', '')})


def user_logout(request):
    logout(request)
    return redirect('book_list')


def user_register(request):
    if request.user.is_authenticated:
        return redirect('book_list')
    form = RegisterForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, 'تم إنشاء حسابك. تصفّح الفهرس الآن، وتستطيع الاستعارة بعد موافقة أمين المكتبة.')
        return redirect('book_list')
    return render(request, 'library/register.html', {'form': form})


# ---------------------------------------------------------------- الاستعارة (العضو)
@login_required
@require_POST
def borrow_book(request, pk):
    with transaction.atomic():
        book = get_object_or_404(Book.objects.select_for_update(), pk=pk)
        error = borrow_error(request.user, book)
        if error:
            messages.error(request, error)
        else:
            Borrowing.objects.create(user=request.user, book=book, due_date=default_due_date())
            messages.success(request, f'تمت استعارة «{book.title}». موعد الإرجاع بعد {LOAN_DAYS} يوماً.')
    return redirect(safe_next(request, 'my_books'))


def _mark_returned(borrowing):
    if borrowing.returned:
        return False
    borrowing.returned = True
    borrowing.return_date = timezone.localdate()
    borrowing.save(update_fields=['returned', 'return_date'])
    return True


@login_required
@require_POST
def return_book(request, pk):
    borrowing = get_object_or_404(Borrowing, pk=pk, user=request.user)
    if _mark_returned(borrowing):
        messages.success(request, 'تم تسجيل الإرجاع. شكراً لك.')
    return redirect('my_books')


@login_required
def my_books(request):
    loans = Borrowing.objects.filter(user=request.user).select_related('book').order_by('-id')
    return render(request, 'library/my_books.html', {
        'active': [l for l in loans if not l.returned],
        'history': [l for l in loans if l.returned][:20],
        'approved': can_borrow(request.user),
        'max_loans': MAX_ACTIVE_LOANS,
    })


# ---------------------------------------------------------------- إدارة المكتبة (الأمين)
@staff_required
def dashboard(request):
    today = timezone.localdate()
    active = Borrowing.objects.filter(returned=False)
    overdue = active.filter(due_date__lt=today)
    return render(request, 'library/dashboard.html', {
        'titles': Book.objects.count(),
        'copies': Book.objects.aggregate(s=Sum('quantity'))['s'] or 0,
        'on_loan': active.count(),
        'overdue_count': overdue.count(),
        'members': User.objects.filter(is_staff=False).count(),
        'pending_count': User.objects.filter(is_staff=False, profile__approved=False).count(),
        'overdue_loans': overdue.select_related('book', 'user', 'user__profile').order_by('due_date')[:20],
        'recent': Borrowing.objects.select_related('book', 'user').order_by('-id')[:10],
        'pending_members': (User.objects.filter(is_staff=False, profile__approved=False)
                            .select_related('profile').order_by('-date_joined')[:10]),
        'top_books': (Borrowing.objects.values('book__id', 'book__title')
                      .annotate(n=Count('id')).order_by('-n')[:5]),
    })


@staff_required
def loans_manage(request):
    today = timezone.localdate()
    f = request.GET.get('f', 'active')
    q = request.GET.get('q', '').strip()
    base = Borrowing.objects.select_related('book', 'user')
    if q:
        base = base.filter(
            Q(book__search_text__contains=normalize_ar(q)) | Q(user__username__icontains=q)
            | Q(user__first_name__icontains=q))
    counts = {
        'active': base.filter(returned=False).count(),
        'overdue': base.filter(returned=False, due_date__lt=today).count(),
        'returned': base.filter(returned=True).count(),
        'all': base.count(),
    }
    if f not in counts:
        f = 'active'
    qs = {
        'active': base.filter(returned=False).order_by('due_date', '-id'),
        'overdue': base.filter(returned=False, due_date__lt=today).order_by('due_date', '-id'),
        'returned': base.filter(returned=True).order_by('-return_date', '-id'),
        'all': base.order_by('-id'),
    }[f]
    page_obj = Paginator(qs, ROWS_PER_PAGE).get_page(request.GET.get('page'))
    params = request.GET.copy()
    params.pop('page', None)
    return render(request, 'library/loans_manage.html', {
        'page_obj': page_obj, 'f': f, 'q': q, 'counts': counts, 'qs': params.urlencode(),
    })


@staff_required
@require_POST
def admin_return(request, pk):
    borrowing = get_object_or_404(Borrowing.objects.select_related('book', 'user'), pk=pk)
    if _mark_returned(borrowing):
        messages.success(request, f'تم تسجيل إرجاع «{borrowing.book.title}» من {display_name(borrowing.user)}.')
    return redirect(safe_next(request, 'loans_manage'))


@staff_required
@require_POST
def admin_lend(request, pk):
    with transaction.atomic():
        book = get_object_or_404(Book.objects.select_for_update(), pk=pk)
        member_id = request.POST.get('member', '')
        member = User.objects.filter(pk=member_id, is_staff=False, is_active=True).first() \
            if member_id.isdigit() else None
        if member is None:
            messages.error(request, 'اختر عضواً من القائمة.')
            return redirect('book_detail', pk=book.pk)
        try:
            days = max(1, min(60, int(request.POST.get('days', LOAN_DAYS))))
        except ValueError:
            days = LOAN_DAYS
        error = borrow_error(member, book)
        if error:
            messages.error(request, f'تعذّرت الإعارة إلى {display_name(member)}: {error}')
        else:
            Borrowing.objects.create(user=member, book=book, due_date=default_due_date(days))
            messages.success(request, f'تمت إعارة «{book.title}» إلى {display_name(member)}.')
    return redirect('book_detail', pk=book.pk)


@staff_required
def borrowing_delete(request, pk):
    borrowing = get_object_or_404(Borrowing.objects.select_related('book', 'user'), pk=pk)
    if not borrowing.returned:
        messages.error(request, 'لا يمكن حذف سجل لم يُرجع كتابه بعد.')
        return redirect('loans_manage')
    if request.method == 'POST':
        borrowing.delete()
        messages.success(request, 'تم حذف سجل الإعارة.')
        return redirect('loans_manage')
    return render(request, 'library/borrowing_confirm_delete.html', {'borrowing': borrowing})


@staff_required
def members_manage(request):
    today = timezone.localdate()
    f = request.GET.get('f', 'all')
    q = request.GET.get('q', '').strip()
    base = User.objects.filter(is_staff=False)
    if q:
        base = base.filter(Q(username__icontains=q) | Q(first_name__icontains=q)
                           | Q(profile__phone__icontains=q))
    counts = {
        'all': base.count(),
        'pending': base.filter(profile__approved=False).count(),
        'blocked': base.filter(is_active=False).count(),
    }
    if f == 'pending':
        base = base.filter(profile__approved=False)
    elif f == 'blocked':
        base = base.filter(is_active=False)
    else:
        f = 'all'
    members = (base.select_related('profile')
               .annotate(active_loans=Count('borrowing', filter=Q(borrowing__returned=False)),
                         overdue_loans=Count('borrowing', filter=Q(borrowing__returned=False,
                                                                   borrowing__due_date__lt=today)))
               .order_by('first_name', 'username'))
    page_obj = Paginator(members, ROWS_PER_PAGE).get_page(request.GET.get('page'))
    params = request.GET.copy()
    params.pop('page', None)
    return render(request, 'library/members_manage.html', {
        'page_obj': page_obj, 'f': f, 'q': q, 'counts': counts, 'qs': params.urlencode(),
    })


@staff_required
def member_detail(request, pk):
    member = get_object_or_404(User, pk=pk, is_staff=False)
    profile = get_profile(member)
    if request.method == 'POST':
        profile.notes = request.POST.get('notes', '')[:2000]
        profile.save(update_fields=['notes'])
        messages.success(request, 'تم حفظ الملاحظات.')
        return redirect('member_detail', pk=member.pk)
    loans = Borrowing.objects.filter(user=member).select_related('book').order_by('-id')
    return render(request, 'library/member_detail.html', {
        'member': member, 'profile': profile,
        'active': [l for l in loans if not l.returned],
        'history': [l for l in loans if l.returned][:30],
    })


@staff_required
@require_POST
def member_approve(request, pk):
    member = get_object_or_404(User, pk=pk, is_staff=False)
    profile = get_profile(member)
    profile.approved = True
    profile.save(update_fields=['approved'])
    messages.success(request, f'تمت الموافقة على عضوية {display_name(member)}.')
    return redirect(safe_next(request, 'members_manage'))


@staff_required
@require_POST
def member_toggle(request, pk):
    member = get_object_or_404(User, pk=pk, is_staff=False)
    member.is_active = not member.is_active
    member.save(update_fields=['is_active'])
    messages.success(request, ('تم تفعيل حساب ' if member.is_active else 'تم إيقاف حساب ') + display_name(member))
    return redirect(safe_next(request, 'members_manage'))
