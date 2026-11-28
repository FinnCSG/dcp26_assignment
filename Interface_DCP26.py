import sqlite3
import subprocess
import sys
import os
import re
from datetime import date

#Connecting to databse
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "music_database.db")

def connect():
    return sqlite3.connect(DB_PATH)



#Functions for dsplay

def clear():
    os.system("cls" if os.name == "nt" else "clear")

def line():
    print("-" * 50)

def header(title):
    clear()
    print("=" * 50)
    print("MUSIC DATABASE")
    print("=" * 50)
    print()
    print(title.upper())
    line()

def pause():
    input("\nPress ENTER to continue...")

def get_count():
    with connect() as db:
        return db.execute(
            "SELECT COUNT(*) FROM music"
        ).fetchone()[0]

#1- View albums
def view_albums():
    header("All Albums")
    with connect() as db:
        rows = db.execute("""
            SELECT artist, album, current_rating, date_listened
            FROM music
            ORDER BY date_listened ASC
        """).fetchall()

    if not rows:
        print("No albums found.")
    else:
        for row in rows:
            print(f"Artist: {row[0]}")
            print(f"Album: {row[1]}")
            print(f"Rating: {row[2]}/10")
            print(f"Date Listened: {row[3]}")
            line()

    print(f"\nTotal albums: {len(rows)}")
    pause()

#2- search albums
def search_albums():
    header("Search Albums")
    search = input("Enter artist, album or genre: ").strip()

    if not search:
        return
    
#distinct stops duplicates
#left join allows albums without genres in case any in database
    with connect() as db:
        rows = db.execute("""
            SELECT DISTINCT m.id, m.artist, m.album,
                   m.current_rating, m.genres
            FROM music m
            LEFT JOIN album_genres g
                ON m.id = g.album_id
            WHERE m.artist LIKE ?
               OR m.album LIKE ?
               OR m.genres LIKE ?
               OR g.genre LIKE ?
            ORDER BY m.artist
        """, tuple([f"%{search}%"] * 4)).fetchall()

    print()

    if not rows:
        print("No matching albums found.")
    else:
        for row in rows:
            print(f"{row[1]} - {row[2]}")
            print(f"Rating: {row[3]}/10")
            print(f"Genres: {row[4]}")
            line()

    print(f"\nResults: {len(rows)}")
    pause()

#3- statistics

def statistics():
    while True:
        header("Statistics")

        print("1. Overall ratings")
        print("2. Favourite genres")
        print("3. Release years")
        print("4. Biggest rating changes")
        print("5. First impressions")
        print("0. Back")

        choice = input("\nChoice: ")

        with connect() as db:
#average ratings and rating change
            if choice == "1":
                result = db.execute("""
                    SELECT
                        ROUND(AVG(initial_rating), 2),
                        ROUND(AVG(current_rating), 2),
                        ROUND(AVG(current_rating-initial_rating), 2),
                        COUNT(*)
                    FROM music
                """).fetchone()

                print("\nOVERALL RATINGS")
                print("Average initial rating:", result[0])
                print("Average current rating:", result[1])
                print("Average change:", result[2])
                print("Total albums:", result[3])

#joins genre table to main table via album ids
#then groups albums by genre
#averages ratings for each genre
            elif choice == "2":
                rows = db.execute("""
                    SELECT genre,
                           COUNT(*),
                           ROUND(AVG(current_rating), 2)
                    FROM album_genres
                    JOIN music ON music.id = album_genres.album_id
                    GROUP BY genre
                    ORDER BY AVG(current_rating) DESC
                """).fetchall()

                print("\nGENRE PREFERENCES")

                for genre, count, rating in rows:
                    print(f"{genre:<25} {rating}/10 ({count} albums)")

            elif choice == "3":
                rows = db.execute("""
                    SELECT
                        strftime('%Y', release_date),
                        COUNT(*),
                        ROUND(AVG(current_rating), 2)
                    FROM music
                    GROUP BY strftime('%Y', release_date)
                    ORDER BY COUNT(*) DESC
                """).fetchall()

                print("\nRELEASE YEARS")

                for year, count, rating in rows:
                    print(f"{year}: {count} albums | Average: {rating}")

#abs()  makes positive and negative comparable
#sorts by largest change first without accounting for if its an icrease or decrease
            elif choice == "4":
                rows = db.execute("""
                    SELECT artist, album,
                           initial_rating, current_rating,
                           current_rating-initial_rating
                    FROM music
                    WHERE initial_rating <> current_rating
                    ORDER BY ABS(current_rating-initial_rating) DESC
                """).fetchall()

                print("\nBIGGEST RATING CHANGES")

                for row in rows:
                    print(f"{row[0]} - {row[1]}")
                    print(f"{row[2]} -> {row[3]} ({row[4]:+})")
                    line()

            elif choice == "5":
                rows = db.execute("""
                    SELECT
                        CASE
                            WHEN initial_rating >= 6 THEN 'Positive'
                            ELSE 'Negative'
                        END,
                        COUNT(*)
                    FROM music
                    GROUP BY 1
                """).fetchall()

                print("\nFIRST IMPRESSIONS")

                for category, count in rows:
                    print(f"{category}: {count}")

            elif choice == "0":
                break
            else:
                print("Invalid choice.")
                pause()
                continue

        pause()

#5- add new album

def add_album():
    header("Add New Album")
    print("Enter album information below.")
    print("Listening date defaults to today.\n")

    artist = input("Artist: ").strip()
    album = input("Album: ").strip()

    if not artist or not album:
        print("\nArtist and album are required.")
        pause()
        return

    listened = input(
        f"Date listened [{date.today()}]: "
    ).strip() or date.today().isoformat()

    release = input("Release date (YYYY-MM-DD): ").strip()

    genres = input("Genre/s (comma separated): ").strip()
    descriptors = input("Descriptor/s (comma separated): ").strip() or "Unknown"
    language = input("Language/s (comma separated): ").strip() or "Unknown"

    try:
#allows dates to be compared
        date.fromisoformat(listened)
        release_date = date.fromisoformat(release)
#prevents time travel (rating an album before it released)
        if release_date > date.fromisoformat(listened):
            print("\nListening date cannot be before release date.")
            pause()
            return

        initial = int(input("Initial rating (1-10): "))
        current = int(input("Current rating (1-10): "))

        if not (1 <= initial <= 10 and 1 <= current <= 10):
            raise ValueError("Ratings must be between 1 and 10.")

        if not genres:
            raise ValueError("At least one genre is required.")

        with connect() as db:
            cursor = db.cursor()
            cursor.execute("""
                INSERT INTO music (
                    date_listened,
                    initial_rating,
                    current_rating,
                    artist,
                    album,
                    release_date,
                    genres,
                    descriptors,
                    language
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                listened,
                initial,
                current,
                artist,
                album,
                release,
                genres,
                descriptors,
                language
            ))

            album_id = cursor.lastrowid

#uses id to link album to genre in album_genres table
            for genre in genres.split(","):
                genre = genre.strip()
                if genre:
                    cursor.execute("""
                        INSERT INTO album_genres (album_id, genre)
                        VALUES (?, ?)
                    """, (album_id, genre))


#saves to db
            db.commit()

        print("\nAlbum successfully added!")
    except ValueError as error:
        print("\nInvalid information:", error)
    except sqlite3.Error as error:
        print("\nDatabase error:", error)

    pause()


#4-  sql query

def run_query():
    header("SQL Query")
    print("Read only (SELECT and WITH) SQL queries allowed")
    print("For example: SELECT * FROM music\n")

    query = input("SQL> ").strip()

    if not query:
        return
#allows read only queries
    if not re.match(r"^(SELECT|WITH)\b", query, re.I):
        print("\nOnly SELECT and WITH queries are allowed.")
        pause()
        return

#prevents multiple statements in one query
    if ";" in query.rstrip(";"):
        print("\nPlease enter one query at a time.")
        pause()
        return

    try:
        with connect() as db:
#sets sqlite to read only
            db.execute("PRAGMA query_only = ON")
            cursor = db.execute(query)

            if cursor.description is None:
                print("\nNo results to display.")
            else:
                columns = [item[0] for item in cursor.description]
                rows = cursor.fetchall()

                print()
                print(" | ".join(columns))
                line()

                for row in rows:
                    print(" | ".join(
                        str(value) if value is not None else "NULL"
                        for value in row
                    ))

                print(f"\n{len(rows)} results.")

    except sqlite3.Error as error:
        print("\nSQL ERROR:", error)
    pause()


#7/8- pt2+py3

def run_script(filename):

    path = os.path.join(BASE_DIR, filename)

    header("Run Python File")

    if not os.path.exists(path):
        print(f"{filename} not found.")
        pause()
        return


    print(f"\nRunning {filename}...\n")
    line()

    try:
#uses same python interpreter as curent file for running other files
        result = subprocess.run(
            [sys.executable, path],
            cwd=BASE_DIR,
            capture_output=True,
            text=True,
#stops script if it runs for 3 mins
            timeout=180
        )

        print(result.stdout)

        if result.stderr:
            print("\nERROR OUTPUT:")
            print(result.stderr)

        print(f"\nExit code: {result.returncode}")

    except Exception as error:
        print("Could not run file:", error)

    pause()

#6 - charts

def view_charts():
    charts = [
        "ratings_over_time.png",
        "genre_ratings.png",
        "rating_distribution.png",
        "rating_comparison.png"
    ]

    while True:
        header("Charts")
        print("1. Ratings over time")
        print("2. Genre ratings")
        print("3. Rating distribution")
        print("4. Rating comparison")
        print("0. Back")

        choice = input("\nChoice: ")

        if choice == "0":
            break

        if choice not in ["1", "2", "3", "4"]:
            print("Invalid choice.")
            pause()
            continue

        filename = charts[int(choice) - 1]
        path = os.path.join(BASE_DIR, filename)

        if not os.path.exists(path):
            print("\nChart not found. Run pt3.py first.")
        else:
            print(f"\nOpening {filename}...")
            try:
#allows for use on all opersting systems
                if sys.platform == "win32":
                    os.startfile(path)
                elif sys.platform == "darwin":
                    subprocess.Popen(["open", path])
                else:
                    subprocess.Popen(["xdg-open", path])
            except Exception as error:
                print("Could not open image:", error)

        pause()


#main menu
def main():
    while True:
        header("Main Menu")
        try:
            count = get_count()
        except sqlite3.Error as error:
            print("Database error:", error)
            pause()
            return

        print(f"Albums in database: {count}")
        print()
        print("1. View all albums")
        print("2. Search albums")
        print("3. Explore statistics")
        print("4. Run SQL query")
        print("5. Add a new album")
        print("6. View charts")
        print("7. Run pt2.py (CSV import)")
        print("8. Run pt3.py (Analysis)")
        print()
        print("0. Exit")

        line()

        choice = input("Enter choice: ").strip()

        if choice == "1":
            view_albums()
        elif choice == "2":
            search_albums()
        elif choice == "3":
            statistics()
        elif choice == "4":
            run_query()
        elif choice == "5":
            add_album()
        elif choice == "6":
            view_charts()
        elif choice == "7":
            run_script("pt2.py")
        elif choice == "8":
            run_script("pt3.py")
        elif choice == "0":
            clear()
            print("Music Database closed.")
            break

        else:
            print("\nInvalid choice.")
            pause()


#starter
if __name__ == "__main__":
    main()
