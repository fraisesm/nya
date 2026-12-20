from uuid import uuid4

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, PasswordResetForm, UserCreationForm
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.db import transaction

from .models import AccountProfile, AdmissionPlan, FacultyProject, ProjectApplication, SiteSuggestion, UpdateTopic


User = get_user_model()
PUBLIC_ROLE_CHOICES = [
    ('', 'Выбери'), (AccountProfile.Role.APPLICANT, AccountProfile.Role.APPLICANT.label),
    (AccountProfile.Role.STUDENT, AccountProfile.Role.STUDENT.label),
]


class ProfileFields(forms.Form):
    last_name = forms.CharField(label='Фамилия', max_length=150, widget=forms.TextInput(attrs={'autocomplete': 'family-name'}))
    first_name = forms.CharField(label='Имя', max_length=150, widget=forms.TextInput(attrs={'autocomplete': 'given-name'}))
    patronymic = forms.CharField(label='Отчество', max_length=150, required=False,
                                 widget=forms.TextInput(attrs={'autocomplete': 'additional-name'}))
    email = forms.EmailField(label='Электронная почта', max_length=254, widget=forms.EmailInput(attrs={'autocomplete': 'email'}))
    role = forms.ChoiceField(label='Кто вы', choices=PUBLIC_ROLE_CHOICES)

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_email(self):
        email = self.cleaned_data['email'].casefold()
        profiles = AccountProfile.objects.filter(email=email)
        users = User.objects.filter(email__iexact=email)
        if self.user:
            profiles = profiles.exclude(user=self.user)
            users = users.exclude(pk=self.user.pk)
        if profiles.exists() or users.exists():
            raise forms.ValidationError('Эта почта уже используется. Войди или восстанови пароль.')
        return email

    def clean(self):
        cleaned = super().clean()
        for field in ('last_name', 'first_name', 'patronymic'):
            value = cleaned.get(field, '')
            if value and (not any(char.isalpha() for char in value) or any(char.isdigit() for char in value)):
                self.add_error(field, 'В этом поле укажи имя буквами, как в документах.')
            elif value:
                cleaned[field] = ' '.join(value.split())
        return cleaned

    def save_profile(self, user):
        profile = AccountProfile.objects.select_for_update().filter(user=user).first() or AccountProfile(user=user)
        email = self.cleaned_data['email']
        role = self.cleaned_data['role']
        if profile.email != email or role != AccountProfile.Role.APPLICANT:
            profile.newsletter_key = uuid4()
            profile.newsletter_requested_at = None
            profile.newsletter_confirmed_at = None
        profile.email = email
        profile.role = role
        profile.patronymic = self.cleaned_data['patronymic']
        profile.save()
        return profile


class RegistrationForm(ProfileFields, UserCreationForm):
    username = forms.CharField(
        label='Логин', max_length=150, validators=[UnicodeUsernameValidator()],
        widget=forms.TextInput(attrs={'autocomplete': 'username', 'autocapitalize': 'none'}),
        help_text='Буквы, цифры и символы . + - _',
    )
    field_order = ['last_name', 'first_name', 'patronymic', 'role', 'email', 'username', 'password1', 'password2']

    class Meta(UserCreationForm.Meta):
        fields = ('username', 'first_name', 'last_name', 'email')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['password2'].label = 'Повтори пароль'

    def clean_username(self):
        value = super().clean_username()
        if '@' in value:
            raise forms.ValidationError('Введи логин без символа @.')
        return value

    @transaction.atomic
    def save(self):
        user = super().save()
        self.save_profile(user)
        return user


class ProfileForm(ProfileFields):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.initial.get('role') == AccountProfile.Role.OTHER:
            self.fields['role'].choices = [*PUBLIC_ROLE_CHOICES, (AccountProfile.Role.OTHER, AccountProfile.Role.OTHER.label)]

    @transaction.atomic
    def save(self):
        user = User.objects.select_for_update().get(pk=self.user.pk)
        for field in ('first_name', 'last_name', 'email'):
            setattr(user, field, self.cleaned_data[field])
        user.save(update_fields=('first_name', 'last_name', 'email'))
        return self.save_profile(user)


class AccountLoginForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].label = 'Логин или электронная почта'

    def clean(self):
        identifier = self.cleaned_data.get('username', '')
        if '@' in identifier and not User.objects.filter(username=identifier).exists():
            matches = list(User.objects.filter(email__iexact=identifier).values_list('username', flat=True)[:2])
            if len(matches) == 1:
                self.cleaned_data['username'] = matches[0]
        return super().clean()


class AccountPasswordResetForm(PasswordResetForm):
    def get_users(self, email):
        users = list(super().get_users(email))
        return users if len(users) == 1 else ()


class ProjectForm(forms.ModelForm):
    class Meta:
        model = FacultyProject
        fields = ('title', 'kind', 'description', 'looking_for')
        widgets = {'description': forms.Textarea(attrs={'rows': 5})}


class ApplicationForm(forms.ModelForm):
    class Meta:
        model = ProjectApplication
        fields = ('message',)
        widgets = {'message': forms.Textarea(attrs={'rows': 4})}


class ApplicationReplyForm(forms.ModelForm):
    response = forms.CharField(label='Ответ участнику', max_length=2000, widget=forms.Textarea(attrs={'rows': 3}))

    class Meta:
        model = ProjectApplication
        fields = ('response',)


class PlanForm(forms.Form):
    completed = forms.MultipleChoiceField(
        label='Шаги', choices=AdmissionPlan.Step.choices, widget=forms.CheckboxSelectMultiple, required=False,
    )
    questions = forms.CharField(
        label='Вопросы к приёмной комиссии', max_length=4000, widget=forms.Textarea(attrs={'rows': 4}), required=False,
    )


class SubscriptionsForm(forms.Form):
    topics = forms.MultipleChoiceField(
        label='Темы', choices=UpdateTopic.choices, widget=forms.CheckboxSelectMultiple, required=False,
    )


class SuggestionForm(forms.ModelForm):
    class Meta:
        model = SiteSuggestion
        fields = ('title', 'page', 'description')
        widgets = {'description': forms.Textarea(attrs={'rows': 5})}
