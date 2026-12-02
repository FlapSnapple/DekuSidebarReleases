# DekuSidebarReleases

## Bot utility for /r/NintendoSwitch

### Setup

Install dependencies for both scripts in one step:

```
pip install -r requirements.txt
```

`requirements.txt` is the single source of truth for dependencies — the GitHub Actions workflows install from it too, so local and CI environments stay in sync. Both scripts read their secrets/config from `config.py` (gitignored). Copy `config_base.py` to `config.py` and fill in the credentials, or let the workflows generate it from repository secrets.

### config_base.py

* Main config file that defines:
    * Target subreddit
    * Headings
    * Number of games to display
    * Minimum MSRP
    * Special character replacements
    * Excluded terms in game titles
    * Excluded publishers
    * Excluded developers
    * Always allowed publishers
    * Always allowed developers
    * Footers
    * DekuDeals settings
    * Bot authentication

### fetch-format-update.py

#### Fetch

* Queries an API endpoint provided by Deku Deals to get all of the upcoming releases for the Nintendo Switch.
* Loops as many times as needed to fetch all of the results.

#### Format (and Clean)

* Sorts upcoming game list first by date, then by name.
* If there are any games published by Nintendo, wrap the name in asterisks so they appear bold / markdown.
* Remove any games that match removal criteria such as a minimum MSRP, excluded keywords in titles, excluded publishers, and excluded developers (this helps remove "shovelware" and other low effort entries).
* Formats upcoming game list for use in the subreddit's sidebar (turning it into a markdown table and doing any special character replacements).

#### Update

* New Reddit: Identifies the "Upcoming Releases" widget and pushes up the latest upcoming releases.
* Old Reddit: Identifies the "Upcoming Releases" block in config/sidebar of the wiki and pushes up the latest upcoming releases.

### update-amas.py

#### Fetch

* Queries a public Google Calendar (via the Calendar API and an API key) for scheduled AMAs.
* Skips all-day/malformed events and any AMA whose end date has already passed.

#### Format

* Converts each event's start time into ET / PT / GMT.
* If an AMA is currently live (matched against the subreddit's 2nd sticky), links its title to the live thread.
* Falls back to a placeholder row when no AMAs are scheduled.

#### Update

* Old Reddit: Identifies the "#AMA Calendar" block in config/sidebar of the wiki and pushes up the latest AMA schedule. Only writes if the content actually changed.

### daily.yml

* GitHub Action that pulls in relevant secrets, then runs `fetch-format-update.py` (upcoming releases) on a daily basis.

### amas.yml

* GitHub Action that pulls in relevant secrets, then runs `update-amas.py` (AMA calendar) on a daily basis. Scheduled an hour ahead of `daily.yml` so the two writes to the same wiki page don't overlap.
