from django import forms

from .models import Department, FeedbackMessage, NewsCategory, Program


class SearchForm(forms.Form):
    q = forms.CharField(
        label='Поисковый запрос',
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={'type': 'search'}),
    )


class ProgramFilterForm(SearchForm):
    q = forms.CharField(
        label='Код, название или профиль', max_length=200, required=False,
        widget=forms.TextInput(attrs={'type': 'search'}),
    )
    level = forms.ChoiceField(
        label='Уровень образования',
        choices=[('', 'Все уровни'), *Program.EducationLevel.choices],
        required=False,
    )
    department = forms.ModelChoiceField(
        label='Кафедра',
        queryset=Department.objects.filter(is_published=True),
        empty_label='Все кафедры',
        required=False,
    )


class NewsFilterForm(SearchForm):
    category = forms.ModelChoiceField(
        label='Категория',
        queryset=NewsCategory.objects.none(),
        empty_label='Все категории',
        required=False,
    )
    year = forms.TypedChoiceField(label='Год', coerce=int, empty_value=None, required=False)
    sort = forms.ChoiceField(
        label='Сортировка',
        choices=(('', 'Сначала новые'), ('oldest', 'Сначала старые')),
        required=False,
    )

    def __init__(self, *args, published_posts, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['q'].label = 'Поиск по новостям'
        self.fields['category'].queryset = NewsCategory.objects.filter(
            news_posts__in=published_posts,
        ).distinct()
        years = published_posts.dates('published_at', 'year', order='DESC')
        self.fields['year'].choices = [('', 'Все годы'), *((date.year, date.year) for date in years)]


class FeedbackForm(forms.ModelForm):
    class Meta:
        model = FeedbackMessage
        fields = ('name', 'email', 'subject', 'message')
        widgets = {
            'name': forms.TextInput(attrs={'autocomplete': 'name'}),
            'email': forms.EmailInput(attrs={'autocomplete': 'email'}),
            'message': forms.Textarea(attrs={'rows': 6}),
        }
