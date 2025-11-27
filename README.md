# Smart Waste Pickup - Local Django Project

This project is a simple Smart Waste Pickup system built with Django, MySQL, and Leaflet for map visualization.

Prerequisites (Windows):
- Python 3.10+ installed
- MySQL server installed and running
- Visual Studio Code
- Optional: virtualenv

Setup steps:

1. Open PowerShell and create a virtual environment (recommended):

   python -m venv .venv
   .\.venv\Scripts\Activate.ps1

2. Install dependencies:

   pip install -r requirements.txt

   Note: On Windows you may prefer to use PyMySQL (included). If `mysqlclient` installation fails, you can remove it and rely on PyMySQL by ensuring `pymysql.install_as_MySQLdb()` is present in `smartwaste/__init__.py` (it is).

3. Create the MySQL database and user (in MySQL shell or Workbench):

   CREATE DATABASE smartwaste_db CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;
   -- optionally create a dedicated user and grant privileges

4. Update database credentials in `smartwaste/settings.py` (NAME, USER, PASSWORD, HOST, PORT).

5. Run migrations and create a superuser:

   python manage.py makemigrations
   python manage.py migrate
   python manage.py createsuperuser

6. Run the development server:

   python manage.py runserver

7. Open http://127.0.0.1:8000 in your browser.

Notes:
- By default the site redirects to login. Register a user and select role (citizen, driver, admin). Admin users can also be promoted via the Django admin site.
- Leaflet is used for map display; no API key is required.
# chatgpt-prop
