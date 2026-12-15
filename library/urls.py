from django.urls import path
from . import views, pwa

urlpatterns = [
    # الفهرس (عام)
    path('', views.book_list, name='book_list'),
    path('search/', views.book_search, name='book_search'),
    path('book/<int:pk>/', views.book_detail, name='book_detail'),

    # الحسابات
    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),
    path('register/', views.user_register, name='register'),

    # العضو
    path('book/<int:pk>/borrow/', views.borrow_book, name='borrow_book'),
    path('borrowing/<int:pk>/return/', views.return_book, name='return_book'),
    path('my-books/', views.my_books, name='my_books'),

    # الأمين
    path('book/add/', views.book_add, name='book_add'),
    path('book/<int:pk>/edit/', views.book_edit, name='book_edit'),
    path('book/<int:pk>/delete/', views.book_delete, name='book_delete'),
    path('book/<int:pk>/lend/', views.admin_lend, name='admin_lend'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('manage/loans/', views.loans_manage, name='loans_manage'),
    path('manage/loans/<int:pk>/return/', views.admin_return, name='admin_return'),
    path('manage/members/', views.members_manage, name='members_manage'),
    path('manage/members/<int:pk>/', views.member_detail, name='member_detail'),
    path('manage/members/<int:pk>/approve/', views.member_approve, name='member_approve'),
    path('manage/members/<int:pk>/toggle/', views.member_toggle, name='member_toggle'),
    path('borrowing/<int:pk>/delete/', views.borrowing_delete, name='borrowing_delete'),

    # PWA
    path('manifest.json', pwa.manifest, name='manifest'),
    path('sw.js', pwa.service_worker, name='service_worker'),
    path('offline/', pwa.offline, name='offline'),
]
