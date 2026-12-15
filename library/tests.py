import json
import tempfile
from datetime import timedelta
from pathlib import Path

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import MAX_ACTIVE_LOANS, Book, Borrowing, Profile
from .text import normalize_ar


def make_user(username, approved=True, staff=False):
    user = User.objects.create_user(username, password='pass12345', first_name=username, is_staff=staff)
    Profile.objects.create(user=user, approved=approved or staff, phone='0900000000')
    return user


class CatalogTests(TestCase):
    def setUp(self):
        self.book = Book.objects.create(number=1, title='الإنسان بين المادية والإسلام', author='محمد قطب', publisher='دار الشروق')
        Book.objects.create(number=2, title='رياض الصالحين', author='النووي')

    def test_normalize(self):
        self.assertEqual(normalize_ar('الإنسان'), normalize_ar('الانسان'))
        self.assertEqual(normalize_ar('مَدرسة'), normalize_ar('مدرسه'))

    def test_catalog_is_public(self):
        response = self.client.get(reverse('book_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'رياض الصالحين')

    def test_search_ignores_hamza_and_matches_number(self):
        response = self.client.get(reverse('book_list'), {'q': 'الانسان'})
        self.assertContains(response, 'المادية')
        self.assertNotContains(response, 'رياض الصالحين')
        response = self.client.get(reverse('book_list'), {'q': '2'})
        self.assertContains(response, 'رياض الصالحين')

    def test_only_available_filter(self):
        member = make_user('ali')
        Borrowing.objects.create(user=member, book=self.book)
        response = self.client.get(reverse('book_list'), {'available': '1'})
        self.assertNotContains(response, 'المادية')
        self.assertContains(response, 'رياض الصالحين')

    def test_detail_hides_borrower_from_public(self):
        member = make_user('zxqmember')
        Borrowing.objects.create(user=member, book=self.book, due_date=timezone.localdate())
        response = self.client.get(reverse('book_detail', args=[self.book.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'zxqmember')


class BorrowTests(TestCase):
    def setUp(self):
        self.member = make_user('ali')
        self.other = make_user('omar')
        self.pending = make_user('newbie', approved=False)
        self.book = Book.objects.create(number=1, title='كتاب أول', quantity=1)

    def borrow(self, user, book):
        self.client.force_login(user)
        return self.client.post(reverse('borrow_book', args=[book.pk]))

    def test_login_required(self):
        response = self.client.post(reverse('borrow_book', args=[self.book.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response['Location'])
        self.assertEqual(Borrowing.objects.count(), 0)

    def test_get_is_not_allowed(self):
        self.client.force_login(self.member)
        response = self.client.get(reverse('borrow_book', args=[self.book.pk]))
        self.assertEqual(response.status_code, 405)

    def test_pending_member_cannot_borrow(self):
        self.borrow(self.pending, self.book)
        self.assertEqual(Borrowing.objects.count(), 0)

    def test_borrow_sets_due_date_and_availability(self):
        self.borrow(self.member, self.book)
        loan = Borrowing.objects.get()
        self.assertEqual(loan.user, self.member)
        self.assertEqual(loan.due_date, timezone.localdate() + timedelta(days=14))
        self.assertFalse(Book.objects.get(pk=self.book.pk).is_available)

    def test_second_member_cannot_borrow_last_copy(self):
        self.borrow(self.member, self.book)
        self.borrow(self.other, self.book)
        self.assertEqual(Borrowing.objects.count(), 1)

    def test_same_member_cannot_borrow_twice(self):
        book = Book.objects.create(number=2, title='كتاب ثان', quantity=3)
        self.borrow(self.member, book)
        self.borrow(self.member, book)
        self.assertEqual(Borrowing.objects.filter(book=book).count(), 1)

    def test_loan_limit(self):
        for i in range(MAX_ACTIVE_LOANS + 1):
            self.borrow(self.member, Book.objects.create(number=10 + i, title=f'كتاب {i}', quantity=2))
        self.assertEqual(Borrowing.objects.filter(user=self.member).count(), MAX_ACTIVE_LOANS)

    def test_disabled_book_cannot_be_borrowed(self):
        self.book.available = False
        self.book.save()
        self.borrow(self.member, self.book)
        self.assertEqual(Borrowing.objects.count(), 0)

    def test_return_frees_the_copy(self):
        self.borrow(self.member, self.book)
        loan = Borrowing.objects.get()
        response = self.client.post(reverse('return_book', args=[loan.pk]))
        self.assertEqual(response.status_code, 302)
        loan.refresh_from_db()
        self.assertTrue(loan.returned)
        self.assertEqual(loan.return_date, timezone.localdate())
        self.assertTrue(Book.objects.get(pk=self.book.pk).is_available)

    def test_member_cannot_return_someone_elses_loan(self):
        self.borrow(self.member, self.book)
        loan = Borrowing.objects.get()
        self.client.force_login(self.other)
        response = self.client.post(reverse('return_book', args=[loan.pk]))
        self.assertEqual(response.status_code, 404)
        loan.refresh_from_db()
        self.assertFalse(loan.returned)

    def test_my_books_page(self):
        self.borrow(self.member, self.book)
        response = self.client.get(reverse('my_books'))
        self.assertContains(response, 'كتاب أول')


class StaffTests(TestCase):
    def setUp(self):
        self.staff = make_user('admin1', staff=True)
        self.member = make_user('zxqmember')
        self.pending = make_user('newbie', approved=False)
        self.book = Book.objects.create(number=1, title='كتاب أول', quantity=1)
        self.admin_urls = [reverse('dashboard'), reverse('loans_manage'), reverse('members_manage'),
                           reverse('member_detail', args=[self.member.pk]), reverse('book_add')]

    def test_admin_pages_require_login(self):
        for url in self.admin_urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertIn('/login/', response['Location'])

    def test_members_are_forbidden(self):
        self.client.force_login(self.member)
        for url in self.admin_urls:
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_staff_can_open_admin_pages(self):
        self.client.force_login(self.staff)
        for url in self.admin_urls:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_staff_lends_and_returns(self):
        self.client.force_login(self.staff)
        self.client.post(reverse('admin_lend', args=[self.book.pk]), {'member': self.member.pk, 'days': 7})
        loan = Borrowing.objects.get()
        self.assertEqual(loan.user, self.member)
        self.assertEqual(loan.due_date, timezone.localdate() + timedelta(days=7))
        response = self.client.get(reverse('book_detail', args=[self.book.pk]))
        self.assertContains(response, 'zxqmember')
        self.client.post(reverse('admin_return', args=[loan.pk]))
        loan.refresh_from_db()
        self.assertTrue(loan.returned)

    def test_staff_cannot_lend_to_pending_member(self):
        self.client.force_login(self.staff)
        self.client.post(reverse('admin_lend', args=[self.book.pk]), {'member': self.pending.pk})
        self.assertEqual(Borrowing.objects.count(), 0)

    def test_approve_member(self):
        self.client.force_login(self.staff)
        self.client.post(reverse('member_approve', args=[self.pending.pk]))
        self.assertTrue(Profile.objects.get(user=self.pending).approved)

    def test_toggle_member_blocks_login(self):
        self.client.force_login(self.staff)
        self.client.post(reverse('member_toggle', args=[self.member.pk]))
        self.member.refresh_from_db()
        self.assertFalse(self.member.is_active)

    def test_overdue_is_reported(self):
        Borrowing.objects.create(user=self.member, book=self.book, due_date=timezone.localdate() - timedelta(days=3))
        self.client.force_login(self.staff)
        response = self.client.get(reverse('loans_manage'), {'f': 'overdue'})
        self.assertContains(response, 'كتاب أول')
        self.assertContains(response, 'متأخر 3 يوم')

    def test_cannot_delete_book_with_active_loan(self):
        Borrowing.objects.create(user=self.member, book=self.book, due_date=timezone.localdate())
        self.client.force_login(self.staff)
        self.client.post(reverse('book_delete', args=[self.book.pk]))
        self.assertTrue(Book.objects.filter(pk=self.book.pk).exists())

    def test_staff_adds_book_without_isbn_twice(self):
        self.client.force_login(self.staff)
        for number, title in ((5, 'أ'), (6, 'ب')):
            response = self.client.post(reverse('book_add'), {
                'number': number, 'title': title, 'author': '', 'publisher': '', 'isbn': '',
                'quantity': 1, 'available': 'on'})
            self.assertEqual(response.status_code, 302)
        self.assertEqual(Book.objects.filter(isbn__isnull=True).count(), 3)  # مع كتاب setUp


class RegistrationTests(TestCase):
    def test_register_creates_pending_member(self):
        response = self.client.post(reverse('register'), {
            'username': 'newuser', 'first_name': 'عبد الله', 'phone': '0933111222',
            'password1': 'Str0ng-pass-77', 'password2': 'Str0ng-pass-77'})
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(username='newuser')
        self.assertFalse(user.is_staff)
        self.assertFalse(user.profile.approved)
        self.assertEqual(user.profile.phone, '0933111222')


class ImportTests(TestCase):
    def test_import_is_idempotent_and_keeps_copies(self):
        rows = {'books': [{'n': 1, 't': 'أول', 'a': 'مؤلف', 'p': 'دار'}, {'n': None, 't': 'بلا رقم', 'a': '', 'p': ''}]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'books.json'
            path.write_text(json.dumps(rows, ensure_ascii=False), encoding='utf8')
            call_command('import_books', str(path), verbosity=0)
            Book.objects.filter(number=1).update(quantity=4)
            call_command('import_books', str(path), verbosity=0)
        self.assertEqual(Book.objects.count(), 2)
        self.assertEqual(Book.objects.get(number=1).quantity, 4)

    def test_bundled_data_imports(self):
        call_command('import_books', verbosity=0)
        self.assertGreaterEqual(Book.objects.count(), 700)
