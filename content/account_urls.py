from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import account_views as views


urlpatterns = [
    path('account/', views.account, name='account'),
    path('account/login/', auth_views.LoginView.as_view(
        template_name='account/auth.html', redirect_authenticated_user=True, extra_context={'title': 'Вход'},
    ), name='account-login'),
    path('account/logout/', auth_views.LogoutView.as_view(next_page=reverse_lazy('home')), name='account-logout'),
    path('account/register/', views.register, name='account-register'),
    path('account/plan/', views.admission_plan, name='admission-plan'),
    path('account/plan/programs/<int:pk>/', views.favorite_program, name='favorite-program'),
    path('account/subscriptions/', views.subscriptions, name='subscriptions'),
    path('account/suggestions/', views.suggestions, name='suggestions'),
    path('projects/', views.projects, name='faculty-projects'),
    path('projects/new/', views.new_project, name='new-faculty-project'),
    path('projects/<int:pk>/', views.project_detail, name='faculty-project'),
    path('projects/<int:pk>/apply/', views.apply_project, name='apply-faculty-project'),
    path('projects/<int:pk>/close/', views.close_project, name='close-faculty-project'),
    path('projects/applications/<int:pk>/reply/', views.reply_project, name='reply-faculty-project'),
]
