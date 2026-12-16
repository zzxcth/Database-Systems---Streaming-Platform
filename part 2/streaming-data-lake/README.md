# Streaming Platform Data Lake

The data lake has three zones.

## raw/
Original data. Files in this zone are never changed. If a later step has an error, we can process the raw data again.
- kaggle/ : two original Netflix CSV files from Kaggle (content data sourced from TMDb)
- reviews/ : user reviews in JSON Lines format, as sent by the app. Each review has a title, not a Content_Id.
- logs/ : clickstream events in JSON (play, stop, complete, and recommendation events)

## cleaned/
Data that is cleaned and mapped to our relational schema.
- tables/ : one CSV file for each table in the logical schema, including the linking tables CONTENT_EXTERNAL_ID, CONTENT_ASSET, REVIEW, and CONTENT_INSIGHT
- descriptions/ : one text file per content item (content_<Content_Id>.txt)
- reviews/ : one text file per review (review_<Review_Id>.txt). Titles are mapped to Content_Id in the REVIEW table.

## curated/
Results from analysis that go back to the database.
- content_insight.csv : average review sentiment (-1 to 1), top keywords, and review count for each content item

## Data sources
- Content, genre, and cast data: real data from Kaggle (top 60 movies and 30 TV shows by popularity)
- Seasons, episodes, durations, age ratings, user, subscription, and activity data: generated with make_data.py for testing
- Reviews, logs, and insights: generated with build_lake.py for testing

## File naming
File names include the Content_Id or Review_Id, so each file can be linked back to the database.
