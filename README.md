# Сайт КТиИБ РГЭУ (РИНХ)

Курсовой проект по веб-технологиям. На сайте есть каталог программ, новости, афиша, документы и кабинет студента или абитуриента. Сайт работает на Django, React и SQLite.

[Открыть сайт](https://fraisesm.ru/)

## Запуск на Windows

Нужны Python 3.10+ и Node.js с npm. Из папки проекта в PowerShell выполни команды ниже.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py load_faculty_materials --links-only
.\.venv\Scripts\python.exe manage.py load_event_partner_logos
npm.cmd ci
npm.cmd run build
.\run_local.ps1
```

После запуска сайт доступен на [127.0.0.1:8000](http://127.0.0.1:8000/). Новости обновляются из [канала ректора](https://t.me/rsue_rector).

## Админка

Создай администратора командой `manage.py createsuperuser` и открой `/admin/`. Здесь можно править материалы, выдавать редакторские права и смотреть, какие вопросы помощник оставил без ответа.

Проверки запускаются командой `manage.py test`.
