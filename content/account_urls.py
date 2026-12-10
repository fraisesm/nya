from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import account_views as views
from . import event_views, mail_views, quiz
from .account_forms import AccountLoginForm, AccountPasswordResetForm


urlpatterns = [
    path('account/', views.account, name='account'),
    path('account/login/', auth_views.LoginView.as_view(
        template_name='account/auth.html', authentication_form=AccountLoginForm,
        redirect_authenticated_user=True, extra_context={'title': 'Вход в кабинет'},
    ), name='account-login'),
    path('account/logout/', auth_views.LogoutView.as_view(next_page=reverse_lazy('home')), name='account-logout'),
    path('account/register/', views.register, name='account-register'),
    path('account/profile/', views.profile, name='account-profile'),
    path('account/password/reset/', auth_views.PasswordResetView.as_view(
        form_class=AccountPasswordResetForm, template_name='account/auth.html',
        email_template_name='account/password_email.txt', subject_template_name='account/password_subject.txt',
        extra_context={'title': 'Восстановление пароля', 'reset_mode': 'request'},
    ), name='password_reset'),
    path('account/password/sent/', auth_views.PasswordResetDoneView.as_view(
        template_name='account/auth.html', extra_context={'title': 'Проверь почту', 'reset_mode': 'sent'},
    ), name='password_reset_done'),
    path('account/password/set/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='account/auth.html', extra_context={'title': 'Новый пароль', 'reset_mode': 'set'},
    ), name='password_reset_confirm'),
    path('account/password/updated/', auth_views.PasswordResetCompleteView.as_view(
        template_name='account/auth.html', extra_context={'title': 'Пароль обновлён', 'reset_mode': 'updated'},
    ), name='password_reset_complete'),
    path('account/plan/', views.admission_plan, name='admission-plan'),
    path('account/plan/programs/<int:pk>/', views.favorite_program, name='favorite-program'),
    path('account/subscriptions/', views.subscriptions, name='subscriptions'),
    path('account/subscriptions/email/', mail_views.mail_preferences, name='applicant-mail-preferences'),
    path('account/subscriptions/confirm/<str:token>/', mail_views.mail_token, {'action': 'confirm'}, name='applicant-mail-confirm'),
    path('account/subscriptions/unsubscribe/<str:token>/', mail_views.mail_token, {'action': 'unsubscribe'}, name='applicant-mail-unsubscribe'),
    path('account/events/', event_views.watched_events, name='watched-events'),
    path('events/<int:pk>/watch/', event_views.watch_event, name='watch-event'),
    path('account/quiz/', quiz.quiz, name='faculty-quiz'),
    path('account/quiz/<int:pk>/', quiz.quiz_attempt, name='faculty-quiz-attempt'),
    path('account/suggestions/', views.suggestions, name='suggestions'),
    path('projects/', views.projects, name='faculty-projects'),
    path('projects/new/', views.new_project, name='new-faculty-project'),
    path('projects/<int:pk>/', views.project_detail, name='faculty-project'),
    path('projects/<int:pk>/apply/', views.apply_project, name='apply-faculty-project'),
    path('projects/<int:pk>/close/', views.close_project, name='close-faculty-project'),
    path('projects/applications/<int:pk>/reply/', views.reply_project, name='reply-faculty-project'),
]
