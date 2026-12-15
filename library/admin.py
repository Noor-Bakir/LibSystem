from django.contrib import admin

from .models import Book, Borrowing, Profile


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ('number', 'title', 'author', 'publisher', 'quantity', 'available')
    search_fields = ('title', 'author', 'publisher', 'number')
    list_filter = ('available',)


@admin.register(Borrowing)
class BorrowingAdmin(admin.ModelAdmin):
    list_display = ('book', 'user', 'borrow_date', 'due_date', 'returned')
    list_filter = ('returned',)
    search_fields = ('book__title', 'user__username', 'user__first_name')


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'phone', 'approved')
    list_filter = ('approved',)
    search_fields = ('user__username', 'user__first_name', 'phone')
