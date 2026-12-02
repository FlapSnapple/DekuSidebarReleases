import os
import json
import requests  # pip3 install requests
import praw      # pip3 install praw
from datetime import datetime

from config import (
    cache_dir,
    deku_api_endpoint,
    deku_api_key,
    deku_results_per_page,
    minimum_msrp,
    title_exclusions,
    title_replacements,
    publisher_denylist,
    publisher_allowlist,
    developer_denylist,
    developer_allowlist,
    subreddit,
    new_reddit_widget_name,
    old_reddit_section_heading,
    release_table_header,
    release_table_alignment,
    games_to_display,
    release_table_footer_nintendo,
    release_table_footer_dekudeals,
    client_id,
    client_secret,
    user_agent,
    username,
    password,
)

date_str = datetime.now().strftime('%Y-%m-%d')
directory = cache_dir
os.makedirs(directory, exist_ok=True)

raw_filenames = {
    "switch":   f'{directory}/{date_str}_ns1_raw.json',
    "switch_2": f'{directory}/{date_str}_ns2_raw.json',
}
cleaned_filename = f'{directory}/{date_str}_combined_cleaned.txt'

# ── Step 1: Fetch ────────────────────────────────────────────────────────────

api_endpoints = {
    "switch":   f'{deku_api_endpoint}games?filter=upcoming-releases&api_key={deku_api_key}',
    "switch_2": f'{deku_api_endpoint}games?filter=upcoming-releases&platform=switch_2&api_key={deku_api_key}',
}

combined_raw_data = []

for platform, api_url in api_endpoints.items():
    raw_filename = raw_filenames[platform]

    if os.path.exists(raw_filename):
        print(f'Notice: {raw_filename} already exists, skipping API request for {platform}.')
        with open(raw_filename, 'r') as f:
            combined_raw_data.extend(json.load(f))
    else:
        offset = 0
        data_array = []
        while True:
            response = requests.get(f'{api_url}&offset={offset}')
            if response.status_code == 200:
                data = response.json()
                data_array.extend(data['games'])
                offset += deku_results_per_page
                if offset >= data['total']:
                    break
            else:
                print(f'Error: Failed to retrieve data from Deku Deals API for {platform}')
                break
        with open(raw_filename, 'w') as f:
            json.dump(data_array, f)
        print(f'Success: Wrote {len(data_array)} games to {raw_filename}')
        combined_raw_data.extend(data_array)

# ── Step 2: Format ───────────────────────────────────────────────────────────

combined_raw_data.sort(key=lambda x: (x['release_date'], x['name']))

cleaned_data = []
unique_entries = set()
excluded_games = []

for game in combined_raw_data:
    name = game['name']

    for old_char, new_char in title_replacements.items():
        name = name.replace(old_char, new_char)

    publishers = game.get('publishers', [])
    developers = game.get('developers', [])
    is_pub_allowlisted = any(p in publisher_allowlist for p in publishers)
    is_dev_allowlisted = any(d in developer_allowlist for d in developers)

    if not is_pub_allowlisted and not is_dev_allowlisted:
        if game.get('spammy') is True:
            excluded_games.append(f"{name} (excluded due to: flagged as spammy by DekuDeals)")
            continue

        is_pub_denylisted = any(p in publisher_denylist for p in publishers)
        if is_pub_denylisted:
            denied = next(p for p in publishers if p in publisher_denylist)
            excluded_games.append(f"{name} (excluded due to: publisher '{denied}' in denylist)")
            continue

        is_dev_denylisted = any(d in developer_denylist for d in developers)
        if is_dev_denylisted:
            denied = next(d for d in developers if d in developer_denylist)
            excluded_games.append(f"{name} (excluded due to: developer '{denied}' in denylist)")
            continue

        if any(exclusion in name for exclusion in title_exclusions):
            matched = next(e for e in title_exclusions if e in name)
            excluded_games.append(f"{name} (excluded due to: {matched})")
            continue

        eshop_price = game.get('eshop_price', {})
        msrp = eshop_price.get('us', {}).get('msrp')
        if msrp is not None and msrp != "" and isinstance(msrp, (int, float)) and msrp < minimum_msrp:
            excluded_games.append(f"{name} (excluded due to: MSRP ${msrp/100:.2f} below minimum ${minimum_msrp/100:.2f})")
            continue

    release_date = datetime.strptime(game['release_date'], '%Y-%m-%d').strftime('%b %d')

    if 'Nintendo' in game['publishers']:
        name = f"**{name}**"
        release_date = f"**{release_date}**"

    entry = f"{name} | {release_date}"
    if entry not in unique_entries:
        cleaned_data.append(entry)
        unique_entries.add(entry)

# Write cleaned data and exclusion log for reference
with open(cleaned_filename, 'w', encoding='utf-8') as f:
    f.write('\n'.join(cleaned_data))
print(f'Success: Wrote {len(cleaned_data)} unique games to {cleaned_filename}')

excluded_log_filename = f'{directory}/{date_str}_combined_excluded.log'
if excluded_games:
    with open(excluded_log_filename, 'w', encoding='utf-8') as f:
        f.write(f"Excluded games log for {date_str}\n")
        f.write(f"Total excluded: {len(excluded_games)}\n")
        f.write("-" * 50 + "\n")
        f.write('\n'.join(excluded_games))
    print(f'Success: Wrote {len(excluded_games)} excluded games to {excluded_log_filename}')
else:
    print('Notice: No games were excluded')

# ── Step 3: Update Reddit ────────────────────────────────────────────────────

table_rows = '\n'.join(cleaned_data[:games_to_display])
cleaned_data_new_reddit = f"{release_table_header}\n{release_table_alignment}\n{table_rows}\n{release_table_footer_dekudeals}"
cleaned_data_old_reddit = f"{release_table_header}\n{release_table_alignment}\n{table_rows}\n{release_table_footer_dekudeals}"

reddit = praw.Reddit(
    client_id=client_id,
    client_secret=client_secret,
    user_agent=user_agent,
    username=username,
    password=password,
)

# New Reddit widget
for widget in reddit.subreddit(subreddit).widgets.sidebar:
    if widget.shortName == new_reddit_widget_name:
        if widget.text != cleaned_data_new_reddit:
            widget.mod.update(text=cleaned_data_new_reddit)
            print('Success: Updated "Upcoming Releases" widget on new Reddit')
        else:
            print('Notice: Sidebar widget is already up to date on new Reddit')
        break

# Old Reddit wiki sidebar
sidebar_wiki = reddit.subreddit(subreddit).wiki['config/sidebar']
current_sidebar = sidebar_wiki.content_md
lines = current_sidebar.split('\n')

start_idx = None
end_idx = len(lines)

for i, line in enumerate(lines):
    if line.strip() == old_reddit_section_heading:
        start_idx = i
    elif start_idx is not None and i > start_idx and line.startswith('##'):
        end_idx = i
        break

if start_idx is None:
    print('Warning: Could not find "Upcoming Releases" section on old Reddit')
else:
    new_section = [old_reddit_section_heading] + cleaned_data_old_reddit.split('\n')
    new_sidebar = '\n'.join(lines[:start_idx] + new_section + [''] + lines[end_idx:])

    if new_sidebar != current_sidebar:
        sidebar_wiki.edit(content=new_sidebar, reason="Updated upcoming releases")
        print('Success: Updated "Upcoming Releases" section on old Reddit')
    else:
        print('Notice: Sidebar is already up to date on old Reddit')
