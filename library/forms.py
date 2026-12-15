from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Book, Profile


class BookForm(forms.ModelForm):
    class Meta:
        model = Book
        fields = ['number', 'title', 'author', 'publisher', 'isbn', 'quantity', 'available']
        labels = {
            'number': 'رقم الكتاب',
            'title': 'عنوان الكتاب',
            'author': 'المؤلف',
            'publisher': 'دار النشر',
            'isbn': 'ISBN (اختياري)',
            'quantity': 'عدد النسخ',
            'available': 'مسموح بإعارته',
        }
        widgets = {
            'number': forms.NumberInput(attrs={'class': 'form-control'}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'عنوان الكتاب'}),
            'author': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'اسم المؤلف'}),
            'publisher': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'دار النشر'}),
            'isbn': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'اختياري'}),
            'quantity': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'available': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def clean_quantity(self):
        quantity = self.cleaned_data['quantity']
        if quantity < 1:
            raise forms.ValidationError('عدد النسخ يجب أن يكون 1 على الأقل.')
        if self.instance.pk and quantity < self.instance.loaned:
            raise forms.ValidationError(
                f'عدد النسخ أقل من النسخ المُعارة حالياً ({self.instance.loaned}).')
        return quantity


class RegisterForm(UserCreationForm):
    first_name = forms.CharField(label='الاسم الكامل', max_length=60)
    phone = forms.CharField(label='رقم الهاتف', max_length=24)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'first_name')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'
        self.fields['phone'].widget.attrs.update({'dir': 'ltr', 'inputmode': 'tel'})
        self.fields['username'].widget.attrs.update({'dir': 'ltr', 'autocapitalize': 'none'})

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            Profile.objects.update_or_create(
                user=user, defaults={'phone': self.cleaned_data['phone'], 'approved': False})
        return user
