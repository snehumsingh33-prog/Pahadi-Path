# PahadiPath

A desktop trail explorer and directory manager for Uttarakhand, built with Python
Tkinter and SQLite. No browser, web server, HTML, or CSS is needed.

## Run

Requires Python 3.10 or newer with Tkinter available.

```sh
python -m pip install -r requirements.txt
python app.py
```

Trail records and saved trails are stored locally in `pahadipath.db`. On first
launch, the database is initialized from starter data in `database.py`. Use
**Manage trails** to add, edit, or delete entries, or restore the starter trail
list.

Pillow is used to preview trail photos. Image URLs are fetched in the background;
the rest of the app works without a network connection.

Trail information is indicative, not a live route or safety report. Check
current access, weather, permits, and conditions with local guides and official
sources before travelling.

## Test

```sh
python -m unittest discover -v
```
