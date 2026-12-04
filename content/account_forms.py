from django import forms

from .models import AdmissionPlan, FacultyProject, ProjectApplication, SiteSuggestion, UpdateTopic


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
