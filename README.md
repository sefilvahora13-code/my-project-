# Pulse — News Aggregator

A student-friendly Python web application that collects headlines from RSS/Atom feeds, categorizes them, removes duplicates, stores them in SQLite, and displays them in a Flask dashboard.

## Features
- Read RSS and Atom feeds using `feedparser`
- Fetch feeds with `requests` and a timeout
- Clean feed summaries with `BeautifulSoup4`
- Categorize stories using editable keyword rules
- Avoid duplicate articles using the article URL as a unique key
- Store articles, sources, fetch status and last-updated timestamps in SQLite
- Search headlines and filter by category
- Add and remove RSS sources from the dashboard
- Handle unavailable sources individually without stopping the whole refresh

## Requirements
- Python 3.9 or newer
- Internet connection for RSS feed collection

## Installation

### Windows
1. Extract the ZIP file.
2. Open Command Prompt in the extracted `news_aggregator_project` folder.
3. Create a virtual environment:

   ```bash
   py -m venv venv
   venv\\Scripts\\activate
   ```

4. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

5. Start the application:

   ```bash
   python app.py
   ```

6. Open `http://127.0.0.1:5000` in your browser.
7. Click **Refresh feeds** to collect headlines.

### macOS / Linux
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```

## Project structure

```text
news_aggregator_project/
├── app.py
├── requirements.txt
├── README.md
├── templates/
│   └── index.html
└── static/
    └── style.css
```

The SQLite database (`news.db`) is created automatically the first time the application runs.

## How it works
1. The app loads the configured source list from SQLite.
2. When the user refreshes, it requests each feed with a timeout.
3. Feedparser reads RSS/Atom entries.
4. BeautifulSoup removes HTML markup from titles and summaries.
5. A keyword classifier assigns a category.
6. SQLite inserts each article. The unique URL prevents duplicate records.
7. The dashboard displays stored articles and source status.

## Customization
- Edit `DEFAULT_FEEDS` in `app.py` to change the starter feeds.
- Edit `KEYWORDS` to change category detection.
- Add other publicly accessible RSS/Atom URLs through the dashboard.

## Important notes
- This project is an educational RSS aggregator, not a full-text news scraper.
- It stores headline metadata and a short feed-provided summary, then links to the original publisher.
- Respect publisher terms, robots.txt where applicable, rate limits, and feed usage policies. Do not bypass access controls or scrape restricted pages.
- A source may be temporarily unavailable or change its feed format. The dashboard records failures so one broken feed does not stop other sources.
- For a public deployment, set a strong `app.secret_key`, disable Flask debug mode, and use a production WSGI server.

## Suggested demonstration
1. Start the app and show the dashboard.
2. Click **Refresh feeds**.
3. Filter by Technology or Business.
4. Search for a keyword.
5. Add an RSS feed.
6. Show a source failure status (if a feed is unavailable).
7. Open an article using **Read original story**.
8. Explain how SQLite prevents duplicate URLs.
