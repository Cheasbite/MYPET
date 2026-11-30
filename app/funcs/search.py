"""
=================================
    search.py
================================

This file is the "Search records" feature.

The user picks how they want to search:
    - by name         (the name CONTAINS what they type, e.g. "net" finds "Netflix")
    - by type         (e.g. "grocery")
    - by frequency    (e.g. "weekly", or a custom one like "3d" or "2 w")
    - by expense      (a minimum and/or a maximum amount)
    - by start date   (a first date and/or a last date, written like 2026-10-31)
    - or show every record

The part of each row that matches your search (the name, the type, the frequency, the
expense or the start date) is printed in GREEN, so you can see at a glance why that row was found.

How the file is organised (from top to bottom):
    1. SETTINGS         - values you can change easily
    2. search_menu()    - the main function, this is what main.py calls
    3. Small helpers    - each one does ONE job (ask a question, run the SQL, print the table...)

The Delete feature (delete.py) re-uses some functions from this file,
so both features find records in exactly the same way.
"""

import re
import sqlite3
from datetime import date

from app import checkdb
from util import colors, selector, clear

# ---------------------------------------------------------------
# 1. SETTINGS (change these if you need to)
# ---------------------------------------------------------------
READ_ONLY_DB = checkdb.db_ro_mode    # the database in "read only" mode: searching can never change data
MAX_RESULTS = 200                    # the most rows one search will show
CURRENCY = "$"                       # shown before every expense
HIGHLIGHT_COLOR = "GREEN"            # the color of the part of each row that matches your search
                                     # (choose one from COLORS in util/colors.py, e.g. "CYAN")

# The names of the menu options
OPTION_NAME = "Search by name"
OPTION_TYPE = "Search by type"
OPTION_FREQUENCY = "Search by frequency"
OPTION_EXPENSE = "Search by expense range"
OPTION_DATE = "Search by start date"
OPTION_ALL = "Show all records"
OPTION_BACK = "Back"

MENU_OPTIONS = [OPTION_NAME, OPTION_TYPE, OPTION_FREQUENCY, OPTION_EXPENSE, OPTION_DATE, OPTION_ALL, OPTION_BACK]

# The titles of the columns in the table we print
TABLE_HEADERS = ["ID", "Name", "Type", "Expense", "Frequency", "Started"]

# The columns we ask the database for (always in this order)
COLUMNS = "id, name, type, expense, frequency, started_at"
# ---------------------------------------------------------------


# ---------------------------------------------------------------
# 2. THE MAIN FUNCTION (main.py calls this one)
# ---------------------------------------------------------------
def search_menu():
    # Note: main.py has already checked that the database has records before calling this.

    # Keep searching until the user chooses "Back"
    while True:
        clear.clear()
        colors.cprint("Search records", "YELLOW")
        print()

        choice = ask_search_choice()

        if choice == OPTION_BACK:
            return

        rows = find_records(choice)

        # None means: the user typed nothing, or there was an error (a message was already printed)
        if rows is None:
            wait_for_enter()
            continue

        print()
        show_results(rows, column_for_choice(choice))
        print()
        wait_for_enter()


# ---------------------------------------------------------------
# 3. SMALL HELPERS
# ---------------------------------------------------------------
def ask_search_choice():
    """Show the arrow-key menu and return the option the user picked (a string)."""
    print("How do you want to find your records? Use the ", end="")
    colors.cprint("arrow key", "YELLOW")

    return selector.arrow_selector(MENU_OPTIONS)


def column_for_choice(choice):
    """
    Tell which column of the table should be green for the search the user picked.

    The columns of the table are numbered from 0:
        0 = ID,  1 = Name,  2 = Type,  3 = Expense,  4 = Frequency,  5 = Started

    Returns None when nothing should be green (for example "Show all records",
    because then every row matches and there is nothing special to point at).
    """
    if choice == OPTION_NAME:
        return 1
    if choice == OPTION_TYPE:
        return 2
    if choice == OPTION_EXPENSE:
        return 3
    if choice == OPTION_FREQUENCY:
        return 4
    if choice == OPTION_DATE:
        return 5

    return None


def find_records(choice):
    """
    Ask the follow-up question for the chosen option, then search.

    Returns a list of rows (it can be an empty list), or None if nothing was typed.

    A "row" is one record. It looks like this:
        (1, "Netflix", "Subscriptions", 12.99, "Monthly", "2026-01-05 00:00:00")
         id   name          type         expense  frequency    started_at

    The "?" in the SQL is a placeholder. The real value is given separately in a list.
    We do this (instead of gluing the text into the SQL) so that a user can never
    break or hack the database by typing SQL code in a search box.

    LIKE "%net%" means "contains net". The % means "anything can be here".
    """
    if choice == OPTION_NAME:
        text = input("Name contains: ").strip()
        if text == "":
            return nothing_typed()

        return run_query("WHERE name LIKE ?", ["%" + text + "%"])

    if choice == OPTION_TYPE:
        show_existing_values("type")
        text = input("Type contains: ").strip()
        if text == "":
            return nothing_typed()

        return run_query("WHERE type LIKE ?", ["%" + text + "%"])

    if choice == OPTION_FREQUENCY:
        show_existing_values("frequency")
        text = input("Frequency (like weekly, 3d or 2 w): ").strip()
        if text == "":
            return nothing_typed()

        # Did the user type a custom frequency like "3d" or "4 w"?
        # Then look for exactly that frequency (no % signs, so "3 day" will not find "13 day").
        custom = read_custom_frequency(text)
        if custom is not None:
            return run_query("WHERE frequency LIKE ?", [custom])

        # Otherwise it is a word like "weekly" or "week", so search for "contains" like before
        return run_query("WHERE frequency LIKE ?", ["%" + text + "%"])

    if choice == OPTION_EXPENSE:
        low = ask_amount("Minimum expense (press Enter to skip): ")
        high = ask_amount("Maximum expense (press Enter to skip): ")

        if low is None and high is None:
            return nothing_typed()

        # If the user typed them the wrong way round, swap them
        if low is not None and high is not None and low > high:
            low, high = high, low

        if high is None:
            return run_query("WHERE expense >= ?", [low])
        if low is None:
            return run_query("WHERE expense <= ?", [high])

        return run_query("WHERE expense >= ? AND expense <= ?", [low, high])

    if choice == OPTION_DATE:
        first = ask_date("Started on or after (YYYY-MM-DD, press Enter to skip): ")
        last = ask_date("Started on or before (YYYY-MM-DD, press Enter to skip): ")

        if first is None and last is None:
            return nothing_typed()

        # If the user typed them the wrong way round, swap them
        if first is not None and last is not None and first > last:
            first, last = last, first

        # started_at is saved like "2026-10-01 00:00:00". date(started_at) keeps only the
        # "2026-10-01" part, so we compare day with day and ignore the time.
        # Dates written as YYYY-MM-DD can be compared like words: the earlier date is "smaller".
        if last is None:
            return run_query("WHERE date(started_at) >= ?", [first.isoformat()])
        if first is None:
            return run_query("WHERE date(started_at) <= ?", [last.isoformat()])

        return run_query("WHERE date(started_at) >= ? AND date(started_at) <= ?",
                         [first.isoformat(), last.isoformat()])

    if choice == OPTION_ALL:
        return run_query("", [])    # no WHERE part = no filter = every record

    return None


def read_custom_frequency(text):
    r"""
    Check if the text is a custom frequency like the ones Add Record can save.
    If yes, return it written exactly like Add Record saves it. If not, return None.

        "3d"      becomes  "3 Days"
        "4 w"     becomes  "4 Weeks"
        "2 weeks" becomes  "2 Weeks"
        "5"       becomes  "5 Days"     (just a number means days, same as in Add Record)
        "weekly"  becomes  None        (it is a word, so it is not a custom frequency)

    re.fullmatch checks the WHOLE text against a pattern:
        (\d+)                          one or more digits       (the number)
        \s*                            optional spaces          ("4w" and "4 w" both work)
        (d|day|days|w|week|weeks)?      an optional unit         (the ? means "may be missing")
    """
    match = re.fullmatch(r"(\d+)\s*(d|day|days|w|week|weeks)?", text.strip().lower())

    if match is None:
        return None

    number = str(int(match.group(1)))      # int() first, so "03" becomes "3"
    unit = match.group(2)

    if unit is not None and unit.startswith("w"):
        return number + " Weeks"

    return number + " Days"


def run_query(where_part, values):
    """
    Run the SELECT on the database and return the rows.

    where_part: the filter, e.g. "WHERE name LIKE ?"   (or "" for no filter)
    values:     the list of values that replace the "?" marks, in order

    Returns None if something went wrong with the database.
    """
    sql = "SELECT " + COLUMNS + " FROM Records " + where_part + " ORDER BY id LIMIT ?"
    values = values + [MAX_RESULTS]

    connection = None
    try:
        connection = sqlite3.connect(READ_ONLY_DB, uri=True)
        cursor = connection.cursor()
        cursor.execute(sql, values)

        return cursor.fetchall()

    except sqlite3.Error as error:
        colors.cprint("Database error: " + str(error), "RED")
        return None

    finally:
        # "finally" always runs, so the connection is always closed
        if connection is not None:
            connection.close()


def show_results(rows, highlight_column=None):
    """
    Print the rows as a table, then how many were found (or a message if there are none).

    highlight_column: the number of the column to print in green (see column_for_choice),
                      or None for no green at all.
    """
    if len(rows) == 0:
        colors.cprint("No records found.", "YELLOW")
        return

    show_table(rows, highlight_column)
    print(f"Found {len(rows)} record(s).")

    if len(rows) >= MAX_RESULTS:
        colors.cprint(f"Only the first {MAX_RESULTS} are shown. Try a more specific search.", "YELLOW")


def show_table(rows, highlight_column=None):
    """Print the rows as a table (nothing else). The highlight_column is printed in green."""
    # The table printer only accepts text, so we turn every value into text first
    table_rows = []
    for row in rows:
        record_id = row[0]
        name = row[1]
        record_type = row[2]
        expense = row[3]
        frequency = row[4]
        started_at = row[5]

        table_rows.append([
            str(record_id),
            name,
            record_type,
            f"{CURRENCY}{expense:.2f}",     # 12.5 becomes "$12.50"
            frequency,
            started_at[:10],                # "2026-01-05 00:00:00" becomes "2026-01-05"
        ])

    print_table(TABLE_HEADERS, table_rows, highlight_column)


def print_table(headers, rows, highlight_column=None):
    """
    Draw the table on the screen. It looks exactly like the table from util/table.py,
    but it can also print one column in color.

    Why not just use util/table.py? Colors are made of hidden characters. If we put them
    inside the text BEFORE measuring, Python would count them as real letters and the
    columns would no longer line up. So here we do it in this order:
        1. measure and pad the plain text first
        2. add the color last
    """
    color_on = colors.COLORS[HIGHLIGHT_COLOR]
    color_off = colors.COLORS["RESET"]

    # How wide must each column be? As wide as its longest piece of text (header included)
    widths = []
    for column in range(len(headers)):
        longest = len(headers[column])
        for row in rows:
            if len(row[column]) > longest:
                longest = len(row[column])
        widths.append(longest)

    # The line between the rows, for example:  ------+----------+---------
    pieces = []
    for width in widths:
        pieces.append("-" * (width + 1))
    separator = "--" + "-+-".join(pieces) + "-"

    print(separator)
    print(make_line(headers, widths, None, color_on, color_off))
    print(separator)
    for row in rows:
        print(make_line(row, widths, highlight_column, color_on, color_off))
        print(separator)


def make_line(cells, widths, highlight_column, color_on, color_off):
    """Build ONE line of the table as text, for example:  | 1  | Netflix  | $12.99  |"""
    parts = []
    for column in range(len(cells)):
        text = cells[column]
        spaces = " " * (widths[column] + 1 - len(text))     # the empty space after the text

        if column == highlight_column:
            parts.append(color_on + text + color_off + spaces)
        else:
            parts.append(text + spaces)

    return "| " + " | ".join(parts) + "|"


def show_existing_values(column):
    """
    Print the values that already exist in a column (e.g. all the types), to help the user.

    column is only ever "type" or "frequency", written by us in this file,
    never typed by the user. That is why it is safe to put it inside the SQL text.
    """
    connection = None
    try:
        connection = sqlite3.connect(READ_ONLY_DB, uri=True)
        cursor = connection.cursor()
        cursor.execute("SELECT DISTINCT " + column + " FROM Records ORDER BY " + column)

        names = []
        for row in cursor.fetchall():
            names.append(row[0])

        print(f"Values you already have for {column}: " + ", ".join(names))

    except sqlite3.Error:
        pass    # this is only a hint for the user, so if it fails we just skip it

    finally:
        if connection is not None:
            connection.close()


def ask_amount(question):
    """Ask for a money amount. Returns a number, or None if the user just pressed Enter."""
    while True:
        text = input(question).strip()
        text = text.replace(CURRENCY, "").replace(",", "")    # allow "$1,200"

        if text == "":
            return None

        try:
            amount = float(text)
        except ValueError:
            colors.cprint("Please type a number like 12.5", "RED")
            continue

        if amount < 0:
            colors.cprint("The amount can't be negative.", "RED")
            continue

        return amount


def ask_date(question):
    """Ask for a date written like 2026-10-31. Returns a date, or None if the user just pressed Enter."""
    while True:
        text = input(question).strip()

        if text == "":
            return None

        # The text must look like 4 digits - 2 digits - 2 digits
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text) is None:
            colors.cprint("Please type the date like 2026-10-31 (year-month-day).", "RED")
            continue

        # It can look right and still be impossible (like 2026-02-31), so let Python check it
        try:
            return date.fromisoformat(text)
        except ValueError:
            colors.cprint("That date doesn't exist. Please try again.", "RED")


def nothing_typed():
    colors.cprint("Nothing was typed, so there is nothing to search.", "YELLOW")
    return None


def wait_for_enter():
    """Pause, so the screen isn't cleared before the user has read it."""
    getKey = input(f"Continue? ({colors.COLORS["GREEN"]}Y{colors.COLORS["RESET"]}/n): ")
    if getKey and getKey.lower()[0] == 'n': exit(0)

